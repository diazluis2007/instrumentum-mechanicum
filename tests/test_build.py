"""Tests for the reproducible artifact (req a4ca75)."""
import ast
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from instrumentum.cli import main  # noqa: F401  (names the unit under test)
from support import ROOT

BUILD = ROOT / "scripts" / "build"


def build(out: Path) -> subprocess.CompletedProcess:
    """Run scripts/build --out out."""
    return subprocess.run([sys.executable, str(BUILD), "--out", str(out)],
                          cwd=ROOT, capture_output=True, text=True, check=False)


def python_sources(path: Path) -> list[tuple[str, str]]:
    """(name, text) of every .py entry of the archive."""
    with zipfile.ZipFile(path) as zf:
        return [(n, zf.read(n).decode("utf-8")) for n in zf.namelist() if n.endswith(".py")]


def imported_roots(text: str) -> set[str]:
    """Top-level names imported by the module text (absolute imports only)."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def dates(infos: list) -> set:
    """Distinct timestamps of the entries."""
    return {i.date_time for i in infos}


def modes(infos: list) -> set:
    """Distinct permission attributes of the file entries."""
    return {i.external_attr for i in infos if not i.is_dir()}


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls._tmp.name)
        cls.first = cls.dir / "a.pyz"
        cls.second = cls.dir / "b.pyz"
        cls.proc = build(cls.first)
        build(cls.second)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_two_builds_give_identical_bytes(self):
        # req: a4ca75
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr)
        self.assertTrue(self.first.is_file())
        self.assertTrue(self.second.is_file())
        self.assertEqual(self.first.read_bytes(), self.second.read_bytes())

    def test_version_command_prints_the_package_version(self):
        # req: a4ca75
        text = (ROOT / "instrumentum" / "__init__.py").read_text(encoding="utf-8")
        version = re.search(r'^VERSION\s*=\s*"([^"]+)"', text, re.M).group(1)
        proc = subprocess.run([sys.executable, str(self.first), "version"],
                              capture_output=True, text=True, check=False, cwd=self.dir)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), f"instrumentum {version}")

    def test_archive_is_sorted_with_fixed_metadata_and_interpreter_line(self):
        # req: a4ca75
        self.assertTrue(self.first.read_bytes().startswith(b"#!/usr/bin/env python3\n"))
        with zipfile.ZipFile(self.first) as zf:
            infos = zf.infolist()
        names = [i.filename for i in infos]
        self.assertEqual(names, sorted(names))
        self.assertIn("__main__.py", names)
        self.assertEqual(dates(infos), {(1980, 1, 1, 0, 0, 0)})
        self.assertEqual(len(modes(infos)), 1)

    def test_archive_imports_only_the_standard_library(self):
        # req: a4ca75
        allowed = set(sys.stdlib_module_names) | {"instrumentum"}
        found: set[str] = set()
        for _, text in python_sources(self.first):
            found |= imported_roots(text)
        self.assertEqual(found - allowed, set())
        self.assertIn("instrumentum", found)
