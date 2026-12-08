"""L3 runtime gates (ADR-11): `trace` records the calls the tests make; `runtime` audits rules 13, 14 and 15 against them."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from instrumentum.gates.flows import check_callers
from instrumentum.gates.redundancy import check_footprints
from instrumentum.model import Project
from instrumentum.report import Finding, emit_summary

# `sitecustomize` of every Python process under `trace`: keeps the distinct calls into the project's
# Python functions and the source lines each test case ran, and appends them at exit.
_SITECUSTOMIZE = r'''
import atexit, json, os, subprocess, sys, threading
_cfg = json.loads(os.environ["INSTRUMENTUM_TRACE"])
_src = {os.path.join(_cfg["root"], f): f for f in _cfg["sources"]}
_tests = {os.path.join(_cfg["root"], f): f for f in _cfg["tests"]}
_inherited = tuple(os.environ.get("INSTRUMENTUM_TRACE_FROM", "\t").split("\t", 1))
_seen, _kind, _lines = set(), {}, {}
def _where(filename):
    if filename not in _kind:
        path = os.path.abspath(filename)
        _kind[filename] = ("src", _src[path]) if path in _src else ("test", _tests[path]) if path in _tests else None
    return _kind[filename]
def _origin(f):
    # (nearest source or test frame as caller, test file, qualified name of the outermost frame of that file)
    caller, test, case = "", "", ""
    while f is not None:
        w = _where(f.f_code.co_filename)
        if w and not caller:
            caller = w[1] + ":" + f.f_code.co_qualname if w[0] == "src" else "test:" + w[1]
        if w and w[0] == "test" and test in ("", w[1]):
            test, case = w[1], f.f_code.co_qualname
        f = f.f_back
    return (caller, test, case) if test else (caller, *_inherited)
def _trace(frame, event, _arg):
    if event != "call":
        return None
    here = _where(frame.f_code.co_filename)
    if not here or here[0] != "src":
        return None
    caller, test, case = _origin(frame.f_back)
    _seen.add((caller, here[1] + ":" + frame.f_code.co_qualname, test, case))
    ran, name = _lines.setdefault((test, case), set()), here[1]
    def _line(f, ev, _a):
        if ev == "line":
            ran.add(name + ":" + str(f.f_lineno))
        return _line
    return _line
_popen_init = subprocess.Popen.__init__
def _popen(self, *args, **kwargs):
    _, test, case = _origin(sys._getframe(1))
    kwargs["env"] = {**(kwargs.get("env") or os.environ), "INSTRUMENTUM_TRACE_FROM": test + "\t" + case}
    _popen_init(self, *args, **kwargs)
subprocess.Popen.__init__ = _popen
def _flush():
    sys.settrace(None)
    lines = "".join(json.dumps({"caller": c, "callee": e, "test": t, "case": k}) + "\n" for c, e, t, k in sorted(_seen))
    lines += "".join(json.dumps({"lines": sorted(v), "test": t, "case": k}) + "\n" for (t, k), v in sorted(_lines.items()) if t)
    with open(_cfg["out"], "a", encoding="utf-8") as fh:
        fh.write(lines)
atexit.register(_flush)
threading.settrace(_trace)
sys.settrace(_trace)
'''
_DETOUR = ("write", "external", "irreversible")
_EDGE = re.compile(r"([0-9a-f]{6})\s*(->\??|→)\s*(?=([0-9a-f]{6}))")
_PATCHES = {"patch", "patch.object", "patch.dict", "mock.patch", "mock.patch.object", "mock.patch.dict",
            "unittest.mock.patch", "unittest.mock.patch.object", "unittest.mock.patch.dict"}


# [fn:13468e] calls.fetch: runs a command with a tracer that records the calls into the project's Python functions and the lines each test case ran
#   type: public_surface · importance: high · effects: external · distinct_from: - · verification: tests/test_runtime.py · requirement: d7f589
def trace_command(project: Project, out: str, command: list[str]) -> int:
    python = [rel for rel in project.sources() if project.language(rel) == "python"]
    config = {"root": str(project.root.resolve()), "sources": python, "tests": project.test_files(), "out": str(Path(out).resolve())}
    with tempfile.TemporaryDirectory() as d:
        Path(d, "sitecustomize.py").write_text(_SITECUSTOMIZE, encoding="utf-8")
        env = {**os.environ, "INSTRUMENTUM_TRACE": json.dumps(config),
               "PYTHONPATH": os.pathsep.join([d, *([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else [])])}
        try:
            return subprocess.run(command, cwd=project.root, env=env, check=False).returncode
        except OSError as e:
            print(f"instrumentum: trace: cannot run {command[0]}: {e}", file=sys.stderr)
            return 2


Edge = tuple[str, str, str, str]  # caller, callee, test file, test case


def _read_trace(path: str) -> tuple[list[Edge], dict[str, set[str]]]:
    """Call edges, and the executed source lines per `TESTFILE:CASE` (case: last part of the qualified name)."""
    edges, ran = [], {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if "lines" in rec:
            key = f"{rec['test']}:{str(rec['case']).split('.')[-1]}"
            ran.setdefault(key, set()).update(str(x) for x in rec["lines"])
            continue
        edges.append((str(rec.get("caller", "")), str(rec["callee"]), str(rec.get("test", "")), str(rec.get("case", ""))))
    return edges, ran


def _unit(qualified: str) -> str:
    """`FILE:QUALNAME` → `FILE:NAME` of the top-level unit (a method or a nested function belongs to its outer name)."""
    rel, _, qual = qualified.partition(":")
    return f"{rel}:{qual.split('.')[0]}"


def _callers(project: Project, edges: list[Edge]) -> list[Finding]:
    """Rule 13 at L3: the static findings minus the units an observed production function called."""
    called = {_unit(callee) for caller, callee, _, _ in edges if caller and not caller.startswith("test:") and _unit(caller) != _unit(callee)}
    debt = {e.key for e in project.debt() if e.kind == "no-caller"}
    out = []
    for f in check_callers(project):
        rel, _, name = f.obj.partition(" ")
        if f"{rel}:{name}" not in called and f.key not in debt:
            out.append(Finding("13", f.obj, "a production caller, static or observed by trace", "none", "call it from production code or delete it"))
    return out


def _tagged_edges(tag_of: dict[str, str], edges: list[Edge]) -> set[tuple[str, str]]:
    """Calls between tagged capabilities, through untagged functions in between; a unit calling itself is no span."""
    graph: dict[str, set[str]] = {}
    for caller, callee, _, _ in edges:
        if caller and not caller.startswith("test:") and _unit(caller) != _unit(callee):
            graph.setdefault(_unit(caller), set()).add(_unit(callee))
    out = set()
    for start in (u for u in graph if u in tag_of):
        stack, seen = list(graph[start]), {start}
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            if node in tag_of:
                out.add((tag_of[start], tag_of[node]))
            else:
                stack.extend(graph.get(node, ()))
    return out


def _spans(project: Project) -> list[tuple[object, list[tuple[str, str, bool]]]]:
    """(flow, [(from, to, conditional)]) from the spans field of each flow."""
    key = project.cfg["grammar"]["flows"]["fields"]["spans"]
    return [(f, [(a, b, op == "->?") for a, op, b in _EDGE.findall(f.fields.get(key, ""))]) for f in project.flows()]


def _span_audit(project: Project, edges: list[Edge]) -> list[Finding]:
    """Rule 15: declared unconditional spans observed in the flow's test file; no undeclared detour with effects in the
    test cases that exercise the flow (those that observed all its unconditional spans)."""
    effects = {t.id: t.effects for t in project.tags()}
    python = {t.id for t in project.tags() if project.language(t.file) == "python"}
    tag_of = {f"{t.file}:{t.symbol}": t.id for t in project.tags() if t.symbol}
    by_case: dict[tuple[str, str], list[Edge]] = {}
    for e in edges:
        by_case.setdefault((e[2], e[3]), []).append(e)
    observed_by_case = {k: _tagged_edges(tag_of, v) for k, v in by_case.items()}
    out = []
    for flow, spans in _spans(project):
        declared = {(a, b) for a, b, _ in spans}
        members = {x for a, b, _ in spans for x in (a, b)}
        cases = [obs for (test, _), obs in observed_by_case.items() if test == flow.verification]
        observed = set().union(*cases) if cases else set()
        for a, b, conditional in spans:
            if not conditional and a in python and b in python and (a, b) not in observed:
                out.append(Finding("15", f"[fl:{flow.id}] {a} -> {b}", f"a call observed in {flow.verification}", "not called",
                                   "exercise the flow in its test or fix the spans"))
        required = {(a, b) for a, b, conditional in spans if not conditional} or declared
        detours = set().union(*(obs - declared for obs in cases if required <= obs)) if cases else set()
        for a, b in sorted(detours):
            if a in members and effects.get(b) in _DETOUR:
                out.append(Finding("15", f"[fl:{flow.id}] {a} -> {b}", "only the declared spans", f"an undeclared call with effects {effects[b]}",
                                   "declare the span or remove the detour"))
    return out


def _module_names(project: Project) -> set[str]:
    """Every dotted name of every Python source file: `src/app.py` → `src.app` and `app`."""
    names = set()
    for rel in project.sources():
        if rel.endswith(".py"):
            parts = rel[:-3].split("/")
            parts = parts[:-1] if parts[-1] == "__init__" else parts
            names |= {".".join(parts[i:]) for i in range(len(parts))}
    return names


def _internal(target: str, modules: set[str]) -> bool:
    parts = target.split(".")
    return any(".".join(parts[:i]) in modules for i in range(1, len(parts) + 1))


def _patch_findings(flow_id: str, rel: str, text: str, modules: set[str]) -> list[Finding]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    imported: dict[str, str] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imported |= {(a.asname or a.name.split(".")[0]): (a.name if a.asname else a.name.split(".")[0]) for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            imported |= {(a.asname or a.name): f"{n.module}.{a.name}" for a in n.names}
    out = []
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and ast.unparse(n.func) in _PATCHES and n.args):
            continue
        arg = n.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            target = arg.value
        else:
            head = ast.unparse(arg).split(".")[0]
            target = imported.get(head, head) + ast.unparse(arg)[len(head):]
        if _internal(target, modules):
            out.append(Finding("14", f"[fl:{flow_id}] {rel}:{n.lineno}", "mocks only at external boundaries", f"a mock of {target}",
                               "use the real component, or mock the external dependency it calls"))
    return out


def _mocks(project: Project) -> list[Finding]:
    """Rule 14: no `patch` of a project module in the verification test file of a flow."""
    modules = _module_names(project)
    out = []
    for flow in project.flows():
        if flow.verification.endswith(".py") and project.exists(flow.verification):
            out += _patch_findings(flow.id, flow.verification, project.text(flow.verification), modules)
    return out


# [fn:9a57ca] runtime.verify: audits runtime callers (rule 13), boundary-only mocks (rule 14) and observed spans (rule 15) from a trace
#   type: governance · importance: high · effects: read · distinct_from: 5e0a77 · verification: tests/test_runtime.py · requirement: d7f589,0f8b85
def verify_runtime(project: Project, trace: str) -> int:
    try:
        edges, ran = _read_trace(trace)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return emit_summary("runtime", [Finding("15", trace, "a readable trace from `instrumentum trace`", type(e).__name__,
                                                "run the tests under trace first")], ok=0)
    findings = _callers(project, edges) + _mocks(project) + _span_audit(project, edges)
    if project.v120():
        findings += check_footprints(project, ran)
    return emit_summary("runtime", findings, ok=len(project.flows()) + 1 if not findings else 0)
