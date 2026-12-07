"""Tests for the configuration file (req 03438d)."""
import tempfile
import unittest
from pathlib import Path

from instrumentum.cli import main
from support import make_repo, run, summaries


def run_with_config(tmp: str, text: str | None) -> tuple[int, str, str]:
    """Run `check` on the valid fixture whose instrumentum.json is `text` (deleted when None)."""
    repo = make_repo(Path(tmp), files={"instrumentum.json": text})
    return run(["check"], repo, main=main)


class ConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def test_unknown_keys_are_rejected(self):
        # req: 03438d
        rc, _, err = run_with_config(self.tmp, '{"sourcs": []}')
        self.assertEqual(rc, 2)
        self.assertIn("instrumentum: config:", err)
        self.assertIn("sourcs", err)

    def test_unknown_nested_key_names_its_path(self):
        # req: 03438d
        rc, out, err = run_with_config(str(Path(self.tmp) / "g"), '{"grammar": {"feilds": {}}}')
        self.assertEqual(rc, 2)
        self.assertIn("instrumentum: config:", err)
        self.assertIn("grammar.feilds", err)
        self.assertEqual(summaries(out), {})
        # Sub-keys of nullable object keys are checked too.
        first = run_with_config(str(Path(self.tmp) / "a"), '{"releases": {"manifst": "x"}}')
        second = run_with_config(str(Path(self.tmp) / "b"), '{"tool": {"pth": "x"}}')
        self.assertEqual((first[0], second[0]), (2, 2))
        self.assertIn("releases.manifst", first[2])
        self.assertIn("tool.pth", second[2])

    def test_wrong_type_names_its_path(self):
        # req: 03438d
        rc, _, err = run_with_config(self.tmp, '{"testing": {"max_cases": "five"}}')
        self.assertEqual(rc, 2)
        self.assertIn("instrumentum: config:", err)
        self.assertIn("testing.max_cases", err)

    def test_invalid_json_is_a_usage_error(self):
        # req: 03438d
        rc, out, err = run_with_config(self.tmp, '{"sources": [')
        self.assertEqual(rc, 2)
        self.assertIn("instrumentum: config:", err)
        self.assertEqual(out, "")

    def test_defaults_apply_without_configuration_file(self):
        # req: 03438d
        rc, out, err = run_with_config(self.tmp, None)
        self.assertNotIn("instrumentum: config:", err)
        self.assertEqual(summaries(out)["spec"], (1, 0, 0))
        self.assertIn(rc, (0, 1))
