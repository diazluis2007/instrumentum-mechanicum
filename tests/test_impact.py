"""Acceptance tests of `graph impact` (09c928) and of rule 27, the impact trailer (1c6b0d)."""
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

import support
from instrumentum.cli import main
from support import commit_all, failures, git, make_repo, run, write

SPEC = "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md"
NONE = "impact: no existing capability or contract changed"
ADD_DIGEST = hashlib.sha256(
    "fn:aa0a01\nfn:aa0a01 <- calls fn:aa0a02\nfn:aa0a01 <- verifies test:tests/test_app.py\n".encode()
).hexdigest()[:12]
CONTRACT_DIGEST = hashlib.sha256(
    "contract:api\ncontract:api <- consumes_contract fn:aa0a02\n".encode()
).hexdigest()[:12]
NEW_FN = (
    "# [fn:aa0a09] sum.twice: doubles a sum\n"
    "#   type: domain · importance: low · effects: none · distinct_from: - · verification: tests/test_app.py"
    " · requirement: aa0001\ndef twice(a: int) -> int:\n    return a + a\n\n\n"
)


def versioned_files(version):
    """The valid fixture project declaring base `version`, plus a stored contract with a consumer."""
    files = support.valid_files("L2")
    spec = files[SPEC].replace("> **Version 1.1.0", f"> **Version {version}", 1)
    sha = hashlib.sha256(spec.encode("utf-8")).hexdigest()[:12]
    files[SPEC] = spec
    for doc in ("AGENTS.md", "BASE-CONFORMANCE.md"):
        files[doc] = files[doc].replace("v1.1.0 |", f"v{version} |", 1).replace(support.SPEC_SHA, sha, 1)
    stored = [
        {"k": "edge", "from": "fn:aa0a02", "rel": "consumes_contract", "to": "contract:api"},
        {"k": "node", "id": "contract:api", "type": "contract", "title": "Sample API", "ref": "docs/schema.md"},
    ]
    files["src/app.py"] = support._APP.replace(
        '    return f"{a} + {b} = {add(a, b)}"', '    total = add(a, b)\n    return f"{a} + {b} = {total}"')
    files["docs/project-graph.jsonl"] = "".join(
        json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in stored
    )
    files["docs/schema.md"] = "v1\n"
    return files


def with_rule(err, rule, text=""):
    """Failure lines of `rule` that contain text."""
    return [f for f in failures(err) if f.startswith(f"[FAIL] [rule {rule}] ") and text in f]


class Base(unittest.TestCase):
    version = "1.4.0"

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.repo = make_repo(Path(td.name), "L2", versioned_files(self.version))

    def edit(self, old, new, path="src/app.py"):
        text = (self.repo / path).read_text(encoding="utf-8")
        self.assertIn(old, text)
        write(self.repo, {path: text.replace(old, new, 1)})

    def impact(self, *args):
        return run(["graph", "impact", *args], self.repo, main=main)

    def branch_commit(self, files, message):
        write(self.repo, files)
        commit_all(self.repo, message)

    def edit_add_commit(self, message="edit add"):
        git(self.repo, "checkout", "-q", "-b", "work")
        self.edit("return a + b", "return b + a")
        commit_all(self.repo, message)

    def check(self):
        rc, out, err = run(["check"], self.repo, main=main)
        return rc, out, err


class ImpactTest(Base):
    def test_staged_body_change_prints_incoming_edges_and_digest(self):
        # req: 09c928
        self.edit("return a + b", "return b + a")
        git(self.repo, "add", "-A")
        rc, out, err = self.impact()
        self.assertEqual(rc, 0, msg=err)
        lines = out.splitlines()
        self.assertEqual(lines, [
            "fn:aa0a01 [capability] sum.compute",
            "  ← calls fn:aa0a02 [capability] sum.format",
            "  ← verifies test:tests/test_app.py [test] tests/test_app.py",
            f"Impact: {ADD_DIGEST}",
        ])

    def test_tag_lines_only_and_new_capability_change_nothing(self):
        # req: 09c928
        self.edit("importance: high", "importance: medium")
        self.edit('"""Sample application."""\n', '"""Sample application."""\n\n\n' + NEW_FN)
        git(self.repo, "add", "-A")
        rc, out, err = self.impact()
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out.strip(), NONE)
        self.assertNotIn("Impact:", out)

    def test_removed_capability_counts_as_changed(self):
        # req: 09c928
        text = (self.repo / "src/app.py").read_text(encoding="utf-8")
        start, end = text.index("# [fn:aa0a01]"), text.index("# [fn:aa0a02]")
        write(self.repo, {"src/app.py": text[:start] + text[end:]})
        rc, out, err = self.impact()
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("fn:aa0a01 [capability] sum.compute", out)
        self.assertIn(f"Impact: {ADD_DIGEST}", out)

    def test_commit_changing_contract_ref_lists_contract_and_consumer(self):
        # req: 09c928
        self.branch_commit({"docs/schema.md": "v2\n"}, "change schema")
        rc, out, err = self.impact("--commit", "HEAD")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out.splitlines(), [
            "contract:api [contract] Sample API",
            "  ← consumes_contract fn:aa0a02 [capability] sum.format",
            f"Impact: {CONTRACT_DIGEST}",
        ])

    def test_unknown_revision_is_a_usage_error(self):
        # req: 09c928
        rc, out, err = self.impact("--commit", "no-such-rev")
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("instrumentum: "), msg=err)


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

    def test_trailer_from_graph_impact_passes(self):
        # req: 1c6b0d
        self.edit_add_commit()
        _, out, _ = self.impact("--commit", "HEAD")
        digest = re.search(r"^Impact: ([0-9a-f]{12})$", out, re.M).group(1)
        self.assertEqual(digest, ADD_DIGEST)
        git(self.repo, "commit", "--amend", "-q", "-m", f"edit add\n\nImpact: {digest}")
        _, _, err = self.check()
        self.assertEqual(with_rule(err, "27"), [], msg=err)

    def test_wrong_trailer_is_shown_as_observed(self):
        # req: 1c6b0d
        self.edit_add_commit("edit add\n\nImpact: 000000000000")
        _, _, err = self.check()
        found = with_rule(err, "27", "commit ")
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("000000000000", found[0])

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
