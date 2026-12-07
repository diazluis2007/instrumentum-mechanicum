"""evals: golden scenarios run as separate processes, and invariants loaded from the configured files (rule 21)."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from instrumentum.model import Project
from instrumentum.report import Finding, emit_summary

_PACKAGE_PARENT = Path(__file__).resolve().parents[2]


def _steps(path: Path) -> list[list[str]] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    ok = isinstance(data, list) and all(isinstance(s, list) and all(isinstance(a, str) for a in s) for s in data)
    return data if ok else None


def _resolve_command(command: list[str], root: Path) -> list[str]:
    """The configured command with each relative path to an existing file of the root made absolute."""
    out = []
    for el in command:
        cand = root / el
        out.append(str(cand.resolve()) if el and not os.path.isabs(el) and cand.is_file() else el)
    return out


def _transcript(cfg: dict, argv: list[str], work: Path, steps: list[list[str]], root: Path) -> str:
    ev = cfg["evals"]
    env = dict(os.environ)
    if ev.get("command"):
        full = _resolve_command(ev["command"], root)
    else:
        env["PYTHONPATH"] = os.pathsep.join([str(_PACKAGE_PARENT)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
        full = list(argv)
        if len(full) > 1 and not full[1].startswith("-"):
            full[1] = os.path.abspath(full[1])
    out = ""
    for step in steps:
        try:
            r = subprocess.run([*full, *step], cwd=work, env=env, capture_output=True, text=True, timeout=ev["timeout"], check=False)
            out += f"$ {ev['display']} {' '.join(step)}\nrc {r.returncode}\n{r.stdout}{r.stderr}"
        except subprocess.TimeoutExpired:
            out += f"$ {ev['display']} {' '.join(step)}\nrc timeout after {ev['timeout']} s\n"
    return out


def _scenario(project: Project, argv: list[str], scenario: Path) -> list[Finding]:
    name = scenario.name
    expected, steps_file = scenario / "expected.txt", scenario / "steps.json"
    if not expected.is_file() or not steps_file.is_file():
        return [Finding("21", f"evals {name}", "steps.json and expected.txt", "missing", "write the golden scenario")]
    steps = _steps(steps_file)
    if steps is None:
        return [Finding("21", f"evals {name}", "steps.json as a list of argument lists", "unreadable", "fix steps.json")]
    with tempfile.TemporaryDirectory() as d:
        work = Path(d) / "repo"
        if (scenario / "repo").is_dir():
            shutil.copytree(scenario / "repo", work, symlinks=True)
        else:
            work.mkdir()
        got = _transcript(project.cfg, argv, work, steps, project.root).splitlines()
    want = expected.read_text(encoding="utf-8", errors="replace").splitlines()
    for k in range(max(len(want), len(got))):
        a, b = (want[k] if k < len(want) else "<end>"), (got[k] if k < len(got) else "<end>")
        if a != b:
            return [Finding("21", f"evals {name} line {k + 1}", repr(a)[:100], repr(b)[:100], "fix the code or review the golden")]
    return []


def _load_invariants(project: Project) -> tuple[list[tuple[str, Callable]], list[Finding]]:
    """Every callable invariant_* of each configured file that exists, sorted by name, plus the files that failed to load."""
    found: list[tuple[str, Callable]] = []
    problems: list[Finding] = []
    for i, rel in enumerate(project.cfg["evals"]["invariants"]):
        if not project.exists(rel):
            continue
        modname = f"_instrumentum_invariants_{i}"
        sys.path.insert(0, str(project.root))
        try:
            spec = importlib.util.spec_from_file_location(modname, project.root / rel)
            module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
            sys.modules[modname] = module
            spec.loader.exec_module(module)  # type: ignore[union-attr]
            found += sorted((n, f) for n, f in vars(module).items() if n.startswith("invariant_") and callable(f))
        except (Exception, SystemExit) as e:  # noqa: BLE001 - an invariants file is untrusted code: its failure is a finding
            problems.append(Finding("21", f"evals invariant {rel}", "a loadable invariants file", f"{type(e).__name__}: {e}"[:160],
                                    "fix the invariants file"))
        finally:
            sys.path.remove(str(project.root))
    return found, problems


def _run_invariant(fn: Callable) -> list[str]:
    try:
        got = fn()
        return [got] if isinstance(got, str) else [str(v) for v in (got or [])]
    except (Exception, SystemExit) as e:  # noqa: BLE001 - an invariant is untrusted code: its failure is a violation
        return [f"raised {type(e).__name__}: {e}"]


# [fn:1967f5] evals.orchestrate: runs the golden scenarios as separate processes and the invariants of the configured files (rule 21)
#   type: governance · importance: high · effects: external · distinct_from: e12f20 · verification: tests/test_evals_sync.py · requirement: ab18fe
def run_evals(project: Project, self_argv: list[str]) -> int:
    findings: list[Finding] = []
    ok = 0
    base = project.root / project.cfg["evals"]["scenarios"]
    for scenario in (sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []):
        found = _scenario(project, self_argv, scenario)
        findings += found
        ok += not found
    invariants, problems = _load_invariants(project)
    findings += problems
    for name, fn in invariants:
        found = [Finding("21", f"evals invariant {name}", "no violations", v[:160], "fix the code or review the invariant")
                 for v in _run_invariant(fn)]
        findings += found
        ok += not found
    for name in [m for m in sys.modules if m.startswith("_instrumentum_invariants_")]:
        del sys.modules[name]
    if not ok and not findings:
        findings.append(Finding("21", "evals/", "at least one scenario or invariant", "none", "write them"))
    return emit_summary("evals", findings, ok=ok)
