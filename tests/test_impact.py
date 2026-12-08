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
EXT_DIGEST = hashlib.sha256(
    "fn:bb0b01\nfn:bb0b01 <- verifies test:tests/ext_test.go\n".encode()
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


DERIVE = (
    "import json\n"
    "for r in (\n"
    "    {'k': 'node', 'id': 'fn:bb0b01', 'type': 'capability', 'title': 'ext.run', 'ref': 'lib/ext.go:Run'},\n"
    "    {'k': 'node', 'id': 'test:tests/ext_test.go', 'type': 'test', 'title': 'tests/ext_test.go'},\n"
    "    {'k': 'edge', 'from': 'test:tests/ext_test.go', 'rel': 'verifies', 'to': 'fn:bb0b01'},\n"
    "):\n"
    "    print(json.dumps(r))\n"
)
EXT_FILES = {
    "derive.py": DERIVE,
    "docs/project-graph.jsonl": json.dumps(
        {"k": "node", "id": "contract:api", "type": "contract", "title": "Sample API", "ref": "docs/schema.md"},
        sort_keys=True, separators=(",", ":")) + "\n",
    "lib/ext.go": "package ext\n",
    "lib/other.go": "package ext\n",
    "instrumentum.json": json.dumps({
        "sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"],
        "graph": {"derive_command": ["python3", "derive.py"]}}),
}


def with_rule(err, rule, text=""):
    """Failure lines of `rule` that contain text."""
    return [f for f in failures(err) if f.startswith(f"[FAIL] [rule {rule}] ") and text in f]


def _fn(num, name, test, req, body):
    return (
        f"# [fn:aa0a0{num}] sum.{name}: function {name}\n"
        f"#   type: domain · importance: low · effects: none · distinct_from: - · verification: {test}"
        f" · requirement: {req}\ndef {name}(a: int) -> int:\n{body}\n\n\n"
    )


def _test_file(req=None):
    mark = f"        # req: {req}\n" if req else ""
    return f"import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n{mark}        self.assertTrue(True)\n"


def chain_files():
    """Fixture: fn:aa0a03 calls fn:aa0a02 calls fn:aa0a01; fn:aa0a04 stands alone."""
    files = versioned_files("1.4.0")
    files["src/app.py"] = (
        '"""Sample application."""\n\n\n'
        + _fn(1, "alpha", "tests/test_a.py", "aa0001", "    return a")
        + _fn(2, "beta", "tests/test_b.py", "aa0002", "    return alpha(a)")
        + _fn(3, "gamma", "tests/test_c.py", "aa0003", "    return beta(a)")
        + _fn(4, "delta", "tests/test_other.py", "aa0004", "    return a + 1").rstrip("\n") + "\n"
    )
    files["tests/test_app.py"] = None
    for name, req in (("a", "aa0001"), ("b", "aa0002"), ("c", None), ("r", "aa0003"), ("other", "aa0004")):
        files[f"tests/test_{name}.py"] = _test_file(req)
    files["docs/REQUIREMENTS.md"] += "".join(
        f"\n[req:aa000{n}] The system must do {n} · criterion: works · method: T · priority: low · status: active\n"
        for n in (3, 4))
    files["docs/ARCHITECTURE.md"] = files["docs/ARCHITECTURE.md"].replace("tests/test_app.py", "tests/test_a.py")
    files["CHANGELOG.md"] = files["CHANGELOG.md"].replace(
        "`aa0a02` (`aa0001`, `aa0002`)", "`aa0a02`, `aa0a03`, `aa0a04` (`aa0001`, `aa0002`, `aa0003`, `aa0004`)")
    return files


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
        git(self.repo, "reset", "-q")
        self.branch_commit(EXT_FILES, "derived layer")
        rc, out, err = run(["graph", "check"], self.repo, main=main)
        self.assertEqual((rc, out.strip()), (0, "graph: 3 nodes, 1 edge; 0 failures"), msg=err)
        write(self.repo, {"lib/other.go": "package other\n"})
        self.assertEqual(self.impact()[1].strip(), NONE)
        write(self.repo, {"lib/ext.go": "package ext // v2\n"})
        self.assertEqual(self.impact()[1].splitlines(), [
            "fn:bb0b01 [capability] ext.run",
            "  ← verifies test:tests/ext_test.go [test] tests/ext_test.go",
            f"Impact: {EXT_DIGEST}",
        ])

    def test_removed_capability_counts_as_changed(self):
        # req: 09c928
        text = (self.repo / "src/app.py").read_text(encoding="utf-8")
        start, end = text.index("# [fn:aa0a01]"), text.index("# [fn:aa0a02]")
        write(self.repo, {"src/app.py": text[:start] + text[end:]})
        rc, out, err = self.impact()
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("fn:aa0a01 [capability] sum.compute", out)
        self.assertIn(f"Impact: {ADD_DIGEST}", out)

    def test_contract_commit_lists_consumer_and_unknown_revision_fails(self):
        # req: 09c928
        self.branch_commit({"docs/schema.md": "v2\n"}, "change schema")
        rc, out, err = self.impact("--commit", "HEAD")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out.splitlines(), [
            "contract:api [contract] Sample API",
            "  ← consumes_contract fn:aa0a02 [capability] sum.format",
            f"Impact: {CONTRACT_DIGEST}",
        ])
        rc, out, err = self.impact("--commit", "no-such-rev")
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("instrumentum: "), msg=err)

    def test_untagged_helper_change_counts_for_the_capability_that_names_it(self):
        # req: 09c928
        self.edit("# [fn:aa0a01]", "def _plus(a: int, b: int) -> int:\n    return a + b\n\n\n"
                  "def _lonely() -> int:\n    return 1\n\n\n# [fn:aa0a01]")
        self.edit("    return a + b\n\n\n# [fn:aa0a02]", "    return _plus(a, b)\n\n\n# [fn:aa0a02]")
        commit_all(self.repo, "add helpers")
        self.edit("return 1", "return 2")
        git(self.repo, "add", "-A")
        rc, out, err = self.impact()
        self.assertEqual((rc, out.strip()), (0, NONE), msg=err)
        self.edit("def _plus(a: int, b: int) -> int:\n    return a + b", "def _plus(a: int, b: int) -> int:\n    return b + a")
        git(self.repo, "add", "-A")
        rc, out, err = self.impact()
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out.splitlines()[0], "fn:aa0a01 [capability] sum.compute")
        self.assertRegex(out, r"(?m)^Impact: [0-9a-f]{12}$")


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


class TestSelectionTest(Base):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.repo = make_repo(Path(td.name), "L2", chain_files())

    def test_changed_capability_selects_callers_and_requirement_tests(self):
        # req: f0eb04
        self.edit("    return a\n", "    return a + 0\n")
        git(self.repo, "add", "-A")
        rc, out, err = self.impact("--tests")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out, "tests/test_a.py\ntests/test_b.py\ntests/test_c.py\ntests/test_r.py\n")
        self.assertNotIn("Impact:", out)

    def test_contract_change_selects_every_test_file(self):
        # req: f0eb04
        self.branch_commit({"docs/schema.md": "v2\n"}, "change schema")
        rc, out, err = self.impact("--tests", "--commit", "HEAD")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out, "".join(f"tests/test_{n}.py\n" for n in ("a", "b", "c", "other", "r")))

    def test_no_changed_id_prints_nothing_and_unknown_revision_fails(self):
        # req: f0eb04
        rc, out, err = self.impact("--tests")
        self.assertEqual((rc, out), (0, ""), msg=err)
        rc, out, err = self.impact("--tests", "--commit", "no-such-rev")
        self.assertEqual(rc, 2)
        self.assertTrue(err.startswith("instrumentum: "), msg=err)


class EarlierBaseTest(Base):
    version = "1.3.0"

    def test_earlier_base_runs_no_rule_27(self):
        # req: 1c6b0d
        self.edit_add_commit()
        _, _, err = self.check()
        self.assertEqual(with_rule(err, "27"), [], msg=err)


if __name__ == "__main__":
    unittest.main()
