"""Python adapter: units, references, honest effects, test cases and complexity, all by `ast` (rules 1, 2, 13; §7)."""

from __future__ import annotations

import ast
import re

EFFECTS = ("none", "read", "write", "external", "irreversible")
CALL_EFFECTS = {"open": "", "os.replace": "write", "os.rename": "write", "os.remove": "write", "os.fdopen": "write",
                "os.makedirs": "write", "os.mkdir": "write", "os.unlink": "write", "os.rmdir": "write",
                "tempfile.mkstemp": "write", "tempfile.mkdtemp": "write", "shutil.copy": "write", "shutil.copy2": "write",
                "shutil.copyfile": "write", "shutil.copytree": "write", "shutil.rmtree": "write", "shutil.move": "write",
                "subprocess.run": "external", "subprocess.Popen": "external", "subprocess.check_output": "external",
                "subprocess.check_call": "external", "subprocess.call": "external", "os.system": "external",
                "os.popen": "external", "urllib.request.urlopen": "external", "socket.socket": "external",
                "socket.create_connection": "external"}
METHOD_EFFECTS = {"read_text": "read", "read_bytes": "read", "glob": "read", "rglob": "read", "iterdir": "read",
                  "is_file": "read", "is_dir": "read", "exists": "read", "stat": "read", "write_text": "write",
                  "write_bytes": "write", "mkdir": "write", "unlink": "write", "touch": "write", "rmdir": "write"}
DECISIONS = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler, ast.comprehension, ast.match_case)


def _parse(text: str) -> ast.Module | None:
    try:
        return ast.parse(text)
    except SyntaxError:
        return None


# [fn:7aad7d] python-units.list: lists the functions and classes of a Python file with their line span and whether they are top level
#   type: adapter · importance: medium · effects: none · distinct_from: a6c18b · verification: tests/test_trace.py · requirement: 67771c,755ab7
def list_python_units(text: str) -> list[tuple[str, int, int, bool]]:
    """(name, first line, last line, top level) for every def, async def and class; empty on a syntax error."""
    tree = _parse(text)
    if tree is None:
        return []
    top = {id(n) for n in tree.body}
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return [(n.name, n.lineno, n.end_lineno or n.lineno, id(n) in top) for n in ast.walk(tree) if isinstance(n, kinds)]


# [fn:a6c18b] python-names.list: lists the names a Python file uses (names and attributes) with their line, without strings or comments
#   type: adapter · importance: medium · effects: none · distinct_from: 7aad7d · verification: tests/test_flows.py · requirement: 755ab7
def list_python_names(text: str) -> list[tuple[str, int]]:
    tree = _parse(text)
    if tree is None:
        return []
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            out.append((n.id, n.lineno))
        elif isinstance(n, ast.Attribute):
            out.append((n.attr, n.lineno))
    return out


def _dotted(func: ast.AST) -> str:
    parts = []
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    if isinstance(func, ast.Name):
        parts.append(func.id)
        return ".".join(reversed(parts))
    return ""


def _call_rank(call: ast.Call) -> int:
    name = _dotted(call.func)
    if name in ("open", "io.open"):
        mode = call.args[1] if len(call.args) > 1 else next((k.value for k in call.keywords if k.arg == "mode"), None)
        writes = isinstance(mode, ast.Constant) and set(str(mode.value)) & set("wax+")
        return EFFECTS.index("write" if writes else "read")
    if CALL_EFFECTS.get(name):
        return EFFECTS.index(CALL_EFFECTS[name])
    if name.startswith(("subprocess.", "socket.")):
        return EFFECTS.index("external")
    attr = call.func.attr if isinstance(call.func, ast.Attribute) else ""
    return EFFECTS.index(METHOD_EFFECTS[attr]) if attr in METHOD_EFFECTS else 0


def _observed(node: ast.AST, helpers: dict[str, ast.AST], seen: set[str]) -> int:
    rank = 0
    for x in ast.walk(node):
        if not isinstance(x, ast.Call):
            continue
        rank = max(rank, _call_rank(x))
        name = x.func.id if isinstance(x.func, ast.Name) else ""
        if name.startswith("_") and name in helpers and name not in seen:
            seen.add(name)
            rank = max(rank, _observed(helpers[name], helpers, seen))
    return rank


# [fn:a4c1f7] python-effects.compute: computes the highest effect a Python unit and the private helpers of its file perform
#   type: adapter · importance: medium · effects: none · distinct_from: 1714dc · verification: tests/test_trace.py · requirement: 5e12bf
def compute_python_effects(text: str, symbols: list[str]) -> dict[str, str]:
    """Observed effect (canonical word) of each top-level function or class in `symbols`; missing ones are omitted."""
    tree = _parse(text)
    if tree is None:
        return {}
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    funcs = {n.name: n for n in tree.body if isinstance(n, kinds)}
    return {s: EFFECTS[_observed(funcs[s], funcs, set())] for s in symbols if s in funcs}


def _ccn(fn: ast.AST) -> int:
    n = 1
    for x in ast.walk(fn):
        if isinstance(x, DECISIONS):
            n += 1
        elif isinstance(x, ast.BoolOp):
            n += len(x.values) - 1
    return n


def _is_assertion(call: ast.Call) -> bool:
    name = _callee(call)
    return name.startswith("assert") or name in ("fail", "raises")


def _callee(call: ast.Call) -> str:
    return call.func.id if isinstance(call.func, ast.Name) else call.func.attr if isinstance(call.func, ast.Attribute) else ""


def _own_asserts(fn: ast.AST) -> int:
    return sum(1 for x in ast.walk(fn) if isinstance(x, ast.Assert) or (isinstance(x, ast.Call) and _is_assertion(x)))


def _case_asserts(fn: ast.AST, defs: dict[str, list[ast.AST]]) -> int:
    """Assertions in `fn`; when none, those of the same-file functions it calls by name, transitively."""
    own = _own_asserts(fn)
    if own:
        return own
    seen: set[int] = {id(fn)}
    todo = [fn]
    while todo:
        cur = todo.pop()
        for x in ast.walk(cur):
            if isinstance(x, ast.Call):
                for d in defs.get(_callee(x), []):
                    if id(d) not in seen:
                        seen.add(id(d))
                        if _own_asserts(d):
                            return 1
                        todo.append(d)
    return 0


# [fn:1714dc] python-cases.list: lists the test cases of a Python test file with the requirements each cites and its complexity
#   type: adapter · importance: medium · effects: none · distinct_from: a4c1f7 · verification: tests/test_l1.py · requirement: 0ca988,dc5a17
def list_python_cases(text: str, citation: re.Pattern[str]) -> list[tuple[str, list[str], int, int, int]]:
    """(name, cited requirement IDs, cyclomatic complexity, line, assertions) of every `test*` function; empty on a syntax error.

    Assertions: `assert` statements and calls named `assert*`, `fail` or `raises` in the body; when there are none, a
    called function or method of the same file (by name, transitively) that has any makes the count 1.
    """
    tree = _parse(text)
    if tree is None:
        return []
    lines = text.splitlines()
    defs: dict[str, list[ast.AST]] = {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs.setdefault(n.name, []).append(n)
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            body = lines[n.lineno - 1 : n.end_lineno]
            reqs = [i for x in body if (m := citation.match(x)) for i in re.findall(r"[0-9a-f]{6}", m.group(1))]
            out.append((n.name, reqs, _ccn(n), n.lineno, _case_asserts(n, defs)))
    return out
