"""Integration tests of `dominance`: bounded mutation of a disputed test pair (req 359533, §10.2)."""
import json
import tempfile
import unittest
from pathlib import Path

from support import make_repo, run

from instrumentum.cli import main

_C = "# " + "req:"
APP = "def sign(x):\n    if x > 0:\n        return 1\n    return 0\n"
TESTS = f'''import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import app  # noqa: E402


class AppTest(unittest.TestCase):
    def test_pos(self):
        {_C} aa0001
        self.assertEqual(app.sign(5), 1)

    def test_pos_again(self):
        {_C} aa0001
        self.assertEqual(app.sign(7), 1)

    def test_neg(self):
        {_C} aa0001
        self.assertEqual(app.sign(-5), 0)

    def test_both(self):
        {_C} aa0001
        self.assertEqual((app.sign(5), app.sign(-5)), (1, 0))

    def test_wrong(self):
        {_C} aa0001
        self.assertEqual(app.sign(5), 2)
'''
RAN = {"test_pos": [2, 3], "test_pos_again": [2, 3], "test_neg": [2, 4], "test_both": [2, 3, 4], "test_wrong": [2, 3]}


def snapshot(repo: Path) -> dict:
    return {p.relative_to(repo).as_posix(): p.read_bytes() for p in sorted(repo.rglob("*")) if p.is_file()}


class DominanceTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)
        self.repo = make_repo(self.tmp, "L3", {"src/app.py": APP, "tests/test_app.py": TESTS}, git_repo=False)
        self.trace = self.tmp / "trace.jsonl"
        self.trace.write_text("".join(json.dumps({"lines": [f"src/app.py:{n}" for n in lines], "test": "tests/test_app.py",
                                                  "case": f"AppTest.{case}"}) + "\n" for case, lines in RAN.items()), encoding="utf-8")

    def pair(self, a: str, b: str) -> tuple[int, str, str]:
        return run(["dominance", "--trace", str(self.trace), "--pair", f"tests/test_app.py:{a}~tests/test_app.py:{b}"],
                   self.repo, main=main)

    def test_each_case_killing_its_own_mutant_is_not_redundant(self):
        # req: 359533
        before = snapshot(self.repo)
        rc, out, err = self.pair("test_neg", "test_pos")
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("not redundant", out)
        self.assertEqual(snapshot(self.repo), before)

    def test_strictly_larger_kill_set_is_kept(self):
        # req: 359533
        rc, out, err = self.pair("test_both", "test_pos")
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("keep tests/test_app.py:test_both, delete tests/test_app.py:test_pos", out)

    def test_same_kills_found_without_naming_the_pair(self):
        # req: 359533
        rc, out, err = run(["dominance", "--trace", str(self.trace)], self.repo, main=main)
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("test_pos ~ tests/test_app.py:test_pos_again: same kills", out)

    def test_failing_case_or_missing_footprint_is_undecided(self):
        # req: 359533
        failing = self.pair("test_pos", "test_wrong")[1]
        unseen = self.pair("test_pos", "test_unknown")[1]
        cfg = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"], "dominance": {"timeout": 0}}
        (self.repo / "instrumentum.json").write_text(json.dumps(cfg), encoding="utf-8")
        spent = self.pair("test_neg", "test_pos")[1]
        self.assertEqual(("undecided" in failing, "undecided" in unseen, "budget of 0 s ran out" in spent), (True, True, True),
                         msg=failing + unseen + spent)

    def test_trace_is_required(self):
        # req: 359533
        self.assertEqual(run(["dominance"], self.repo, main=main)[0], 2)
        self.assertEqual(run(["dominance", "--trace", str(self.trace), "--pair", "bad"], self.repo, main=main)[0], 2)


if __name__ == "__main__":
    unittest.main()
