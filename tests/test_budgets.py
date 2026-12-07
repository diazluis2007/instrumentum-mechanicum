"""Tests of the per-layer test budget (req 331777): cases per requirement and time, unit and integration apart."""
import json
import tempfile
import unittest
from pathlib import Path

from instrumentum.cli import main
from support import failures, make_repo, run, summaries

INTEGRATION = "tests/integration/test_flow.py"
CFG = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py", "tests/integration/test_*.py"]}


def module(n: int, cls: str) -> str:
    """A test module with n cases citing requirement aa0001."""
    body = "".join(f"    def test_{i}(self):\n        # req: aa0001\n        self.assertTrue(True)\n\n" for i in range(n))
    return f"import unittest\n\n\nclass {cls}(unittest.TestCase):\n{body}"


def files(unit: int, integration: int, layered: bool) -> dict:
    """The fixture with `unit` cases in tests/test_more.py and `integration` cases in the integration file."""
    cfg = {**CFG, "testing": {"integration": ["tests/integration/*.py"]}} if layered else CFG
    return {"instrumentum.json": json.dumps(cfg), "tests/test_more.py": module(unit, "MoreTest"),
            INTEGRATION: module(integration, "FlowTest")}


def junit_case(file: str, seconds: str) -> str:
    return f'<testcase classname="t" name="c" file="{file}" time="{seconds}"/>'


class BudgetTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def scan(self, name: str, fixture: dict) -> tuple[int, str]:
        repo = make_repo(self.tmp / name, files=fixture, git_repo=False)
        _, out, err = run(["check"], repo, main=main)
        return summaries(out)["testing"][1], err

    def test_each_layer_has_its_own_budget(self):
        # req: 331777
        # tests/test_app.py already cites aa0001 once: 4 + 1 unit cases and 5 integration cases.
        layered, err = self.scan("a", files(4, 5, layered=True))
        flat, _ = self.scan("b", files(4, 5, layered=False))
        self.assertEqual((layered, flat > 0), (0, True), msg=err)

    def test_sixth_integration_case_fails(self):
        # req: 331777
        count, err = self.scan("a", files(0, 6, layered=True))
        self.assertGreaterEqual(count, 1)
        self.assertTrue(any(f.startswith("[FAIL] [rule §7] integration:aa0001:") for f in failures(err)), msg=err)

    def test_integration_cases_get_the_integration_time(self):
        # req: 331777
        repo = make_repo(self.tmp, files=files(0, 1, layered=True), git_repo=False)
        report = self.tmp / "r.xml"
        report.write_text(f"<testsuite>{junit_case(INTEGRATION, '2.0')}{junit_case('tests/test_app.py', '2.0')}</testsuite>",
                          encoding="utf-8")
        _, out, err = run(["run-tests", "--junit", str(report)], repo, main=main)
        slow = [f for f in failures(err) if "ms" in f]
        self.assertEqual((summaries(out)["tests"][1], len(slow)), (1, 1), msg=err)
        self.assertIn("tests/test_app.py:c", slow[0])


if __name__ == "__main__":
    unittest.main()
