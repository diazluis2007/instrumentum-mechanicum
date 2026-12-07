"""Tests for a project grammar described in configuration (req 050c63)."""
import json
import tempfile
import unittest
from pathlib import Path

from instrumentum.cli import main
from support import failures, make_repo, run, summaries, valid_files

SPANISH_CONFIG = {
    "sources": ["src/*.py"],
    "docs": ["docs/*.md"],
    "tests": ["tests/test_*.py"],
    "grammar": {
        "fields": {"type": "tipo", "importance": "importancia", "effects": "efectos",
                   "distinct_from": "distinto de", "verification": "verificación",
                   "requirement": "requisito"},
        "importance": {"high": "alta", "medium": "media", "low": "baja"},
        "effects": {"none": "ninguno", "read": "lee", "write": "escribe",
                    "external": "externo", "irreversible": "irreversible"},
        "public_surface": ["entrada"],
        "requirements": {"format": "table", "section": "## Requisitos vigentes",
                         "columns": {"count": 5, "id": 0, "title": 1, "method": 3, "status": None}},
        "flows": {"fields": {"trigger": "disparador", "spans": "pasos", "output": "salida",
                             "verification": "verificación", "requirement": "requisito"}},
    },
}

TAG_WORDS = [
    ("type: public_surface", "tipo: entrada"), ("type: domain", "tipo: domain"),
    ("importance: high", "importancia: alta"), ("importance: medium", "importancia: media"),
    ("effects: none", "efectos: ninguno"), ("distinct_from:", "distinto de:"),
    ("verification:", "verificación:"), ("requirement:", "requisito:"),
]
FLOW_WORDS = [
    ("trigger:", "disparador:"), ("spans:", "pasos:"), (" -> ", " → "), ("output:", "salida:"),
    ("verification:", "verificación:"), ("requirement:", "requisito:"),
]
TRANSLATION = {"alta": "high", "media": "medium", "baja": "low", "ninguno": "none",
               "lee": "read", "escribe": "write", "externo": "external", "entrada": "public_surface"}


def replace_all(text: str, pairs: list[tuple[str, str]]) -> str:
    """Apply each (old, new) replacement in order."""
    for old, new in pairs:
        text = text.replace(old, new)
    return text


def spanish_files() -> dict[str, str]:
    """Overrides that rewrite the valid fixture in the Spanish grammar."""
    base = valid_files()
    table = (
        "# Requisitos\n\n## Requisitos vigentes\n\n| ID | Titulo | Criterio | Metodo | Prioridad |\n|---|---|---|---|---|\n"
        "| `aa0001` | The system must add numbers | criterio | T | alta |\n"
        "| `aa0002` | The system must format sums | criterio | T | media |\n"
    )
    return {
        "instrumentum.json": json.dumps(SPANISH_CONFIG),
        "src/app.py": replace_all(base["src/app.py"], TAG_WORDS),
        "docs/ARCHITECTURE.md": replace_all(base["docs/ARCHITECTURE.md"], FLOW_WORDS),
        "docs/REQUIREMENTS.md": table,
    }


def capability_rows(out: str) -> list[str]:
    """Normalized cells of the catalog lines of the two capabilities, vocabulary translated."""
    rows = []
    for line in out.splitlines():
        if "sum.compute" in line or "sum.format" in line:
            cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
            rows.append("|".join(TRANSLATION.get(c, c) for c in cells))
    return rows


def has_prefix(lines: list[str], prefix: str) -> bool:
    """True when some line starts with prefix."""
    return any(line.startswith(prefix) for line in lines)


class GrammarTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.standard = make_repo(self.tmp / "std")
        self.spanish = make_repo(self.tmp / "es", files=spanish_files())

    def test_catalog_equals_after_translating_vocabulary(self):
        # req: 050c63
        rc_a, out_a, _ = run(["catalog"], self.standard, main=main)
        rc_b, out_b, _ = run(["catalog"], self.spanish, main=main)
        self.assertEqual((rc_a, rc_b), (0, 0))
        rows = capability_rows(out_a)
        self.assertEqual(len(rows), 2)
        self.assertEqual(capability_rows(out_b), rows)

    def test_spanish_project_passes_trace_and_flows(self):
        # req: 050c63
        rc, out, err = run(["check"], self.spanish, main=main)
        found = summaries(out)
        self.assertEqual(found["trace"][1], 0, err)
        self.assertEqual(found["flows"][1], 0, err)
        self.assertEqual(found["trace"], summaries(run(["check"], self.standard, main=main)[1])["trace"])

    def test_standard_vocabulary_is_rejected_in_spanish_project(self):
        # req: 050c63
        src = (self.spanish / "src/app.py").read_text(encoding="utf-8")
        (self.spanish / "src/app.py").write_text(src.replace("efectos: ninguno", "efectos: none", 1), encoding="utf-8")
        rc, out, err = run(["check"], self.spanish, main=main)
        self.assertEqual(rc, 1)
        self.assertTrue(has_prefix(failures(err), "[FAIL] [rule 1] "), err)
        self.assertGreaterEqual(summaries(out)["trace"][1], 1)
