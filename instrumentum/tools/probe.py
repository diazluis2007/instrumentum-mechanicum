"""Behavioural probe of rule 5c: pure Python functions with the same annotated signature run on the same seeded inputs."""

from __future__ import annotations

import ast
import hashlib
import json
import random
import subprocess
import sys

from instrumentum.model import Project
from instrumentum.report import Finding

_SCALARS = {"int", "float", "str", "bool", "None"}
_BOUNDARY = {"int": [0, 1, -1, 2**31 - 1, -(2**31)], "float": [0.0, 1.0, -1.0, 0.5, 1e300], "str": ["", "a", " ", "ñ", "0"],
             "bool": [True, False], "None": [None]}

# Runs in a separate interpreter: imports each module by path, calls every function on every input with a time limit per
# call (an expired call marks the rest of that function as timed out) and prints one JSON document.
_RUNNER = r'''
import copy, importlib.util, json, signal, sys
job = json.load(sys.stdin)
sys.path[:0] = job["paths"]
class Expired(Exception):
    pass
def on_alarm(*_):
    raise Expired()
signal.signal(signal.SIGALRM, on_alarm)
def norm(v):
    if isinstance(v, bool) or v is None:
        return repr(v)
    if isinstance(v, float):
        return "f:" + format(v, ".12g")
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return [[norm(k), norm(x)] for k, x in sorted(v.items(), key=lambda kv: repr(kv[0]))]
    return repr(v)
modules, results = {}, []
for group in job["groups"]:
    rows = []
    for fn in group["functions"]:
        try:
            if fn["file"] not in modules:
                spec = importlib.util.spec_from_file_location("_probe_%d" % len(modules), fn["file"])
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                modules[fn["file"]] = mod
            target = getattr(modules[fn["file"]], fn["name"])
        except BaseException as e:
            rows.append("!import:" + type(e).__name__)
            continue
        outs, expired = [], False
        for args in group["inputs"]:
            if expired:
                outs.append("!timeout")
                continue
            signal.setitimer(signal.ITIMER_REAL, job["call_s"])
            try:
                outs.append(norm(target(*copy.deepcopy(args))))
            except Expired:
                outs.append("!timeout")
                expired = True
            except BaseException as e:
                outs.append("!" + type(e).__name__)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
        rows.append(outs)
    results.append(rows)
print(json.dumps(results))
'''


def _type_of(node: ast.expr | None) -> tuple | None:
    """A supported annotation as a nested tuple (`("int",)`, `("list", T)`, `("dict", T)`, `("opt", T)`), else None."""
    if isinstance(node, ast.Constant) and node.value is None:
        return ("None",)
    if isinstance(node, ast.Name) and node.id in _SCALARS:
        return (node.id,)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left, right = _type_of(node.left), _type_of(node.right)
        inner = left if right == ("None",) else right if left == ("None",) else None
        return ("opt", inner) if inner else None
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        head, arg = node.value.id, node.slice
        if head in ("list", "Optional"):
            inner = _type_of(arg)
            return (("list" if head == "list" else "opt"), inner) if inner else None
        if head == "dict" and isinstance(arg, ast.Tuple) and len(arg.elts) == 2 and _type_of(arg.elts[0]) == ("str",):
            inner = _type_of(arg.elts[1])
            return ("dict", inner) if inner else None
    return None


def _boundary(t: tuple) -> list:
    if t[0] in _BOUNDARY:
        return list(_BOUNDARY[t[0]])
    inner = _boundary(t[1])
    if t[0] == "list":
        return [[], [inner[0]], inner[:3]]
    if t[0] == "dict":
        return [{}, {"a": inner[0]}]
    return [None, *inner]


def _generate(t: tuple, rng: random.Random):
    kind = t[0]
    if kind == "int":
        return rng.randint(-10**6, 10**6)
    if kind == "float":
        return rng.uniform(-1e6, 1e6)
    if kind == "str":
        return "".join(rng.choice("abcxyz019 ñ-_") for _ in range(rng.randint(0, 12)))
    if kind == "bool":
        return rng.random() < 0.5
    if kind == "None":
        return None
    if kind == "list":
        return [_generate(t[1], rng) for _ in range(rng.randint(2, 6))]
    if kind == "dict":
        return {f"k{rng.randint(0, 99)}": _generate(t[1], rng) for _ in range(rng.randint(1, 4))}
    return None if rng.random() < 0.2 else _generate(t[1], rng)


def _inputs(signature: tuple, seed: int, count: int) -> tuple[list[list], int]:
    """(boundary inputs followed by `count` generated inputs, number of boundary inputs) for one signature."""
    bounds = [_boundary(t) for t in signature]
    width = max(len(b) for b in bounds)
    boundary = [[b[j % len(b)] for b in bounds] for j in range(width)]
    rng = random.Random(seed + int(hashlib.blake2b(repr(signature).encode(), digest_size=4).hexdigest(), 16))
    return boundary + [[_generate(t, rng) for t in signature] for _ in range(count)], len(boundary)


def _statements(fn: ast.FunctionDef) -> int:
    return sum(isinstance(n, ast.stmt) for n in ast.walk(fn)) - 1


def _candidates(project: Project) -> tuple[dict[tuple, list[tuple[str, str, int]]], int]:
    """Pure tagged top-level Python functions above the statement threshold, grouped by annotated signature, and how many
    could not be probed for lack of usable annotations."""
    groups: dict[tuple, list[tuple[str, str, int]]] = {}
    missing = 0
    trees: dict[str, dict[str, ast.FunctionDef]] = {}
    for t in project.tags():
        if t.effects != "none" or not t.symbol or project.language(t.file) != "python":
            continue
        if t.file not in trees:
            try:
                body = ast.parse(project.text(t.file)).body
            except SyntaxError:
                body = []
            trees[t.file] = {n.name: n for n in body if isinstance(n, ast.FunctionDef)}
        fn = trees[t.file].get(t.symbol)
        if fn is None or _statements(fn) <= project.cfg["clones"]["min_statements"]:
            continue
        a = fn.args
        params = [_type_of(x.annotation) for x in [*a.posonlyargs, *a.args]]
        if not params or None in params or a.vararg or a.kwarg or a.kwonlyargs:
            missing += 1
            continue
        groups.setdefault(tuple(params), []).append((t.file, fn.name, fn.lineno))
    return groups, missing


def _same(a: list | str, b: list | str, n_boundary: int) -> bool:
    """Equal outputs on every input, and at least two different values among the generated ones: agreement on boundary
    inputs, or one constant answer to every generated input, means the probe never reached the behaviour."""
    if isinstance(a, str) or isinstance(b, str) or a != b:
        return False
    values = {json.dumps(x) for x in a[n_boundary:] if not (isinstance(x, str) and x.startswith("!"))}
    return len(values) >= 2


# [fn:7ff8e9] behaviour.compute: runs pure functions of the same signature on seeded inputs and returns the pairs that never differ
#   type: governance · importance: high · effects: external · distinct_from: 2916ad · verification: tests/test_clones.py · requirement: d33e7f
def probe_behaviour(project: Project) -> tuple[dict[tuple[str, str], str], list[Finding], int]:
    cfg = project.cfg["clones"]
    groups, missing = _candidates(project)
    jobs = []
    for signature, fns in sorted(groups.items(), key=lambda kv: repr(kv[0])):
        if len(fns) > 1:
            inputs, n_boundary = _inputs(signature, cfg["seed"], cfg["probes"])
            jobs.append((sorted(fns, key=lambda f: (f[0], f[2])), inputs, n_boundary))
    if not jobs:
        return {}, [], missing
    root = str(project.root)
    job = {"paths": [root], "call_s": cfg["call_ms"] / 1000,
           "groups": [{"functions": [{"file": f"{root}/{f}", "name": n} for f, n, _ in fns], "inputs": inputs} for fns, inputs, _ in jobs]}
    try:
        p = subprocess.run([sys.executable, "-c", _RUNNER], input=json.dumps(job), capture_output=True, text=True,
                           timeout=cfg["timeout"], cwd=root, check=False)
        results = json.loads(p.stdout)
    except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError) as e:
        return {}, [Finding("5c", "behavioural probe", "a finished probe", type(e).__name__, "raise clones.timeout or fix the probed modules")], missing
    pairs: dict[tuple[str, str], str] = {}
    problems: list[Finding] = []
    for (fns, inputs, n_boundary), rows in zip(jobs, results):
        for (f, n, _), row in zip(fns, rows):
            if isinstance(row, str):
                problems.append(Finding("5c", f"{f}:{n}", "an importable module", row[1:], "make the module importable without side effects"))
        for i in range(len(fns)):
            for j in range(i + 1, len(fns)):
                if _same(rows[i], rows[j], n_boundary):
                    pairs[(f"{fns[i][0]}:{fns[i][1]}", f"{fns[j][0]}:{fns[j][1]}")] = f"identical on {len(inputs)} inputs"
    return pairs, problems, missing
