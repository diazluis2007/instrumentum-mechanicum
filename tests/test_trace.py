"""Tests for the L2 `trace` gate of `check` (tags, effects, granularity, bindings, debt)."""
import json
import tempfile
import unittest
from pathlib import Path

import support
from support import make_repo, run, failures, summaries
from instrumentum.cli import main

BASE_CFG = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"]}
FIELDS_V = " · verification: tests/test_app.py"
INSERT_AT = "\n\nif __name__"
DEBT_NONE = "## Shrinking debt (rule 11)\n\nNone.\n"


def cfg(**extra) -> str:
    return json.dumps({**BASE_CFG, **extra})


def app_with(helper: str) -> str:
    """The fixture module with extra top-level code before the __main__ block."""
    return support._APP.replace(INSERT_AT, "\n\n" + helper + INSERT_AT)


def conformance_with(entry: str) -> str:
    base = support.valid_files()["BASE-CONFORMANCE.md"]
    return base.replace(DEBT_NONE, "## Shrinking debt (rule 11)\n\n" + entry + "\n")


def has(fails: list[str], *parts: str) -> bool:
    """True when one failure line starts with parts[0] and contains every other part."""
    return any(f.startswith(parts[0]) and all(p in f for p in parts[1:]) for f in fails)


def requirements_with(extra: str) -> str:
    return support.valid_files()["docs/REQUIREMENTS.md"] + "\n" + extra + "\n"


OTHER_TEST = (
    "import unittest\n\n\nclass OtherTest(unittest.TestCase):\n"
    "    def test_other(self):\n"
    "        " + "#" + " req: aa0001\n"
    "        self.assertEqual(1, 1)\n"
)

SHELL_TAG = (
    "#!/bin/bash\n"
    "# [fn:aa0b01] disk.delete: removes a directory\n"
    "#   type: public_surface · importance: low · effects: {eff} · distinct_from: - · verification: - · requirement: aa0001\n"
    "clean() {{\n{body}\n}}\n"
)
SHELL_CFG = cfg(sources=["src/*.py", "src/*.sh"], rules={"effects": {"python": True, "shell": True}})
# Parameter expansions with '>' inside ${...} are not redirections: this function must stay effects: none.
NORM_FN = (
    "\n# [fn:aa0b02] text.normalize: replaces the greater-than sign in a string\n"
    "#   type: public_surface · importance: low · effects: none · distinct_from: - · verification: - · requirement: aa0001\n"
    "norm() {\n"
    "  local s=\"$1\" more='>'; s=${s//>/x}; s=${s//$more/y}; printf '%s' \"$s\"\n"
    "}\n"
)


class TraceCase(unittest.TestCase):
    def scan(self, files=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = make_repo(Path(tmp.name), files=files)
        rc, out, err = run(["check"], repo, main=main)
        return rc, summaries(out), failures(err), out

    def shell_scan(self, eff: str, body: str):
        files = {"instrumentum.json": SHELL_CFG, "src/tool.sh": SHELL_TAG.format(eff=eff, body=body)}
        return self.scan(files)


class TagGrammarTest(TraceCase):
    def test_missing_field_and_bad_verb_fail_rule_1(self):
        # req: 4138e4
        app = support._APP
        no_field = app.replace(FIELDS_V, "", 1)
        bad_verb = app.replace("sum.compute:", "sum.frobnicate:")
        _, _, f1, _ = self.scan({"src/app.py": no_field})
        _, s2, f2, _ = self.scan({"src/app.py": bad_verb})
        self.assertTrue(has(f1, "[FAIL] [rule 1] "))
        self.assertTrue(has(f2, "[FAIL] [rule 1] "))
        self.assertGreaterEqual(s2["trace"][1], 1)

    def test_repeated_pair_and_similar_summaries(self):
        # req: 4138e4
        dup = support._APP.replace("sum.format:", "sum.compute:")
        same = support._APP.replace("formats a sum as text", "adds two integers")
        _, _, f1, _ = self.scan({"src/app.py": dup})
        _, _, f2, _ = self.scan({"src/app.py": same, "instrumentum.json": cfg(rules={"intent_similarity": 0.6})})
        self.assertTrue(has(f1, "[FAIL] [rule 1/5a] "))
        self.assertTrue(has(f2, "[FAIL] [rule 5a] "))

    def test_overview_and_missing_requirement(self):
        # req: 4138e4
        missing = support._APP.replace("requirement: aa0001\ndef add", "requirement: aa0001,bb0000\ndef add")
        _, _, f1, _ = self.scan({"README.md": "# Sample\n"})
        _, _, f2, _ = self.scan({"src/app.py": missing})
        self.assertTrue(has(f1, "[FAIL] [rule 4] "))
        self.assertTrue(has(f2, "[FAIL] [rule 8] ", "bb0000"))

    def test_uncited_active_requirement_fails_planned_passes(self):
        # req: 4138e4
        line = "[req:aa0003] The system must do more · criterion: more · method: T · priority: low · status: {s}"
        _, ok, _, _ = self.scan()
        _, _, active, _ = self.scan({"docs/REQUIREMENTS.md": requirements_with(line.format(s="active"))})
        _, _, planned, _ = self.scan({"docs/REQUIREMENTS.md": requirements_with(line.format(s="planned"))})
        self.assertEqual(ok["trace"][1], 0)
        self.assertTrue(has(active, "[FAIL] [rule 9] ", "aa0003"))
        self.assertFalse(has(planned, "[FAIL] [rule 9] "))


class HonestEffectsTest(TraceCase):
    def test_direct_write_with_effects_none(self):
        # req: 5e12bf
        app = support._APP.replace('"""Sample application."""\n', '"""Sample application."""\nfrom pathlib import Path\n', 1)
        app = app.replace("    return a + b", '    Path("p").write_text("x")\n    return a + b', 1)
        _, _, fails, _ = self.scan({"src/app.py": app})
        self.assertTrue(has(fails, "[FAIL] [rule 1] [fn:aa0a01]", "expected effects ≥ write"))

    def test_write_through_private_helper(self):
        # req: 5e12bf
        helper = "def _save():\n    open('f', 'w').write('x')"
        app = app_with(helper).replace("    return a + b", "    _save()\n    return a + b", 1)
        _, _, fails, _ = self.scan({"src/app.py": app})
        self.assertTrue(has(fails, "[FAIL] [rule 1] [fn:aa0a01]", "expected effects ≥ write"))

    def test_declared_write_passes(self):
        # req: 5e12bf
        app = app_with("").replace("    return a + b", '    open("f", "w").write("x")\n    return a + b', 1)
        app = app.replace("importance: high · effects: none", "importance: high · effects: write", 1)
        _, _, fails, _ = self.scan({"src/app.py": app})
        self.assertFalse(has(fails, "[FAIL] [rule 1] [fn:aa0a01]"))

    def test_shell_rm_is_irreversible(self):
        # req: 5e12bf
        _, _, fails, _ = self.shell_scan("write", '  rm -rf "$d"')
        self.assertTrue(has(fails, "[FAIL] [rule 1] [fn:aa0b01]", "expected effects ≥ irreversible"))

    def test_shell_rm_in_string_or_comment_is_ignored(self):
        # req: 5e12bf
        body = '  echo "rm -rf here"\n  # rm -rf there'
        files = {"instrumentum.json": SHELL_CFG, "src/tool.sh": SHELL_TAG.format(eff="none", body=body) + NORM_FN}
        _, _, fails, _ = self.scan(files)
        self.assertFalse(has(fails, "[FAIL] [rule 1] [fn:aa0b01]"))
        self.assertFalse(has(fails, "[FAIL] [rule 1] [fn:aa0b02]"))


def public_app(name: str) -> str:
    app = app_with(f"def {name}():\n    return ''")
    return app.replace('= {add(a, b)}"', '= {add(a, b)}" + ' + name + "()", 1)


class GranularityTest(TraceCase):
    def test_untagged_public_function_fails_rule_2(self):
        # req: 67771c
        _, ok, _, _ = self.scan()
        _, summ, fails, _ = self.scan({"src/app.py": public_app("extra")})
        self.assertEqual(ok["trace"][1], 0)
        self.assertTrue(has(fails, "[FAIL] [rule 2] src/app.py extra"))
        self.assertGreaterEqual(summ["trace"][1], 1)

    def test_untagged_public_shell_function_fails_rule_2(self):
        # req: 67771c
        files = {"instrumentum.json": SHELL_CFG, "src/tool.sh": "#!/bin/bash\nhelper() {\n  echo hi\n}\n"}
        _, _, fails, _ = self.scan(files)
        self.assertTrue(has(fails, "[FAIL] [rule 2] src/tool.sh helper"))

    def test_private_function_is_not_reported_by_rule_2(self):
        # req: 67771c
        _, _, fails, _ = self.scan({"src/app.py": public_app("_extra")})
        self.assertFalse(has(fails, "[FAIL] [rule 2] "))

    def test_unit_debt_entry_hides_rule_2(self):
        # req: 67771c
        files = {"src/app.py": public_app("extra"),
                 "BASE-CONFORMANCE.md": conformance_with("- `unit src/app.py:extra`: legacy")}
        _, _, fails, _ = self.scan(files)
        self.assertFalse(has(fails, "[FAIL] [rule 2] "))
        self.assertFalse(has(fails, "[FAIL] [rule 11] "))


PRIVATE_HELPERS = (
    "def _save(text):\n    with open('out.txt', 'w') as f:\n        f.write(text)\n\n\n"
    "def _fmt(text):\n    return text.strip()"
)


class BaseGranularityTest(TraceCase):
    def test_base_granularity_tags_impure_private_units(self):
        # req: 1673f5
        files = {"src/app.py": app_with(PRIVATE_HELPERS), "instrumentum.json": cfg(rules={"granularity": "base"})}
        _, _, fails, _ = self.scan(files)
        self.assertTrue(has(fails, "[FAIL] [rule 2] src/app.py _save"), msg=fails)
        self.assertFalse(has(fails, "[FAIL] [rule 2] src/app.py _fmt"))

    def test_public_granularity_is_the_default_and_values_are_closed(self):
        # req: 1673f5
        rc_default, _, fails, _ = self.scan({"src/app.py": app_with(PRIVATE_HELPERS)})
        rc_bad, _, _, _ = self.scan({"instrumentum.json": cfg(rules={"granularity": "everything"})})
        self.assertFalse(has(fails, "[FAIL] [rule 2] "))
        self.assertEqual(rc_bad, 2)


class BindingsTest(TraceCase):
    def other_bound(self, extra_cfg=None):
        app = support._APP.replace("verification: tests/test_app.py", "verification: tests/test_other.py", 1)
        files = {"src/app.py": app, "tests/test_other.py": OTHER_TEST}
        if extra_cfg:
            files["instrumentum.json"] = extra_cfg
        return self.scan(files)

    def test_dash_and_missing_verification_fail_rule_7(self):
        # req: 6a3885
        dash = support._APP.replace("verification: tests/test_app.py", "verification: -", 1)
        gone = support._APP.replace("verification: tests/test_app.py", "verification: tests/missing.py", 1)
        _, _, f1, _ = self.scan({"src/app.py": dash})
        _, _, f2, _ = self.scan({"src/app.py": gone})
        self.assertTrue(has(f1, "[FAIL] [rule 7] [fn:aa0a01]"))
        self.assertTrue(has(f2, "[FAIL] [rule 7] [fn:aa0a01]"))

    def test_reach_mode_requires_calls_from_the_test_file(self):
        # req: 6a3885
        _, _, fails, _ = self.other_bound()
        self.assertTrue(has(fails, "[FAIL] [rule 7] [fn:aa0a01]"))

    def test_mention_mode_accepts_fixture_and_rejects_unrelated_file(self):
        # req: 6a3885
        mention = cfg(rules={"bindings": "mention"})
        _, ok, f_ok, _ = self.scan({"instrumentum.json": mention})
        _, _, f_other, _ = self.other_bound(mention)
        self.assertEqual(ok["trace"][1], 0)
        self.assertFalse(has(f_ok, "[FAIL] [rule 7] "))
        self.assertTrue(has(f_other, "[FAIL] [rule 7] [fn:aa0a01]"))


class DebtTest(TraceCase):
    def test_entry_without_finding_fails_rule_11(self):
        # req: 6f21a9
        files = {"BASE-CONFORMANCE.md": conformance_with("- `[rule 2] src/app.py nothing`: x")}
        rc, _, fails, _ = self.scan(files)
        self.assertEqual(rc, 1)
        self.assertTrue(has(fails, "[FAIL] [rule 11] ", "nothing"))

    def test_tsv_ratchet_above_actual_count_fails_rule_11(self):
        # req: 6f21a9
        debt = {"format": "tsv", "file": "tools/debt.tsv"}
        files = {"instrumentum.json": cfg(debt=debt),
                 "tools/debt.tsv": "cases-requirement\taa0001=7\tlegacy\n"}
        _, _, fails, _ = self.scan(files)
        self.assertTrue(has(fails, "[FAIL] [rule 11] "))

    def test_check_prints_debt_count(self):
        # req: 6f21a9
        app = public_app("extra")
        files = {"src/app.py": app, "BASE-CONFORMANCE.md": conformance_with("- `unit src/app.py:extra`: legacy")}
        _, _, _, clean = self.scan()
        _, _, _, out = self.scan(files)
        self.assertIn("debt: 0 items (rule 11)", clean)
        self.assertIn("debt: 1 items (rule 11)", out)


if __name__ == "__main__":
    unittest.main()
