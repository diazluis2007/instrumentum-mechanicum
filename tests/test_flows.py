"""Tests for the L2 `flows` gate of `check` (flows, callers, citations, externals)."""
import json
import tempfile
import unittest
from pathlib import Path

import support
from support import make_repo, run, failures, summaries
from instrumentum.cli import main

BASE_CFG = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"]}
INSERT_AT = "\n\nif __name__"
SPANS = "spans: aa0a02 -> aa0a01"


def cfg(**extra) -> str:
    return json.dumps({**BASE_CFG, **extra})


def app_with(helper: str) -> str:
    """The fixture module with extra top-level code before the __main__ block."""
    return support._APP.replace(INSERT_AT, "\n\n" + helper + INSERT_AT)


def arch_with(old: str, new: str) -> str:
    return support.valid_files()["docs/ARCHITECTURE.md"].replace(old, new)


def requirements_with(extra: str) -> str:
    return support.valid_files()["docs/REQUIREMENTS.md"] + "\n" + extra + "\n"


def has(fails: list[str], *parts: str) -> bool:
    """True when one failure line starts with parts[0] and contains every other part."""
    return any(f.startswith(parts[0]) and all(p in f for p in parts[1:]) for f in fails)


class FlowCase(unittest.TestCase):
    def scan(self, files=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = make_repo(Path(tmp.name), files=files)
        rc, out, err = run(["check"], repo, main=main)
        return rc, summaries(out), failures(err)


class FlowCatalogTest(FlowCase):
    def test_span_to_unknown_capability_fails_rule_12(self):
        # req: 740ad9
        _, ok, _ = self.scan()
        _, summ, fails = self.scan({"docs/ARCHITECTURE.md": arch_with(SPANS, "spans: aa0a02 -> bbbbbb")})
        self.assertEqual(ok["flows"][1], 0)
        self.assertTrue(has(fails, "[FAIL] [rule 12] ", "bbbbbb"))
        self.assertGreaterEqual(summ["flows"][1], 1)

    def test_flow_citing_retired_requirement_fails_rule_12(self):
        # req: 740ad9
        retired = "[req:aa0004] Old need · criterion: none · method: T · priority: low · status: retired"
        files = {"docs/REQUIREMENTS.md": requirements_with(retired),
                 "docs/ARCHITECTURE.md": arch_with("requirement: aa0001,aa0002", "requirement: aa0001,aa0004")}
        _, _, fails = self.scan(files)
        self.assertTrue(has(fails, "[FAIL] [rule 12] ", "aa0004"))

    def test_capability_outside_every_flow_fails_rule_13(self):
        # req: 740ad9
        app = support._APP.replace("type: public_surface", "type: domain", 1)
        files = {"src/app.py": app, "docs/ARCHITECTURE.md": arch_with(SPANS, "spans: aa0a01")}
        _, _, fails = self.scan(files)
        self.assertTrue(has(fails, "[FAIL] [rule 13] ", "aa0a02"))

    def test_flow_citation_is_checked_when_configured(self):
        # req: 740ad9
        conf = cfg(grammar={"flow_citation": "fl"})
        cited = support.valid_files()["tests/test_app.py"] + "\n# fl: aa0f01\n"
        _, _, without = self.scan({"instrumentum.json": conf})
        _, _, with_it = self.scan({"instrumentum.json": conf, "tests/test_app.py": cited})
        self.assertTrue(has(without, "[FAIL] [rule 14] "))
        self.assertFalse(has(with_it, "[FAIL] [rule 14] "))

    def test_externals_table_without_graph_node_fails_rule_s4(self):
        # req: 740ad9
        ext = "## External dependencies\n\n| ID | Name |\n|---|---|\n| `postgres` | PostgreSQL |\n"
        files = {"instrumentum.json": cfg(rules={"externals": {"section": "## External dependencies"}}),
                 "docs/REQUIREMENTS.md": requirements_with(ext),
                 "docs/project-graph.jsonl": ""}
        _, _, fails = self.scan(files)
        self.assertTrue(has(fails, "[FAIL] [rule S4] ", "postgres"))


class CallersTest(FlowCase):
    def test_unreferenced_private_helper_fails_rule_13(self):
        # req: 755ab7
        _, summ, fails = self.scan({"src/app.py": app_with("def _unused():\n    return 1")})
        self.assertTrue(has(fails, "[FAIL] [rule 13] src/app.py _unused"))
        self.assertGreaterEqual(summ["flows"][1], 1)

    def test_self_reference_only_fails_rule_13(self):
        # req: 755ab7
        app = app_with("def _walk(n):\n    return _walk(n - 1) if n else 0")
        _, _, fails = self.scan({"src/app.py": app})
        self.assertTrue(has(fails, "[FAIL] [rule 13] src/app.py _walk"))

    def test_reference_in_a_comment_does_not_count(self):
        # req: 755ab7
        app = app_with("def _unused():\n    return 1\n\n\n# _unused is only mentioned here")
        _, _, fails = self.scan({"src/app.py": app})
        self.assertTrue(has(fails, "[FAIL] [rule 13] src/app.py _unused"))

    def test_reference_from_code_passes(self):
        # req: 755ab7
        app = app_with("def _unused():\n    return 1")
        app = app.replace("    return a + b", "    _unused()\n    return a + b", 1)
        _, _, fails = self.scan({"src/app.py": app})
        self.assertFalse(has(fails, "[FAIL] [rule 13] "))

    def test_hook_names_are_exempt(self):
        # req: 755ab7
        files = {"src/app.py": app_with("def _unused():\n    return 1"),
                 "instrumentum.json": cfg(hooks=["_unused"])}
        _, _, fails = self.scan(files)
        self.assertFalse(has(fails, "[FAIL] [rule 13] "))


if __name__ == "__main__":
    unittest.main()
