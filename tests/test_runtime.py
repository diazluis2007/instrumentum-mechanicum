"""Tests of the L3 runtime gates (reqs d7f589, 0f8b85): trace, runtime callers, span audit and boundary-only mocks."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import support
from instrumentum.cli import main
from support import failures, make_repo, run, summaries

CASE = "AppTest.test_report"
FLOW_EDGE = {"caller": "src/app.py:report", "callee": "src/app.py:add", "test": "tests/test_app.py", "case": CASE}
SUB_TEST = '''import subprocess
import sys
import unittest


class SubTest(unittest.TestCase):
    def test_sub(self):
        code = "import sys; sys.path.insert(0, 'src'); import app; print(app.report(1, 2))"
        self.assertEqual(subprocess.run([sys.executable, "-c", code], check=False).returncode, 0)
'''
EXTRA = '''

def hidden():
    return 1


# [fn:aa0a03] sum.persist: writes a sum to a file
#   type: domain · importance: low · effects: {eff} · distinct_from: - · verification: tests/test_app.py · requirement: aa0001
def save(n):
    {body}


def _mid(a, b):
    return add(a, b)
'''


def lines_with(err: str, text: str) -> list[str]:
    return [f for f in failures(err) if text in f]


def app(eff: str = "write") -> str:
    body = "with open('sum.txt', 'w') as f:\n        f.write(str(n))" if eff == "write" else "return str(n)"
    return support._APP.replace("\n\nif __name__", EXTRA.format(eff=eff, body=body) + "\n\nif __name__")


def edge(caller: str, callee: str, case: str = CASE, test: str = "tests/test_app.py") -> dict:
    return {"caller": caller, "callee": callee, "test": test, "case": case}


class RuntimeCase(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def runtime(self, edges: list[dict], files: dict | None = None, level: str = "L3") -> tuple[int, str, str, Path]:
        repo = make_repo(self.tmp, level, {"src/app.py": app(), **(files or {})}, git_repo=False)
        trace = self.tmp / "trace.jsonl"
        trace.write_text("".join(json.dumps(e) + "\n" for e in edges), encoding="utf-8")
        rc, out, err = run(["runtime", "--trace", str(trace)], repo, main=main)
        return rc, out, err, repo


class TraceTest(RuntimeCase):
    def test_trace_records_the_calls_of_the_tests(self):
        # req: d7f589
        repo = make_repo(self.tmp, "L3", {"tests/test_sub.py": SUB_TEST}, git_repo=False)
        out = self.tmp / "t.jsonl"
        rc, _, err = run(["trace", "--out", str(out), "--", sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                         repo, main=main)
        lines = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rc, 0, msg=err)
        self.assertIn(FLOW_EDGE, lines)
        self.assertIn(edge("test:tests/test_app.py", "src/app.py:report"), lines)
        self.assertIn(edge("src/app.py:report", "src/app.py:add", "SubTest.test_sub", "tests/test_sub.py"), lines)


class RuntimeCallersTest(RuntimeCase):
    def test_runtime_caller_completes_the_static_analysis(self):
        # req: d7f589
        seen = self.runtime([FLOW_EDGE, edge("src/app.py:report", "src/app.py:hidden")])
        unseen = self.runtime([FLOW_EDGE])
        _, _, check_err = run(["check"], seen[3], main=main)
        hidden = [lines_with(err, "[rule 13] src/app.py hidden") for err in (seen[2], unseen[2], check_err)]
        self.assertEqual([len(x) for x in hidden], [0, 1, 0], msg=seen[2] + unseen[2])


class SpanAuditTest(RuntimeCase):
    def test_declared_span_must_be_observed(self):
        # req: d7f589
        rc, out, err, _ = self.runtime([edge("test:tests/test_app.py", "src/app.py:report"), edge("src/app.py:report", "src/app.py:hidden")])
        self.assertTrue(any(f.startswith("[FAIL] [rule 15] [fl:aa0f01] aa0a02 -> aa0a01") for f in failures(err)), msg=err)
        self.assertEqual(summaries(out)["runtime"][1] >= 1, True)

    def test_undeclared_call_with_effects_is_a_detour(self):
        # req: d7f589
        edges = [FLOW_EDGE, edge("src/app.py:report", "src/app.py:hidden"), edge("src/app.py:report", "src/app.py:save")]
        _, _, err_write, _ = self.runtime(edges)
        _, _, err_pure, _ = self.runtime(edges, {"src/app.py": app("none")})
        _, _, err_other, _ = self.runtime([FLOW_EDGE, edge("src/app.py:report", "src/app.py:hidden"),
                                           edge("src/app.py:report", "src/app.py:save", "AppTest.test_add")])
        self.assertTrue(any(f.startswith("[FAIL] [rule 15] [fl:aa0f01] aa0a02 -> aa0a03") for f in failures(err_write)), msg=err_write)
        self.assertFalse([f for f in failures(err_pure) if "[rule 15]" in f], msg=err_pure)
        self.assertFalse([f for f in failures(err_other) if "[rule 15]" in f], msg=err_other)

    def test_calls_through_untagged_helpers_count(self):
        # req: d7f589
        edges = [edge("src/app.py:report", "src/app.py:_mid"), edge("src/app.py:_mid", "src/app.py:add"),
                 edge("src/app.py:report", "src/app.py:hidden"), edge("src/app.py:report", "src/app.py:save")]
        rc, out, err, _ = self.runtime(edges, {"src/app.py": app("none")})
        self.assertEqual((rc, summaries(out)["runtime"][1]), (0, 0), msg=err)


TEST_WITH = '''import os
import sys
import unittest
from pathlib import Path
from unittest import mock
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import app  # noqa: E402


class AppTest(unittest.TestCase):
    def test_add(self):
        {marker} aa0001
        with {patch}:
            self.assertEqual(app.add(2, 3), 5)
'''


def flow_test(patch: str) -> dict:
    return {"tests/test_app.py": TEST_WITH.format(marker="# " + "req:", patch=patch)}


class BoundaryMockTest(RuntimeCase):
    def test_patching_a_project_module_fails(self):
        # req: 0f8b85
        _, _, err_internal, _ = self.runtime([FLOW_EDGE, edge("src/app.py:report", "src/app.py:hidden")], flow_test('patch("app.add", return_value=5)'))
        _, _, err_external, _ = self.runtime([FLOW_EDGE, edge("src/app.py:report", "src/app.py:hidden")], flow_test('patch("os.getcwd")'))
        self.assertTrue(any(f.startswith("[FAIL] [rule 14] [fl:aa0f01] tests/test_app.py:") for f in failures(err_internal)), msg=err_internal)
        self.assertFalse([f for f in failures(err_external) if "[rule 14]" in f], msg=err_external)

    def test_patch_object_on_a_project_module_fails(self):
        # req: 0f8b85
        _, _, err_internal, _ = self.runtime([FLOW_EDGE, edge("src/app.py:report", "src/app.py:hidden")], flow_test('mock.patch.object(app, "add")'))
        _, _, err_external, _ = self.runtime([FLOW_EDGE, edge("src/app.py:report", "src/app.py:hidden")], flow_test('mock.patch.object(os, "getcwd")'))
        self.assertTrue(any("[rule 14] [fl:aa0f01]" in f for f in failures(err_internal)), msg=err_internal)
        self.assertFalse([f for f in failures(err_external) if "[rule 14]" in f], msg=err_external)


if __name__ == "__main__":
    unittest.main()
