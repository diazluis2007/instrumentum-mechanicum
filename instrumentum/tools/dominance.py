"""Bounded mutation dominance of a disputed test pair (§10.2): only its footprint lines are mutated and only its
two cases run, within a mutant cap and a time budget; never the whole package."""

from __future__ import annotations

import ast
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from instrumentum.gates.redundancy import check_footprints, check_redundancy
from instrumentum.model import Project

_SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt,
         ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


@dataclass(frozen=True)
class Mutant:
    file: str
    line: int
    what: str
    start: tuple[int, int]  # (line, col) of the replaced node
    end: tuple[int, int]
    text: str  # the replacement source


def _replacement(node: ast.AST) -> list[tuple[str, ast.AST]]:
    """(description, mutated node) for one node, or nothing."""
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _SWAP:
        return [("comparison", ast.Compare(node.left, [_SWAP[type(node.ops[0])]()], node.comparators))]
    if isinstance(node, ast.BoolOp):
        return [("boolean", ast.BoolOp(ast.Or() if isinstance(node.op, ast.And) else ast.And(), node.values))]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return [("not", node.operand)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        return [("arithmetic", ast.BinOp(node.left, ast.Sub() if isinstance(node.op, ast.Add) else ast.Add(), node.right))]
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return [("constant", ast.Constant(not node.value))]
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return [("constant", ast.Constant(node.value + 1))]
    if isinstance(node, ast.Return) and node.value is not None and not (isinstance(node.value, ast.Constant) and node.value.value is None):
        return [("return", ast.Return(ast.Constant(None)))]
    return []


# [fn:b495b8] mutants.list: lists the mutants of the given lines of one Python source file, in source order
#   type: domain · importance: medium · effects: none · distinct_from: - · verification: tests/test_dominance.py · requirement: 359533
def list_mutants(rel: str, text: str, lines: set[int]) -> list[Mutant]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    out = []
    for node in ast.walk(tree):
        if getattr(node, "lineno", None) not in lines or getattr(node, "end_lineno", None) is None:
            continue
        for what, new in _replacement(node):
            out.append(Mutant(rel, node.lineno, what, (node.lineno, node.col_offset), (node.end_lineno, node.end_col_offset),
                              ast.unparse(ast.fix_missing_locations(new))))
    return sorted(out, key=lambda m: (m.file, m.start, m.what))


def _apply(text: str, m: Mutant) -> str:
    rows = text.split("\n")
    (l1, c1), (l2, c2) = m.start, m.end
    head, tail = rows[l1 - 1].encode()[:c1].decode(), rows[l2 - 1].encode()[c2:].decode()
    return "\n".join(rows[: l1 - 1] + (head + m.text + tail).split("\n") + rows[l2:])


def _read_trace(path: str) -> dict[str, tuple[str, set[str]]]:
    """`TESTFILE:CASE` → (qualified case name, executed `FILE:LINE`s)."""
    out: dict[str, tuple[str, set[str]]] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if "lines" in rec and rec.get("test") and rec.get("case"):
            key = f"{rec['test']}:{str(rec['case']).split('.')[-1]}"
            out.setdefault(key, (str(rec["case"]), set()))[1].update(str(x) for x in rec["lines"])
    return out


def _command(project: Project, key: str, qual: str) -> list[str]:
    test, _, _ = key.rpartition(":")
    tests_dir = project.cfg["testing"]["dir"].rstrip("/") + "/"
    module = (test[len(tests_dir):] if test.startswith(tests_dir) else test).removesuffix(".py").replace("/", ".")
    template = project.cfg["dominance"]["command"] or [sys.executable, "-m", "unittest", "{module}.{case}"]
    return [x.replace("{module}", module).replace("{case}", qual).replace("{file}", test) for x in template]


def _run(project: Project, root: Path, argv: list[str]) -> tuple[bool, float]:
    """(passed, seconds) of one case run in the copy, bounded by `dominance.call_s`."""
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(root / project.cfg["testing"]["dir"]), str(root)]),
           "PYTHONDONTWRITEBYTECODE": "1"}
    t0 = time.monotonic()
    try:
        p = subprocess.run(argv, cwd=root, env=env, capture_output=True, timeout=project.cfg["dominance"]["call_s"], check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False, time.monotonic() - t0
    return p.returncode == 0, time.monotonic() - t0


def _verdict(a: str, b: str, ka: set[int], kb: set[int], n: int, ta: float, tb: float) -> str:
    if ka == kb:
        keep, drop = (a, b) if ta <= tb else (b, a)
        return f"same kills ({len(ka)} of {n}); keep {keep} (faster), delete {drop}"
    if ka > kb or kb > ka:
        keep, drop = (a, b) if ka > kb else (b, a)
        return f"keep {keep}, delete {drop} ({max(len(ka), len(kb))} vs {min(len(ka), len(kb))} of {n} mutants killed)"
    return f"not redundant ({len(ka - kb)} mutants only {a} kills, {len(kb - ka)} only {b} kills); allow the pair"


def _pair(project: Project, root: Path, a: str, b: str, ran: dict[str, tuple[str, set[str]]]) -> str:
    cfg = project.cfg["dominance"]
    if a not in ran or b not in ran:
        return "undecided (no footprint in the trace); the verifier decides"
    lines: dict[str, set[int]] = {}
    for item in ran[a][1] | ran[b][1]:
        rel, _, n = item.rpartition(":")
        lines.setdefault(rel, set()).add(int(n))
    mutants = [m for rel in sorted(lines) if rel.endswith(".py") for m in list_mutants(rel, (root / rel).read_text(encoding="utf-8"), lines[rel])]
    if len(mutants) > cfg["mutants"]:
        mutants = sorted(random.Random(cfg["seed"]).sample(mutants, cfg["mutants"]), key=lambda m: (m.file, m.start, m.what))
    argv = {k: _command(project, k, ran[k][0]) for k in (a, b)}
    (ok_a, ta), (ok_b, tb) = _run(project, root, argv[a]), _run(project, root, argv[b])
    if not (ok_a and ok_b):
        return "undecided (a case fails unmutated); the verifier decides"
    if not mutants:
        return "undecided (no mutant on the footprint lines); the verifier decides"
    deadline, kills = time.monotonic() + cfg["timeout"], {a: set(), b: set()}
    for i, m in enumerate(mutants):
        if time.monotonic() > deadline:
            return f"undecided (budget of {cfg['timeout']} s ran out after {i} of {len(mutants)} mutants); the verifier decides"
        path = root / m.file
        original = path.read_text(encoding="utf-8")
        path.write_text(_apply(original, m), encoding="utf-8")
        try:
            for k in (a, b):
                if not _run(project, root, argv[k])[0]:
                    kills[k].add(i)
        finally:
            path.write_text(original, encoding="utf-8")
    return _verdict(a, b, kills[a], kills[b], len(mutants), ta, tb)


def _disputed(project: Project, ran: dict[str, tuple[str, set[str]]]) -> list[tuple[str, str]]:
    found = check_redundancy(project) + check_footprints(project, {k: v[1] for k, v in ran.items()})
    return sorted({tuple(f.key.split("~", 1)) for f in found if f.key and "~" in f.key})  # type: ignore[misc]


# [fn:253fed] pair-dominance.compute: decides each disputed test pair by mutating only its footprint lines in a temporary copy (§10.2)
#   type: public_surface · importance: high · effects: external · distinct_from: 6246c6 · verification: tests/test_dominance.py · requirement: 359533
def compute_dominance(project: Project, trace: str, pairs: list[tuple[str, str]]) -> int:
    ran = _read_trace(trace)
    todo = pairs or _disputed(project, ran)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "repo"
        shutil.copytree(project.root, root, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".tmp"))
        for a, b in todo:
            decision = _pair(project, root, a, b, ran)
            print(f"{a} ~ {b}: {decision}")
    print(f"dominance: {len(todo)} pairs")
    return 0
