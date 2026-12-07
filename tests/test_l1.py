"""CLI tests for the L1 gates of `check` (spec, testing, hygiene, flags, pinned tool, levels)."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support
from support import make_repo, run, failures, summaries
from instrumentum.cli import main

_C = "# " + "req:"
BASE_CFG = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"]}


def cfg(**extra):
    """Return the base instrumentum.json text plus extra top-level keys."""
    data = dict(BASE_CFG)
    data.update(extra)
    return json.dumps(data)


def with_prefix(err, prefix):
    """Failure lines that start with `[FAIL] ` + prefix."""
    return [ln for ln in failures(err) if ln.startswith("[FAIL] " + prefix)]


def names_in(lines, text):
    """Failure lines that contain text."""
    return [ln for ln in lines if text in ln]


def count_with(err, text):
    """Failure lines of err that contain text."""
    return sum(text in f for f in failures(err))


def both_headers(old, new):
    """AGENTS.md and BASE-CONFORMANCE.md with `old` replaced by `new` on line 1 (L2 fixture)."""
    files = support.valid_files("L2")
    return {
        "AGENTS.md": files["AGENTS.md"].replace(old, new, 1),
        "BASE-CONFORMANCE.md": files["BASE-CONFORMANCE.md"].replace(old, new, 1),
    }


def py_tests(count, req):
    """A test file with `count` methods each citing req."""
    text = "import unittest\n\n\nclass T(unittest.TestCase):\n"
    for i in range(count):
        text += f"    def test_{i}(self):\n        {_C} {req}\n        self.assertTrue(True)\n"
    return text


def string_cites(count, req):
    """A test file whose only mentions of req are inside strings or trailing comments."""
    text = "import unittest\n\n\nclass T(unittest.TestCase):\n"
    for i in range(count):
        text += f"    def test_{i}(self):\n        note = \"{_C} {req}\"\n        self.assertTrue(note)  {_C} {req}\n"
    return text


def table_script(rows):
    """A shell-cases test file with one case that feeds a loop from a heredoc of `rows` rows."""
    text = f"#!/usr/bin/env bash\ncaso \"table\"\n{_C} aa0001\nwhile read -r a b; do\n  :\ndone <<EOF\n"
    for i in range(rows):
        text += f"{i} {i}\n"
    return text + "EOF\n"


class Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def check(self, files=None, level="L2", sub=None):
        tmp = self.tmp / sub if sub else self.tmp
        repo = make_repo(tmp, level, files)
        rc, out, err = run(["check"], repo, main=main)
        return repo, rc, out, err


class SpecTest(Base):
    def test_valid_repository_passes_spec(self):
        # req: 05f2c7
        _, _, out, err = self.check()
        self.assertEqual(summaries(out)["spec"], (1, 0, 0))
        self.assertEqual(with_prefix(err, "[rule 22]"), [])

    def test_corrupt_spec_copy_fails(self):
        # req: 05f2c7
        spec = support.valid_files()["docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md"]
        _, rc, out, err = self.check({"docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md": spec + "x\n"})
        self.assertEqual(rc, 1)
        self.assertTrue(with_prefix(err, "[rule 22] "))
        self.assertGreaterEqual(summaries(out)["spec"][1], 1)

    def test_conformance_first_line_differs(self):
        # req: 05f2c7
        conf = support.valid_files()["BASE-CONFORMANCE.md"].replace("Modules: S", "Modules: S,I", 1)
        _, _, out, err = self.check({"BASE-CONFORMANCE.md": conf})
        self.assertTrue(with_prefix(err, "[rule 22] "))
        self.assertGreaterEqual(summaries(out)["spec"][1], 1)

    def test_incomplete_header_fails(self):
        # req: 05f2c7
        short = "Mandatory-Base: v1.1.0 | Repo: https://example.invalid/x.git\n\n# Doc\n"
        _, _, out, err = self.check({"AGENTS.md": short, "BASE-CONFORMANCE.md": short})
        self.assertTrue(with_prefix(err, "[rule 22] "))
        self.assertGreaterEqual(summaries(out)["spec"][1], 1)

    def test_unknown_profile_and_module_fail(self):
        # req: 05f2c7
        _, _, out1, err1 = self.check(both_headers("Profile: Library / SDK / CLI", "Profile: Imaginary Thing"), sub="p")
        _, _, out2, err2 = self.check(both_headers("Modules: S", "Modules: X"), sub="m")
        self.assertTrue(with_prefix(err1, "[rule 22] "))
        self.assertTrue(with_prefix(err2, "[rule 22] "))
        self.assertGreaterEqual(summaries(out1)["spec"][1] + summaries(out2)["spec"][1], 2)


class TestingGateTest(Base):
    def test_more_cases_than_max_for_one_requirement(self):
        # req: 0ca988
        _, rc, out, err = self.check({"tests/test_many.py": py_tests(6, "aa0001")})
        lines = names_in(with_prefix(err, "[rule §7] "), "aa0001")
        self.assertEqual(rc, 1)
        self.assertEqual(len(lines), 1)
        self.assertGreaterEqual(summaries(out)["testing"][1], 1)
        conf = cfg(testing={"max_cases": 2})
        at = self.check({"instrumentum.json": conf, "tests/test_one.py": py_tests(1, "aa0001")}, sub="at")
        over = self.check({"instrumentum.json": conf, "tests/test_two.py": py_tests(2, "aa0001")}, sub="over")
        self.assertEqual(names_in(with_prefix(at[3], "[rule §7] "), "aa0001"), [])
        self.assertEqual(len(names_in(with_prefix(over[3], "[rule §7] "), "aa0001")), 1)
        self.assertEqual(summaries(at[2])["testing"][1], 0)

    def test_case_complexity_above_max(self):
        # req: 0ca988
        body = (
            "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_branchy(self):\n"
            f"        {_C} aa0002\n        a = 1\n        if a:\n            a = 2\n"
            "        if a:\n            a = 3\n        if a:\n            a = 4\n"
        )
        _, _, out, err = self.check({"tests/test_branchy.py": body})
        self.assertTrue(names_in(with_prefix(err, "[rule §7-ccn] "), "test_branchy"))
        self.assertGreaterEqual(summaries(out)["testing"][1], 1)

    def test_file_with_zero_cases_fails(self):
        # req: 0ca988
        _, _, out, err = self.check({"tests/test_empty.py": ""})
        self.assertTrue(names_in(with_prefix(err, "[rule §7] "), "tests/test_empty.py"))
        self.assertEqual(summaries(out)["testing"][1], 1)

    def test_citation_in_string_or_not_at_line_start_is_not_counted(self):
        # req: 0ca988
        _, rc, out, err = self.check({"tests/test_strings.py": string_cites(5, "aa0001")})
        self.assertEqual(with_prefix(err, "[rule §7"), [])
        self.assertEqual(summaries(out)["testing"][1], 0)

    def test_shell_table_with_too_many_rows(self):
        # req: 0ca988
        conf = cfg(tests=["test/test-*.sh"], testing={"dialect": "shell-cases", "case_pattern": "^caso\\s"})
        files = {"instrumentum.json": conf, "test/test-tab.sh": table_script(9)}
        _, _, out, err = self.check(files, level="L1")
        self.assertTrue(names_in(with_prefix(err, "[rule §7-table] "), "test/test-tab.sh"))
        self.assertGreaterEqual(summaries(out)["testing"][1], 1)

SILENT_PY = (
    "import unittest\n\n\ndef check_it(tc):\n    tc.assertTrue(True)\n\n\nclass S(unittest.TestCase):\n"
    f"    def test_silent(self):\n        {_C} aa0001\n        x = 1 + 1\n\n"
    f"    def test_via_helper(self):\n        {_C} aa0002\n        check_it(self)\n"
)
SHELL_CASES = (
    "#!/usr/bin/env bash\n"
    f"caso passing\n{_C} aa0001\ncheck \"x\" true\n"
    f"caso silentone\n{_C} aa0001\necho hi\n"
    f"caso commented\n{_C} aa0002\n# check \"x\" true\n"
)
SHELL_CFG = {"tests": ["test/test-*.sh"], "testing": {"dialect": "shell-cases", "case_pattern": "^caso\\s"}}


def debt_conformance(entry):
    """The fixture conformance document with `entry` as the only debt line."""
    text = support.valid_files()["BASE-CONFORMANCE.md"]
    return text.replace("None.\n\n## Base release", f"- `{entry}`: legacy case\n\n## Base release", 1)


class NoAssertTest(Base):
    def test_python_case_without_assertion(self):
        # req: dc5a17
        _, _, out0, _ = self.check(sub="ctl")
        _, rc, out, err = self.check({"tests/test_silent.py": SILENT_PY}, sub="def")
        lines = with_prefix(err, "[rule §7] ")
        self.assertEqual(summaries(out0)["testing"][1], 0)
        self.assertEqual(rc, 1)
        self.assertEqual(len(names_in(lines, "expected > 0 assertions; observed 0")), 1)
        self.assertEqual(len(names_in(lines, "tests/test_silent.py:")), 1)
        self.assertEqual(names_in(lines, "test_via_helper"), [])
        self.assertEqual(summaries(out)["testing"][1], 1)

    def test_shell_case_without_assertion(self):
        # req: dc5a17
        files = {"instrumentum.json": cfg(**SHELL_CFG), "test/test-sh.sh": SHELL_CASES}
        _, _, out, err = self.check(files, level="L1")
        lines = names_in(with_prefix(err, "[rule §7] "), "expected > 0 assertions; observed 0")
        self.assertEqual(len(lines), 2)
        self.assertEqual(len(names_in(lines, "silentone")), 1)
        self.assertEqual(len(names_in(lines, "commented")), 1)
        self.assertEqual(names_in(lines, "passing"), [])
        self.assertEqual(summaries(out)["testing"][1], 2)

    def test_no_assert_debt(self):
        # req: dc5a17
        entry = "no-assert tests/test_silent.py:test_silent"
        files = {"tests/test_silent.py": SILENT_PY, "BASE-CONFORMANCE.md": debt_conformance(entry)}
        _, _, out, err = self.check(files, sub="hid")
        stale = {"tests/test_silent.py": SILENT_PY, "BASE-CONFORMANCE.md": debt_conformance("no-assert tests/test_silent.py:nonexistent")}
        _, _, _, err2 = self.check(stale, sub="stale")
        self.assertEqual(names_in(with_prefix(err, "[rule §7] "), "expected > 0"), [])
        self.assertEqual(summaries(out)["testing"][1], 0)
        self.assertTrue(names_in(with_prefix(err2, "[rule 11] "), "no-assert"))


def changelog(state, changes, retired="Retired elements: none.\n"):
    """A CHANGELOG.md with one element."""
    return (
        "# Changelog\n\n### App (src/)\n\n" + f"**Current state:** {state}\n**Latest changes:**\n"
        + changes + "\n" + retired
    )


class HygieneTest(Base):
    def test_changelog_with_four_changes(self):
        # req: 3cb694
        change = "- 2026-12-07 · added: `aa0a01`.\n"
        _, rc, out, err = self.check({"CHANGELOG.md": changelog("adds sums.", change * 4)})
        self.assertEqual(rc, 1)
        self.assertTrue(with_prefix(err, "[rule M11] "))
        self.assertGreaterEqual(summaries(out)["hygiene"][1], 1)

    def test_unknown_id_and_forbidden_regex(self):
        # req: 3cb694
        text = changelog("adds sums, hand-kept list.", "- 2026-12-07 · added: `aa0a01`, `bb0bb0`.\n")
        files = {"CHANGELOG.md": text, "instrumentum.json": cfg(changelog={"forbidden": ["hand-kept"]})}
        _, _, _, err = self.check(files)
        lines = with_prefix(err, "[rule 3] ")
        self.assertEqual(len(lines), 2)
        self.assertEqual(len(names_in(lines, "bb0bb0")), 1)

    def test_untracked_file(self):
        # req: 3cb694
        repo = make_repo(self.tmp)
        support.write(repo, {"notes.txt": "scratch\n"})
        rc, out, err = run(["check"], repo, main=main)
        self.assertTrue(names_in(with_prefix(err, "[rule §10.3] "), "notes.txt"))
        self.assertGreaterEqual(summaries(out)["hygiene"][1], 1)

    def test_required_document_missing(self):
        # req: 3cb694
        files = {"instrumentum.json": cfg(documents={"required": ["docs/MISSING.md"]})}
        _, _, out, err = self.check(files)
        self.assertTrue(names_in(with_prefix(err, "[rule §10] "), "docs/MISSING.md"))
        self.assertGreaterEqual(summaries(out)["hygiene"][1], 1)

    def test_conformance_row_missing(self):
        # req: 3cb694
        conf = support.valid_files()["BASE-CONFORMANCE.md"].replace("| M7 | sample | meets |\n", "")
        _, _, out, err = self.check({"BASE-CONFORMANCE.md": conf})
        self.assertTrue(names_in(with_prefix(err, "[rule §16] "), "M7"))
        self.assertGreaterEqual(summaries(out)["hygiene"][1], 1)


FLAG_OK = "[flag:new_ui] owner: ana · requirement: aa0001 · removal: when stable · expires: 2026-06-01\n"


def flag_files(registry, usage=None, extra=None):
    """Files for a flags scenario at L1."""
    files = {
        "instrumentum.json": cfg(flags={"registry": "docs/FLAGS.md", "usage": usage}),
        "docs/FLAGS.md": "# Flags\n\n" + registry,
    }
    files.update(extra or {})
    return files


class FlagsTest(Base):
    def check_today(self, today, files, sub=None):
        with mock.patch.dict(os.environ, {"INSTRUMENTUM_TODAY": today}):
            return self.check(files, level="L1", sub=sub)

    def test_expired_flag_fails(self):
        # req: 3ebf26
        registry = FLAG_OK.replace("2026-06-01", "2026-01-01")
        _, rc, out, err = self.check_today("2026-06-01", flag_files(registry))
        self.assertEqual(rc, 1)
        self.assertTrue(names_in(with_prefix(err, "[rule O6] "), "new_ui"))
        self.assertGreaterEqual(summaries(out)["hygiene"][1], 1)

    def test_flag_expiring_today_passes(self):
        # req: 3ebf26
        _, _, out, err = self.check_today("2026-06-01", flag_files(FLAG_OK))
        self.assertEqual(with_prefix(err, "[rule O6]"), [])
        self.assertEqual(summaries(out)["hygiene"][1], 0)

    def test_flag_without_owner_fails(self):
        # req: 3ebf26
        registry = FLAG_OK.replace("owner: ana · ", "")
        _, _, _, err = self.check_today("2026-05-01", flag_files(registry))
        self.assertTrue(names_in(with_prefix(err, "[rule O6] "), "new_ui"))

    def test_flag_used_but_not_registered(self):
        # req: 3ebf26
        usage = 'flag\\("([a-z_]+)"\\)'
        extra = {"src/flags.py": 'def _use():\n    return flag("other_ui")\n'}
        _, _, _, err = self.check_today("2026-05-01", flag_files(FLAG_OK, usage, extra))
        lines = with_prefix(err, "[rule O6] ")
        self.assertEqual(len(names_in(lines, "other_ui")), 1)
        self.assertEqual(names_in(lines, "new_ui"), [])


class PinnedToolTest(Base):
    def tool_files(self, pinned):
        text = "pretend artifact\n"
        sha = hashlib.sha256(text.encode()).hexdigest()[:12]
        tool = {"path": "tools/instrumentum.pyz", "sha256_12": pinned or sha}
        return {"instrumentum.json": cfg(tool=tool), "tools/instrumentum.pyz": text}

    def test_sha_mismatch_fails(self):
        # req: c37db9
        _, rc, out, err = self.check(self.tool_files("000000000000"), level="L1")
        self.assertEqual(rc, 1)
        self.assertTrue(names_in(with_prefix(err, "[rule S5] "), "tools/instrumentum.pyz"))
        self.assertGreaterEqual(summaries(out)["hygiene"][1], 1)

    def test_matching_sha_passes(self):
        # req: c37db9
        _, _, out, err = self.check(self.tool_files(None), level="L1")
        self.assertEqual(with_prefix(err, "[rule S5]"), [])
        self.assertEqual(summaries(out)["hygiene"][1], 0)

    def test_missing_file_fails(self):
        # req: c37db9
        files = self.tool_files(None)
        files["tools/instrumentum.pyz"] = None
        _, _, _, err = self.check(files, level="L1")
        self.assertTrue(with_prefix(err, "[rule S5] "))


L1_NAMES = {"spec", "testing", "oracles", "hygiene", "releases"}


class LevelTest(Base):
    def test_l1_runs_only_l1_gates(self):
        # req: b0224f
        _, _, out, _ = self.check(level="L1")
        names = set(summaries(out))
        self.assertTrue(L1_NAMES.issubset(names))
        self.assertTrue(names.isdisjoint({"trace", "flows"}))

    def test_l2_adds_trace_and_flows(self):
        # req: b0224f
        _, _, out, _ = self.check(level="L2")
        self.assertTrue((L1_NAMES | {"trace", "flows"}).issubset(set(summaries(out))))

    def test_header_without_level_is_l3(self):
        # req: b0224f
        files = both_headers(" | Level: L2", "")
        _, _, out, _ = self.check(files)
        self.assertTrue((L1_NAMES | {"trace", "flows"}).issubset(set(summaries(out))))

    def test_l3_leaves_static_callers_to_runtime(self):
        # req: b0224f
        orphan = {"src/app.py": support.valid_files()["src/app.py"] + "\n\ndef orphan():\n    return 1\n"}
        _, _, _, err_l2 = self.check(orphan, sub="l2")
        _, _, _, err_l3 = self.check(orphan, level="L3", sub="l3")
        self.assertEqual([count_with(err_l2, "[rule 13] src/app.py orphan"), count_with(err_l3, "[rule 13] src/app.py orphan")], [1, 0])


if __name__ == "__main__":
    unittest.main()
