"""Tests for the configuration aspects of the graph order (req 001843)."""
import json
import tempfile
import unittest
from pathlib import Path

import test_grammar
from instrumentum.cli import main
from support import make_repo, run

NODE = {"k": "node", "id": "fn:aa0a01", "type": "capability"}
EDGE = {"k": "edge", "from": "fn:aa0a01", "rel": "implements", "to": "req:aa0001"}


def canonical(rec: dict) -> str:
    """Canonical JSONL form: sorted keys, no spaces."""
    return json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def parse_lines(out: str) -> list[dict]:
    """Parse JSONL output, asserting that each line is canonical."""
    records = []
    for line in out.splitlines():
        rec = json.loads(line)
        assert line == canonical(rec), line
        records.append(rec)
    return records


def has_subset(records: list[dict], wanted: dict) -> bool:
    """True when some record contains every key/value of wanted."""
    return any(all(rec.get(k) == v for k, v in wanted.items()) for rec in records)


class GraphConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_derive_uses_the_grammar_of_instrumentum_json(self):
        # req: 001843
        repo = make_repo(self.tmp, files=test_grammar.spanish_files())
        rc, out, err = run(["graph", "derive"], repo, main=main)
        records = parse_lines(out)
        self.assertEqual(rc, 0, err)
        self.assertTrue(has_subset(records, NODE), out)
        self.assertTrue(has_subset(records, EDGE), out)

    def test_graph_check_prints_the_summary_line_with_configuration(self):
        # req: 001843
        repo = make_repo(self.tmp, files=test_grammar.spanish_files())
        rc, out, err = run(["graph", "check"], repo, main=main)
        self.assertRegex(out, r"(?m)^graph: \d+ nodes?, \d+ edges?; \d+ failures?$")
        self.assertNotIn("instrumentum: config:", err)

    def test_add_node_writes_the_canonical_stored_layer(self):
        # req: 001843
        repo = make_repo(self.tmp)
        rc, _, err = run(["graph", "add-node", "--id", "module:api", "--type", "module", "--title", "API", "--ref", "src/"], repo, main=main)
        stored = parse_lines((repo / "docs/project-graph.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(rc, 0, err)
        self.assertTrue(has_subset(stored, {"k": "node", "id": "module:api", "type": "module"}))

    def test_neighbors_reports_who_depends_on_a_node(self):
        # req: 001843
        stored = [{"k": "edge", "from": "module:api", "rel": "depends_on", "to": "ext:pg"},
                  {"k": "node", "id": "ext:pg", "type": "external", "title": "PostgreSQL"},
                  {"k": "node", "id": "module:api", "type": "module", "title": "API", "ref": "src/"}]
        repo = make_repo(self.tmp, files={"docs/project-graph.jsonl": "".join(canonical(r) + "\n" for r in stored)})
        rc, out, err = run(["graph", "neighbors", "--id", "ext:pg", "--dir", "in"], repo, main=main)
        self.assertEqual(rc, 0, err)
        self.assertIn("module:api", out)

    def test_graph_usage_error_uses_the_instrumentum_prefix(self):
        # req: 001843
        repo = make_repo(self.tmp, files={"instrumentum.json": '{"sourcs": []}'})
        rc, _, err = run(["graph", "check"], repo, main=main)
        self.assertEqual(rc, 2)
        self.assertIn("instrumentum: config:", err)
