"""clones: structural (rule 5b) and behavioural (rule 5c) clone detection for L3, standard library only (ADR-10)."""

from __future__ import annotations

import ast
import hashlib
import random
import re
from dataclasses import dataclass

from instrumentum.model import Project
from instrumentum.report import Finding, emit_summary
from instrumentum.tools.probe import probe_behaviour

_PRIME = (1 << 61) - 1
_BANDS, _ROWS = 16, 2
_ALLOWED = "## Allowed clones (rule 5)"
_SHELL_VAR = re.compile(r"\$\{[^}]*\}|\$[A-Za-z_]\w*|\$[0-9@*#?$!-]")
_SHELL_TOKEN = re.compile(r"\w+|[^\w\s]")


@dataclass
class Unit:
    key: str  # FILE:QUALNAME
    file: str
    line: int
    tokens: list[str]


def _python_tokens(body: list[ast.stmt]) -> list[str]:
    """Node kinds in pre-order, with identifiers, argument names and literal values removed (attribute names kept)."""
    out: list[str] = []

    def visit(n: ast.AST) -> None:
        if isinstance(n, ast.Name):
            out.append("N")
        elif isinstance(n, ast.arg):
            out.append("A")
        elif isinstance(n, ast.Constant):
            out.append(f"C:{type(n.value).__name__}")
        elif isinstance(n, ast.Attribute):
            visit(n.value)
            out.append(f".{n.attr}")
        elif not isinstance(n, ast.expr_context):
            out.append(type(n).__name__)
            for child in ast.iter_child_nodes(n):
                visit(child)

    for stmt in body:
        visit(stmt)
    return out


def _body(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.stmt]:
    first = fn.body[0] if fn.body else None
    docstring = isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)
    return fn.body[1:] if docstring else fn.body


def _python_units(rel: str, text: str) -> list[Unit]:
    """Top-level functions and the methods of top-level (and nested) classes; nested functions belong to their parent."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    out: list[Unit] = []

    def walk(nodes: list[ast.stmt], prefix: str) -> None:
        for n in nodes:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append(Unit(f"{rel}:{prefix}{n.name}", rel, n.lineno, _python_tokens(_body(n))))
            elif isinstance(n, ast.ClassDef):
                walk(n.body, f"{prefix}{n.name}.")

    walk(tree.body, "")
    return out


def _shell_units(project: Project, rel: str) -> list[Unit]:
    lines = project.text(rel).splitlines()
    out = []
    for name, start, end, _top in project.units(rel):
        body = [re.sub(r"(^|\s)#.*$", "", x) for x in lines[start:end - 1]]
        out.append(Unit(f"{rel}:{name}", rel, start, _SHELL_TOKEN.findall(_SHELL_VAR.sub("V", "\n".join(body)))))
    return out


def _units(project: Project) -> list[Unit]:
    out: list[Unit] = []
    for rel in project.sources():
        lang = project.language(rel)
        if lang == "python":
            out += _python_units(rel, project.text(rel))
        elif lang == "shell":
            out += _shell_units(project, rel)
    return out


def _shingles(tokens: list[str], k: int) -> set[int]:
    grams = ("\x1f".join(tokens[i:i + k]) for i in range(max(1, len(tokens) - k + 1)))
    return {int.from_bytes(hashlib.blake2b(g.encode(), digest_size=8).digest(), "big") for g in grams}


def _signature(shingles: set[int], perms: list[tuple[int, int]]) -> list[int]:
    return [min((a * x + b) % _PRIME for x in shingles) for a, b in perms]


def _jaccard(a: set[int], b: set[int]) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0


def _similar_pairs(units: list[Unit], cfg: dict) -> dict[tuple[str, str], float]:
    """Pairs of units (in source order) whose shingle Jaccard similarity reaches the threshold: MinHash bands give the
    candidates, the exact similarity decides."""
    big = [u for u in units if len(u.tokens) >= cfg["min_tokens"]]
    sets = {u.key: _shingles(u.tokens, cfg["shingle"]) for u in big}
    rng = random.Random(5)
    perms = [(rng.randrange(1, _PRIME), rng.randrange(_PRIME)) for _ in range(_BANDS * _ROWS)]
    buckets: dict[tuple, list[int]] = {}
    for i, u in enumerate(big):
        sig = _signature(sets[u.key], perms)
        for band in range(_BANDS):
            buckets.setdefault((band, *sig[band * _ROWS:(band + 1) * _ROWS]), []).append(i)
    candidates = {(i, j) for members in buckets.values() for x, i in enumerate(members) for j in members[x + 1:]}
    out = {}
    for i, j in sorted(candidates):
        score = _jaccard(sets[big[i].key], sets[big[j].key])
        if score >= cfg["threshold"]:
            out[(big[i].key, big[j].key)] = score
    return out


def _allowed(project: Project) -> list[tuple[str, str]]:
    """Pairs of the verifier's `## Allowed clones (rule 5)` section of the conformance document."""
    text = project.text(project.doc("conformance"))
    if _ALLOWED not in text:
        return []
    section = re.split(r"(?m)^#{1,6} ", text.partition(_ALLOWED)[2], maxsplit=1)[0]
    pairs = []
    for m in re.finditer(r"(?m)^- `([^`,]+),\s*([^`]+)`", section):
        pairs.append(tuple(sorted((m.group(1).strip(), m.group(2).strip()))))
    return pairs


def _pair_findings(pairs: dict[tuple[str, str], str], allowed: list[tuple[str, str]], rule: str, expected: str) -> list[Finding]:
    return [Finding(rule, f"{a} ~ {b}", expected, observed, "merge them into one capability, or have the verifier list the pair in "
                    f"«{_ALLOWED}»", kind="clone", key=f"{a}~{b}")
            for (a, b), observed in pairs.items() if tuple(sorted((a, b))) not in allowed]


def _apply_debt(project: Project, findings: list[Finding]) -> list[Finding]:
    """`clone A~B` debt entries hide their pair; an entry that matches no clone fails with rule 11 (it only goes down)."""
    keys = {e.key for e in project.debt() if e.kind == "clone"}
    kept = [f for f in findings if f.kind != "clone" or f.key not in keys]
    seen = {f.key for f in findings if f.kind == "clone"}
    return kept + [Finding("11", f"clone {k}", "a current clone for a debt item", "none (fixed or gone)",
                           "remove it from the debt list") for k in sorted(keys - seen)]


# [fn:2916ad] clones.verify: fails every structural (rule 5b) and behavioural (rule 5c) clone pair not allowed by the verifier
#   type: governance · importance: high · effects: external · distinct_from: 776bf2 · verification: tests/test_clones.py · requirement: d2a46b,d33e7f
def verify_clones(project: Project) -> int:
    cfg = project.cfg["clones"]
    units = _units(project)
    structural = {pair: f"similarity {score:.2f}" for pair, score in _similar_pairs(units, cfg).items()}
    behavioural, problems, not_probed = probe_behaviour(project)
    allowed = _allowed(project)
    findings = _pair_findings(structural, allowed, "5b", f"similarity < {cfg['threshold']}")
    findings += _pair_findings(behavioural, allowed, "5c", "different outputs")
    clones = {tuple(sorted(p)) for p in [*structural, *behavioural]}
    findings += [Finding("5", f"allowed {a}, {b}", "a clone the verifier allowed", "not a clone (any more)",
                         f"remove it from «{_ALLOWED}»") for a, b in allowed if (a, b) not in clones]
    findings = _apply_debt(project, findings + problems)
    if not_probed:
        print(f"clones: {not_probed} pure functions not probed (no annotations)")
    return emit_summary("clones", findings, ok=len(units) if not findings else 0)
