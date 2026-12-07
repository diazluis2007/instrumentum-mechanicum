"""Requirement 90c0e5: shell suites report each case as JUnit XML via templates/test/junit.sh."""
from __future__ import annotations

import os
import shlex
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from support import make_repo, run, summaries, ROOT

from instrumentum.cli import main


def _write_suite(tmp: Path) -> Path:
    """Write and run a bash suite that uses templates/test/junit.sh; return the XML path."""
    junit_sh = ROOT / "templates" / "test" / "junit.sh"
    xml = tmp / "j.xml"
    script = tmp / "suite.sh"
    script.write_text(
        "set -u\n"
        f"source {shlex.quote(str(junit_sh))}\n"
        "junit_case 'passes' 5\n"
        "junit_case 'breaks <here>' 7 fail 'expected \"a\" & b'\n"
        "junit_case 'later' 1 skip 'not yet'\n"
        'junit_write "$OUT" suite-one\n',
        encoding="utf-8",
    )
    subprocess.run(
        ["bash", str(script)],
        env={**os.environ, "OUT": str(xml)},
        timeout=10,
        check=False,
        capture_output=True,
        text=True,
    )
    return xml


def _failing_case(xml: Path) -> tuple[str, str]:
    """Return (name, failure message) of the first testcase carrying a failure, after XML parsing."""
    root = ET.parse(xml).getroot()
    for case in root.iter("testcase"):
        failure = case.find("failure")
        if failure is not None:
            return case.get("name", ""), failure.get("message", "")
    return "", ""


class JunitSuiteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_run_tests_judges_junit_suite(self):
        # req: 90c0e5
        xml = _write_suite(self.tmp)
        repo = make_repo(self.tmp)
        rc, out, err = run(["run-tests", "--junit", str(xml)], repo, main=main)
        self.assertEqual(rc, 1)
        self.assertEqual(summaries(out)["tests"], (1, 1, 1))
        self.assertIn("breaks <here>", err)

    def test_junit_xml_escapes_names_and_messages(self):
        # req: 90c0e5
        xml = _write_suite(self.tmp)
        name, message = _failing_case(xml)
        self.assertEqual(name, "breaks <here>")
        self.assertEqual(message, 'expected "a" & b')
        suite = ET.parse(xml).getroot()
        self.assertEqual((suite.get("tests"), suite.get("failures"), suite.get("skipped")), ("3", "1", "1"))


if __name__ == "__main__":
    unittest.main()
