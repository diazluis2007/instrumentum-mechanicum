"""run-tests: judges test outcomes from JUnit XML (§7); the built-in python-unittest runner produces that XML too."""

from __future__ import annotations

import contextlib
import io
import re
import sys
import time
import traceback
import unittest
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from instrumentum.model import Project
from instrumentum.report import Finding, emit_summary

_XML_INVALID = re.compile("[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


@dataclass
class _Case:
    key: str
    ms: float
    failure: str | None
    skipped: bool


def _clean(text: str) -> str:
    """Replaces the characters XML 1.0 cannot carry."""
    return _XML_INVALID.sub("?", text)


def _first_line(text: str, fallback: str) -> str:
    return next((x.strip() for x in text.splitlines() if x.strip()), fallback)[:160]


def _read_cases(doc: ET.Element) -> list[_Case]:
    """Every <testcase> at any depth: failed with <failure> or <error>, skipped with <skipped>."""
    out = []
    for el in doc.iter("testcase"):
        key = f"{el.get('file') or el.get('classname') or ''}:{el.get('name') or ''}"
        try:
            ms = float(el.get("time") or 0) * 1000
        except ValueError:
            ms = 0.0
        bad = next((c for c in el if c.tag in ("failure", "error")), None)
        failure = None if bad is None else _first_line(bad.get("message") or bad.text or "", bad.tag)
        out.append(_Case(key, ms, failure, any(c.tag == "skipped" for c in el)))
    return out


class _Timed(unittest.TestResult):
    """Collects, per test id, its time, its first failure and its skip reason."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: dict[str, dict] = {}
        self._t0 = 0.0

    def _row(self, test: unittest.TestCase) -> dict:
        return self.rows.setdefault(test.id(), {"time": 0.0, "bad": None, "skip": None})

    def _bad(self, test: unittest.TestCase, tag: str, err: tuple) -> None:
        text = "".join(traceback.format_exception(*err))
        row = self._row(test)
        if row["bad"] is None:
            row["bad"] = (tag, _first_line(text.strip().splitlines()[-1] if text.strip() else "", tag), text)

    def startTest(self, test: unittest.TestCase) -> None:
        super().startTest(test)
        self._t0 = time.perf_counter()

    def stopTest(self, test: unittest.TestCase) -> None:
        self._row(test)["time"] = time.perf_counter() - self._t0
        super().stopTest(test)

    def addFailure(self, test: unittest.TestCase, err: tuple) -> None:
        super().addFailure(test, err)
        self._bad(test, "failure", err)

    def addError(self, test: unittest.TestCase, err: tuple) -> None:
        super().addError(test, err)
        self._bad(test, "error", err)

    def addSubTest(self, test: unittest.TestCase, _subtest: unittest.TestCase, err: tuple | None) -> None:
        if err is not None:
            self._bad(test, "failure" if issubclass(err[0], test.failureException) else "error", err)

    def addSkip(self, test: unittest.TestCase, reason: str) -> None:
        super().addSkip(test, reason)
        self._row(test)["skip"] = reason

    def addUnexpectedSuccess(self, test: unittest.TestCase) -> None:
        super().addUnexpectedSuccess(test)
        self._row(test)["bad"] = ("failure", "unexpected success", "unexpected success")


def _file_of(root: Path, classname: str) -> str:
    """Path relative to the root of the module that holds a test, or '' when it is unknown or outside the root."""
    parts = classname.split(".")
    for n in range(len(parts), 0, -1):
        path = getattr(sys.modules.get(".".join(parts[:n])), "__file__", None)
        if path:
            try:
                return Path(path).resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                return ""
    return ""


def _build_xml(root: Path, result: _Timed) -> str:
    suite = ET.Element("testsuite", {"name": "python-unittest", "tests": str(len(result.rows))})
    for test_id, row in result.rows.items():
        classname, _, name = test_id.rpartition(".")
        attrs = {"classname": _clean(classname), "name": _clean(name or test_id), "time": f"{row['time']:.6f}"}
        if (file := _file_of(root, classname)):
            attrs["file"] = file
        case = ET.SubElement(suite, "testcase", attrs)
        if row["bad"] is not None:
            tag, message, text = row["bad"]
            ET.SubElement(case, tag, {"message": _clean(message)}).text = _clean(text)
        elif row["skip"] is not None:
            ET.SubElement(case, "skipped", {"message": _clean(str(row["skip"]))})
    return ET.tostring(suite, encoding="unicode")


def _run_unittest(root: Path, start: Path) -> str:
    """Discovers and runs the tests silently; restores sys.path and drops the modules imported meanwhile."""
    before, saved_path, sink = set(sys.modules), list(sys.path), io.StringIO()
    result = _Timed()
    try:
        if start.is_dir():
            sys.path.append(str(root))
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                suite = unittest.TestLoader().discover(str(start), pattern="test*.py", top_level_dir=str(start))
                suite.run(result)
        return _build_xml(root, result)
    finally:
        sys.path[:] = saved_path
        for name in set(sys.modules) - before:
            del sys.modules[name]


def _blast_radius(project: Project, cases: list[_Case]) -> None:
    """One `[SKIP] KEY: blast radius …` line per skipped case: the flows verified by the case's file (§7.5)."""
    for c in (c for c in cases if c.skipped and c.failure is None):
        file = c.key.rsplit(":", 1)[0]
        flows = sorted(f"fl:{f.id}" for f in project.flows() if file and file in f.verification)
        print(f"[SKIP] {c.key}: blast radius {', '.join(flows) or 'none'}", file=sys.stderr)


def _judge(project: Project, cases: list[_Case]) -> int:
    testing = project.cfg["testing"]
    integration = set(project.glob(testing["integration"]))
    raised = {e.key: e.count for e in project.debt() if e.kind == "time" and e.count is not None}
    findings = []
    _blast_radius(project, cases)
    for c in cases:
        if c.failure is not None:
            findings.append(Finding("§7", c.key, "a green test", c.failure, "fix it"))
        cap = testing["integration_ms"] if c.key.rsplit(":", 1)[0] in integration else testing["unit_ms"]
        limit = raised.get(c.key, cap)
        if not c.skipped and c.ms > limit:
            findings.append(Finding("§7", c.key, f"≤ {limit} ms", f"{c.ms:.0f} ms", "speed up the test"))
    if not cases:
        findings.append(Finding("§7", "tests", "tests > 0", "0", "write them"))
    passing = sum(1 for c in cases if c.failure is None and not c.skipped)
    return emit_summary("tests", findings, ok=passing, skips=sum(1 for c in cases if c.skipped and c.failure is None))


# [fn:e12f20] tests.orchestrate: judges test outcomes from JUnit XML, or from the built-in runner, as failures, skips with their blast radius and slow cases
#   type: governance · importance: high · effects: external · distinct_from: 1967f5 · verification: tests/test_tools.py · requirement: 1341c2,331777,bc3870
def run_tests(project: Project, junit_files: list[str], junit_out: str) -> int:
    cases: list[_Case] = []
    if junit_files:
        for name in junit_files:
            try:
                cases += _read_cases(ET.parse(name).getroot())
            except (ET.ParseError, OSError):
                print(f"instrumentum: unreadable JUnit XML {name}", file=sys.stderr)
                return 2
    elif project.cfg["testing"]["runner"] == "junit":
        return emit_summary("tests", [Finding("§7", "tests", "JUnit XML files (--junit)", "none",
                                              "pass the reports of the project's runner")], ok=0)
    else:
        xml = _run_unittest(project.root, project.root / project.cfg["testing"]["dir"])
        if junit_out:
            Path(junit_out).parent.mkdir(parents=True, exist_ok=True)
            Path(junit_out).write_text(xml, encoding="utf-8")
        cases = _read_cases(ET.fromstring(xml))
    return _judge(project, cases)
