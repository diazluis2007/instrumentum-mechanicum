"""CLI tests of rule 27: the Impact trailer of each branch commit (base v1.4.0)."""
import json
import re
import unittest

from support import git
from test_impact import ADD_DIGEST, Base, with_rule


class TrailerTest(Base):
    def test_commit_without_trailer_fails_and_hides_the_digest(self):
        # req: 1c6b0d
        self.edit_add_commit()
        rc, out, err = self.check()
        found = with_rule(err, "27", "commit ")
        self.assertEqual(rc, 1)
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("fn:aa0a01", found[0])
        self.assertIn("graph impact --commit", found[0])
        self.assertNotIn(ADD_DIGEST, out + err)
        self.assertIn("none", found[0])
        git(self.repo, "commit", "--amend", "-q", "-m", "edit add\n\nImpact: 000000000000")
        found = with_rule(self.check()[2], "27", "commit ")
        self.assertEqual(len(found), 1, msg=found)
        self.assertIn("000000000000", found[0])

    def test_trailer_from_graph_impact_passes(self):
        # req: 1c6b0d
        self.edit_add_commit()
        _, out, _ = self.impact("--commit", "HEAD")
        digest = re.search(r"^Impact: ([0-9a-f]{12})$", out, re.M).group(1)
        self.assertEqual(digest, ADD_DIGEST)
        git(self.repo, "commit", "--amend", "-q", "-m", f"edit add\n\nImpact: {digest}")
        _, _, err = self.check()
        self.assertEqual(with_rule(err, "27"), [], msg=err)

    def test_commit_without_changed_ids_passes(self):
        # req: 1c6b0d
        git(self.repo, "checkout", "-q", "-b", "work")
        self.branch_commit({"README.md": "# Sample\n\nHigh-importance capabilities: [fn:aa0a01] sum.compute.\n\nMore.\n"}, "docs")
        _, _, err = self.check()
        self.assertEqual(with_rule(err, "27"), [], msg=err)

    def test_too_many_commits_fail_once_for_the_branch(self):
        # req: 1c6b0d
        cfg = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"], "process": {"impact_commits": 1}}
        self.branch_commit({"instrumentum.json": json.dumps(cfg)}, "config")
        git(self.repo, "checkout", "-q", "-b", "work")
        self.branch_commit({"CHANGELOG.md": (self.repo / "CHANGELOG.md").read_text() + "\n"}, "one")
        self.branch_commit({"CHANGELOG.md": (self.repo / "CHANGELOG.md").read_text() + "\n"}, "two")
        _, _, err = self.check()
        self.assertEqual(len(with_rule(err, "27", "branch")), 1, msg=err)
        self.assertEqual(with_rule(err, "27", "commit "), [], msg=err)


class EarlierBaseTest(Base):
    version = "1.3.0"

    def test_earlier_base_runs_no_rule_27(self):
        # req: 1c6b0d
        self.edit_add_commit()
        _, _, err = self.check()
        self.assertEqual(with_rule(err, "27"), [], msg=err)


if __name__ == "__main__":
    unittest.main()
