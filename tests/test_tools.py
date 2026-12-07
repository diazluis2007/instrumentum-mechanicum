"""CLI tests for run-tests, lint, secrets, verdict, catalog and id."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

from instrumentum.cli import main
from support import failures, git, make_repo, run, summaries, valid_files

L1_NAMES = "spec testing oracles hygiene releases tests lint secrets".split()
L2_NAMES = L1_NAMES + "trace flows graph evals".split()


def junit(cases: str) -> str:
    """JUnit XML text with the given <testcase> elements."""
    return f'<?xml version="1.0"?><testsuites><testsuite name="s">{cases}</testsuite></testsuites>'


def case(name: str, inner: str = "", time: str = "0.01") -> str:
    """One <testcase> element."""
    return f'<testcase classname="tests.t.T" name="{name}" file="tests/t.py" time="{time}">{inner}</testcase>'


def with_debt(entry: str) -> dict:
    """File override that puts one debt entry in the conformance document."""
    text = valid_files()["BASE-CONFORMANCE.md"].replace("\nNone.\n", f"\n- `{entry}`: reason\n", 1)
    return {"BASE-CONFORMANCE.md": text}


def summary_text(names, fail="", skip="") -> str:
    """Summary lines for names; the name `fail` has 1 FAIL, the name `skip` has 1 SKIP."""
    lines = []
    for n in names:
        f = 1 if n == fail else 0
        s = 1 if n == skip else 0
        lines.append(f"== SUMMARY {n}: 1 OK, {f} FAIL, {s} SKIP ==")
    return "\n".join(lines) + "\n"


def forget_modules(case) -> None:
    """Register cleanups that drop the fixture modules imported by the built-in runner."""
    for name in ("app", "test_app", "tests.test_app"):
        case.addCleanup(sys.modules.pop, name, None)


def without(names, drop):
    """names minus drop."""
    return [n for n in names if n != drop]


def snapshot(repo: Path) -> list:
    """Sorted (path, bytes) of every file outside .git."""
    items = []
    for p in sorted(repo.rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(repo).parts:
            items.append((str(p), p.read_bytes()))
    return items


def word_in_tree(repo: Path, word: str) -> bool:
    """True when word occurs in any file outside .git."""
    for p in repo.rglob("*"):
        if p.is_file() and ".git" not in p.relative_to(repo).parts and word in p.read_text(errors="ignore"):
            return True
    return False


class _Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def xml(self, name: str, cases: str) -> str:
        path = self.tmp / name
        path.write_text(junit(cases), encoding="utf-8")
        return str(path)


class RunTestsTest(_Base):
    def test_pass_and_skip_counts(self):
        # req: 1341c2
        repo = make_repo(self.tmp)
        good = self.xml("ok.xml", case("a") + case("b"))
        rc, out, err = run(["run-tests", "--junit", good], repo, main=main)
        self.assertEqual((rc, summaries(out)["tests"]), (0, (2, 0, 0)))
        self.assertIn("== SUMMARY tests: 2 OK, 0 FAIL, 0 SKIP ==", out)
        skipped = self.xml("skip.xml", case("a") + case("b", "<skipped/>"))
        rc, out, err = run(["run-tests", "--junit", skipped], repo, main=main)
        self.assertEqual((rc, summaries(out)["tests"]), (1, (1, 0, 1)))
        # two files after one --junit (as a shell glob expands): A passes, B fails
        pass_a = self.xml("a.xml", case("a"))
        fail_b = self.xml("b.xml", case("b", '<failure message="x"/>'))
        rc, out, err = run(["run-tests", "--junit", pass_a, fail_b], repo, main=main)
        self.assertEqual((rc, summaries(out)["tests"]), (1, (1, 1, 0)))

    def test_failure_and_error_fail(self):
        # req: 1341c2
        repo = make_repo(self.tmp)
        bad = self.xml("bad.xml", case("a", '<failure message="x"/>') + case("b", '<error message="y"/>') + case("c"))
        rc, out, err = run(["run-tests", "--junit", bad], repo, main=main)
        self.assertEqual(rc, 1)
        self.assertEqual(summaries(out)["tests"], (1, 2, 0))
        self.assertEqual(len(failures(err)), 2)
        self.assertTrue(failures(err)[0].startswith("[FAIL] [rule §7] "))

    def test_slow_case_and_time_debt(self):
        # req: 1341c2
        repo = make_repo(self.tmp)
        slow = self.xml("slow.xml", case("a") + case("test_slow", time="1.5"))
        rc, out, err = run(["run-tests", "--junit", slow], repo, main=main)
        self.assertEqual((rc, summaries(out)["tests"][1]), (1, 1))
        self.assertIn("[FAIL] [rule §7] ", err)
        sub = Path(self.tmp) / "d"
        sub.mkdir()
        repo2 = make_repo(sub, files=with_debt("time tests/t.py:test_slow=1500"))
        rc, out, err = run(["run-tests", "--junit", slow], repo2, main=main)
        self.assertEqual((rc, summaries(out)["tests"][1]), (0, 0))

    def test_zero_cases_and_unreadable_xml(self):
        # req: 1341c2
        repo = make_repo(self.tmp)
        empty = self.xml("empty.xml", "")
        rc, out, err = run(["run-tests", "--junit", empty], repo, main=main)
        self.assertEqual((rc, summaries(out)["tests"][1]), (1, 1))
        self.assertIn("[FAIL] [rule §7] ", err)
        broken = self.tmp / "broken.xml"
        broken.write_text("<testsuite><testcase", encoding="utf-8")
        rc, out, err = run(["run-tests", "--junit", str(broken)], repo, main=main)
        self.assertEqual(rc, 2)

    def test_builtin_runner_and_junit_out(self):
        # req: 1341c2
        forget_modules(self)
        repo = make_repo(self.tmp)
        report = self.tmp / "r.xml"
        rc, out, err = run(["run-tests", "--junit-out", str(report)], repo, main=main)
        self.assertEqual((rc, summaries(out)["tests"]), (0, (2, 0, 0)))
        self.assertTrue(report.is_file())
        rc, out, err = run(["run-tests", "--junit", str(report)], repo, main=main)
        self.assertEqual((rc, summaries(out)["tests"]), (0, (2, 0, 0)))


RUFF = "src/app.py:1:1: F401 'os' imported but unused\n"


class LintTest(_Base):
    def test_ruff_finding_fails_and_clean_passes(self):
        # req: 1d41b8
        repo = make_repo(self.tmp)
        rc, out, err = run(["lint"], repo, RUFF + "Found 1 error.\n", main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (1, 1))
        self.assertTrue(failures(err)[0].startswith("[FAIL] [rule §7.6] "))
        rc, out, err = run(["lint"], repo, "All checks passed!\n", main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (0, 0))

    def test_shellcheck_finding_fails(self):
        # req: 1d41b8
        repo = make_repo(self.tmp)
        rc, out, err = run(["lint"], repo, "scripts/x.sh:3:5: warning: foo [SC2086]\n", main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (1, 1))
        self.assertTrue(failures(err)[0].startswith("[FAIL] [rule §7.6] "))

    def test_unreadable_line_fails(self):
        # req: 1d41b8
        repo = make_repo(self.tmp)
        rc, out, err = run(["lint"], repo, "this is not linter output\n", main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (1, 1))
        self.assertTrue(failures(err)[0].startswith("[FAIL] [rule §7.6] "))

    def test_lint_disabled_hides_finding(self):
        # req: 1d41b8
        repo = make_repo(self.tmp, files=with_debt("lint-disabled ruff:src/:F401"))
        rc, out, err = run(["lint"], repo, RUFF + "Found 1 error.\n", main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (0, 0))
        self.assertEqual(failures(err), [])

    def test_lint_count_ratchet(self):
        # req: 1d41b8
        repo = make_repo(self.tmp, files=with_debt("lint ruff:src/app.py:F401=1"))
        rc, out, err = run(["lint"], repo, RUFF, main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (0, 0))
        rc, out, err = run(["lint"], repo, RUFF + "src/app.py:2:1: F401 'sys' imported but unused\n", main=main)
        self.assertEqual((rc, summaries(out)["lint"][1] > 0), (1, True))


def era_line(repo: Path, rel: str, text: str) -> str:
    """A ruff ERA001 line for the first line of rel whose stripped text is `text`."""
    lines = (repo / rel).read_text(encoding="utf-8").splitlines()
    number = [x.strip() for x in lines].index(text) + 1
    return f"{rel}:{number}:9: ERA001 Found commented-out code\n"


class LintCitationTest(_Base):
    def test_requirement_citation_is_not_commented_out_code(self):
        # req: dfd56e
        repo = make_repo(self.tmp)
        rc, out, err = run(["lint"], repo, era_line(repo, "tests/test_app.py", "# req: aa0001"), main=main)
        self.assertEqual((rc, summaries(out)["lint"][1], failures(err)), (0, 0, []))

    def test_flow_citation_is_not_commented_out_code(self):
        # req: dfd56e
        files = {"instrumentum.json": '{"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"], '
                                      '"grammar": {"flow_citation": "flow"}}',
                 "tests/test_app.py": valid_files()["tests/test_app.py"].replace("# req: aa0002", "# req: aa0002\n        # flow: aa0f01")}
        repo = make_repo(self.tmp, files=files, git_repo=False)
        rc, out, err = run(["lint"], repo, era_line(repo, "tests/test_app.py", "# flow: aa0f01"), main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (0, 0), msg=err)

    def test_other_commented_out_code_still_fails(self):
        # req: dfd56e
        repo = make_repo(self.tmp, files={"src/app.py": valid_files()["src/app.py"] + "# x: int = 1\n"})
        rc, out, err = run(["lint"], repo, era_line(repo, "src/app.py", "# x: int = 1")
                           + "tests/missing.py:3:9: ERA001 Found commented-out code\n", main=main)
        self.assertEqual((rc, summaries(out)["lint"][1]), (1, 2))
        self.assertTrue(all(f.startswith("[FAIL] [rule §7.6] ") for f in failures(err)), msg=err)


SECRET = "REDACTED-VALUE-123"
REPORT = json.dumps([{"RuleID": "generic-api-key", "File": "/w/src/app.py", "StartLine": 3,
                      "Secret": SECRET, "Match": f"key={SECRET}"}])


class SecretsTest(_Base):
    def test_finding_reported_without_value(self):
        # req: 1e0a80
        repo = make_repo(self.tmp)
        rc, out, err = run(["secrets"], repo, REPORT, main=main)
        self.assertEqual((rc, summaries(out)["secrets"][1]), (1, 1))
        line = failures(err)[0]
        self.assertIn("[FAIL] [rule §8] secret generic-api-key in ", line)
        self.assertIn("src/app.py:3", line)
        self.assertNotIn(SECRET, out + err)

    def test_empty_report_passes(self):
        # req: 1e0a80
        repo = make_repo(self.tmp)
        rc, out, err = run(["secrets"], repo, "[]", main=main)
        self.assertEqual((rc, summaries(out)["secrets"][1]), (0, 0))

    def test_unreadable_report_fails(self):
        # req: 1e0a80
        repo = make_repo(self.tmp)
        rc, out, err = run(["secrets"], repo, "not json", main=main)
        self.assertEqual(rc, 1)
        self.assertEqual(len(failures(err)), 1)


def verdict_lines(out: str) -> list:
    """Lines of out that are a verdict."""
    return [x for x in out.splitlines() if re.fullmatch(r"(UN)?VERIFIED \(L[123]\)", x.strip())]


class VerdictTest(_Base):
    def test_all_green_l2_verified(self):
        # req: 39dcf0
        repo = make_repo(self.tmp, git_repo=False)
        rc, out, err = run(["verdict"], repo, summary_text(L2_NAMES), main=main)
        self.assertEqual((rc, verdict_lines(out)), (0, ["VERIFIED (L2)"]))

    def test_missing_summary_unverified(self):
        # req: 39dcf0
        repo = make_repo(self.tmp, git_repo=False)
        names = without(L2_NAMES, "evals")
        rc, out, err = run(["verdict"], repo, summary_text(names), main=main)
        self.assertEqual((rc, verdict_lines(out)), (1, ["UNVERIFIED (L2)"]))
        self.assertIn("evals (no summary: the gate did not finish)", err)

    def test_skip_unverified(self):
        # req: 39dcf0
        repo = make_repo(self.tmp, git_repo=False)
        rc, out, err = run(["verdict"], repo, summary_text(L2_NAMES, skip="lint"), main=main)
        self.assertEqual((rc, verdict_lines(out)), (1, ["UNVERIFIED (L2)"]))
        self.assertIn("[FAIL] lint: 0 failures, 1 skips", err)

    def test_expect_list_replaces_default(self):
        # req: 39dcf0
        repo = make_repo(self.tmp, git_repo=False)
        rc, out, err = run(["verdict", "--expect", "a,b"], repo, summary_text(["a", "b"]), main=main)
        self.assertEqual((rc, verdict_lines(out)), (0, ["VERIFIED (L2)"]))

    def test_l1_verified(self):
        # req: 39dcf0
        repo = make_repo(self.tmp, level="L1", git_repo=False)
        rc, out, err = run(["verdict"], repo, summary_text(L1_NAMES), main=main)
        self.assertEqual((rc, verdict_lines(out)), (0, ["VERIFIED (L1)"]))


class TransparencyTest(_Base):
    def test_verdict_prints_debt_and_planned_requirements(self):
        # req: bc3870
        files = {"docs/REQUIREMENTS.md": valid_files()["docs/REQUIREMENTS.md"] + PLANNED, **with_debt("lint ruff:src/app.py:F401=1")}
        repo = make_repo(self.tmp, files=files, git_repo=False)
        rc, out, err = run(["verdict"], repo, summary_text(L2_NAMES), main=main)
        self.assertIn("debt: 1 items · planned requirements: 1 (bb0001)", out)
        self.assertEqual(verdict_lines(out), ["VERIFIED (L2)"])

    def test_skip_prints_its_blast_radius(self):
        # req: bc3870
        repo = make_repo(self.tmp, git_repo=False)
        report = self.tmp / "r.xml"
        report.write_text(junit(case("a", "<skipped/>").replace("tests/t.py", "tests/test_app.py") + case("b", "<skipped/>")),
                          encoding="utf-8")
        rc, out, err = run(["run-tests", "--junit", str(report)], repo, main=main)
        self.assertIn("[SKIP] tests/test_app.py:a: blast radius fl:aa0f01", err)
        self.assertIn("[SKIP] tests/t.py:b: blast radius none", err)
        self.assertEqual(summaries(out)["tests"][2], 2)


class LevelThreeTest(_Base):
    def test_l3_without_l3_gates_is_unverified(self):
        # req: 36391d
        repo = make_repo(self.tmp, level="L3", git_repo=False)
        rc, out, err = run(["verdict"], repo, summary_text(L2_NAMES), main=main)
        self.assertEqual((rc, verdict_lines(out)), (1, ["UNVERIFIED (L3)"]))
        self.assertIn("clones (no summary: not provided by instrumentum", err)
        self.assertIn("runtime (no summary: not provided by instrumentum", err)

    def test_l3_with_project_steps_is_verified(self):
        # req: 36391d
        repo = make_repo(self.tmp, level="L3", git_repo=False)
        rc, out, err = run(["verdict"], repo, summary_text(L2_NAMES + ["clones", "runtime"]), main=main)
        self.assertEqual((rc, verdict_lines(out)), (0, ["VERIFIED (L3)"]))

    def test_header_without_level_is_l3(self):
        # req: 36391d
        files = {name: valid_files()[name].replace(" | Level: L2", "", 1) for name in ("AGENTS.md", "BASE-CONFORMANCE.md")}
        repo = make_repo(self.tmp, files=files, git_repo=False)
        rc, out, err = run(["verdict"], repo, summary_text(L2_NAMES), main=main)
        self.assertEqual((rc, verdict_lines(out)), (1, ["UNVERIFIED (L3)"]))


PLANNED = ("\n[req:bb0001] The system must plan things · criterion: x · method: T · priority: low · status: planned\n")


class CatalogTest(_Base):
    def test_sorted_catalog_and_matrix(self):
        # req: 78d687
        repo = make_repo(self.tmp)
        rc, out, err = run(["catalog"], repo, main=main)
        self.assertEqual(rc, 0)
        self.assertLess(out.index("aa0a01"), out.index("aa0a02"))
        self.assertIn("aa0001", out)
        self.assertIn("sum.compute", out)

    def test_catalog_order_follows_id_not_file_order(self):
        # req: 78d687
        zeta = ("# [fn:a90000] zeta.first: sorts first by id\n"
                "#   type: domain · importance: low · effects: none · distinct_from: - · verification: tests/test_app.py · requirement: aa0001\n"
                "def zeta():\n    return 0\n")
        repo = make_repo(self.tmp, files={"src/zeta.py": zeta})
        _, out, _ = run(["catalog"], repo, main=main)
        self.assertLess(out.index("a90000"), out.index("aa0a01"))
        self.assertLess(out.index("aa0a01"), out.index("aa0a02"))

    def test_planned_in_separate_section(self):
        # req: 78d687
        text = valid_files()["docs/REQUIREMENTS.md"] + PLANNED
        repo = make_repo(self.tmp, files={"docs/REQUIREMENTS.md": text})
        rc, out, err = run(["catalog"], repo, main=main)
        self.assertEqual(rc, 0)
        self.assertLess(out.index("aa0002"), out.lower().index("planned"))
        self.assertLess(out.lower().index("planned"), out.index("bb0001"))

    def test_deterministic_and_writes_nothing(self):
        # req: 78d687
        repo = make_repo(self.tmp)
        before = snapshot(repo)
        first = run(["catalog"], repo, main=main)
        second = run(["catalog"], repo, main=main)
        self.assertEqual(first, second)
        self.assertEqual(snapshot(repo), before)
        self.assertEqual(git(repo, "status", "--porcelain"), "")


class IdTest(_Base):
    def test_id_is_new_six_hex(self):
        # req: 7a6fa3
        repo = make_repo(self.tmp)
        rc, out, err = run(["id"], repo, main=main)
        self.assertEqual(rc, 0)
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertRegex(out.strip(), r"^[0-9a-f]{6}$")
        self.assertFalse(word_in_tree(repo, out.strip()))


if __name__ == "__main__":
    unittest.main()
