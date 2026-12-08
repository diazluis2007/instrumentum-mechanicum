"""CLI tests of the base v1.2.0 gates: activation, brevity, loose files, references, rules 25-26, redundant cases."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import support
from instrumentum.cli import main
from support import commit_all, failures, git, make_repo, run, summaries, write

_C = "# " + "req:"
SPEC = "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md"
CFG = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"]}
L2_SUMMARIES = ("spec", "testing", "oracles", "hygiene", "releases", "tests", "lint", "secrets",
                "trace", "flows", "graph", "evals")
TAG = ("# [fn:aa0a04] sum.verify: checks a sum\n"
       "#   type: domain · importance: low · effects: none · distinct_from: - · verification: tests/test_app.py"
       " · requirement: aa0003\ndef check_sum(a):\n    return a\n")
NEW_TEST = f"import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        {_C} aa0003\n        self.assertTrue(1)\n"
TWIN_TESTS = (
    "import unittest\n\nimport app\n\n\nclass AppTest(unittest.TestCase):\n"
    f"    def test_add(self):\n        {_C} aa0001\n        self.assertEqual(app.add(2, 3), 5)\n\n"
    f"    def test_add_again(self):\n        {_C} aa0001\n        self.assertEqual(app.add(4, 1), 5)\n\n"
    f"    def test_report(self):\n        {_C} aa0002\n        self.assertEqual(app.report(2, 3), \"2 + 3 = 5\")\n"
)
SHELL_TWINS = (
    "#!/usr/bin/env bash\n"
    f"caso \"one\"\n{_C} aa0001\ncheck \"$(add 2 3)\" \"5\"\n"
    f"caso \"two\"\n{_C} aa0001\ncheck \"$(add 4 1)\" \"5\"\n"
)
ALLOWED = "\n## Allowed redundant tests (§7.1)\n\n- `{pair}`: two partitions\n"


def v12_files(level="L2"):
    """The valid fixture project declaring base v1.2.0 (its spec copy says 1.2.0 and carries a matching sha256)."""
    files = support.valid_files(level)
    spec = files[SPEC].replace("> **Version 1.1.0", "> **Version 1.2.0", 1)
    sha = hashlib.sha256(spec.encode("utf-8")).hexdigest()[:12]
    files[SPEC] = spec
    for doc in ("AGENTS.md", "BASE-CONFORMANCE.md"):
        files[doc] = files[doc].replace("v1.1.0 |", "v1.2.0 |", 1).replace(support.SPEC_SHA, sha, 1)
    return files


def with_rule(err, rule, text=""):
    """Failure lines of `rule` that contain text."""
    return [f for f in failures(err) if f.startswith(f"[FAIL] [rule {rule}] ") and text in f]


def conformance(level, extra="", debt=""):
    """The v1.2.0 conformance document with a debt line and extra sections."""
    text = v12_files(level)["BASE-CONFORMANCE.md"]
    if debt:
        text = text.replace("None.\n\n## Base release", f"- `{debt}`: legacy\n\n## Base release", 1)
    return text + extra


def agents(level, body):
    return v12_files(level)["AGENTS.md"] + body


class Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def repo(self, level="L2", files=None, sub="r", git_repo=True):
        return make_repo(self.tmp / sub, level, {**v12_files(level), **(files or {})}, git_repo=git_repo)

    def check(self, level="L2", files=None, sub="r"):
        rc, out, err = run(["check"], self.repo(level, files, sub), main=main)
        return rc, out, err

    def branch_commit(self, repo, files, message):
        write(repo, files)
        commit_all(repo, message)
        return git(repo, "rev-parse", "HEAD").strip()


class ActivationTest(Base):
    def test_v110_project_gets_no_new_summary(self):
        # req: 982ac5
        rc, out, err = run(["check"], make_repo(self.tmp, "L2"), main=main)
        self.assertEqual(rc, 0, msg=err)
        self.assertNotIn("brevity", summaries(out))
        self.assertNotIn("process", summaries(out))

    def test_v120_project_gets_brevity_and_process(self):
        # req: 982ac5
        rc, out, err = self.check("L2")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual((summaries(out)["brevity"], summaries(out)["process"]), ((1, 0, 0), (1, 0, 0)))

    def test_v120_l1_gets_brevity_only(self):
        # req: 982ac5
        rc, out, err = self.check("L1")
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("brevity", summaries(out))
        self.assertNotIn("process", summaries(out))

    def test_verdict_expects_the_new_summaries(self):
        # req: 982ac5
        repo = self.repo("L2", git_repo=False)
        stdin = "".join(f"== SUMMARY {n}: 1 OK, 0 FAIL, 0 SKIP ==\n" for n in L2_SUMMARIES)
        rc, out, err = run(["verdict"], repo, stdin=stdin, main=main)
        self.assertEqual(rc, 1)
        self.assertIn("brevity (no summary", err)
        self.assertIn("process (no summary", err)


class BrevityTest(Base):
    def test_long_comment_and_docstring_fail(self):
        # req: 317b2a
        app = support._APP.replace('"""Sample application."""', '"""' + "d" * 201 + '"""') + "\n# " + "c" * 99 + "\n"
        rc, out, err = self.check("L1", {"src/app.py": app})
        self.assertEqual(rc, 1)
        self.assertEqual(len(with_rule(err, "§7.7", "src/app.py:")), 2, msg=err)
        self.assertEqual(summaries(out)["brevity"][1], 2)

    def test_comment_block_over_three_lines_fails_and_tags_break_runs(self):
        # req: 317b2a
        block = "\n# one\n# two\n# three\n# four\nX = 1\n\n# a\n# b\n" + TAG
        _, _, err = self.check("L1", {"src/app.py": support._APP + block})
        found = with_rule(err, "§7.7", "src/app.py:")
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("consecutive comment lines", found[0])

    def test_commit_messages_are_bounded(self):
        # req: 317b2a
        repo = self.repo("L1")
        git(repo, "checkout", "-q", "-b", "work")
        long_subject = self.branch_commit(repo, {"README.md": "# Sample\n\n[fn:aa0a01]\n"}, "s" * 73)
        self.branch_commit(repo, {"README.md": "# Sample\n\n[fn:aa0a01] .\n"}, "ok\n\n" + "b" * 300 + "\n\nOracle-authorized-by: x")
        _, _, err = run(["check"], repo, main=main)
        found = with_rule(err, "§7.7", "commit ")
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn(long_subject[:10], found[0])

    def test_debt_holds_a_file_to_its_count(self):
        # req: 317b2a
        app = support._APP + "\n# " + "c" * 120 + "\n"
        rc, out, err = self.check("L1", {"src/app.py": app, "BASE-CONFORMANCE.md": conformance("L1", debt="brevity src/app.py=1")})
        _, _, stale = self.check("L1", {"src/app.py": app, "BASE-CONFORMANCE.md": conformance("L1", debt="brevity src/app.py=2")}, sub="s")
        self.assertEqual(summaries(out)["brevity"][1], 0, msg=err)
        self.assertEqual(len(with_rule(stale, "11", "brevity src/app.py=2")), 1, msg=stale)

    def test_pr_and_report_channels(self):
        # req: 37a45a
        repo = self.repo("L1", git_repo=False)
        long_pr = run(["brevity", "--channel", "pr"], repo, stdin="x" * 1501, main=main)
        fenced = run(["brevity", "--channel", "pr"], repo, stdin="ok\n```\n" + "y" * 3000 + "\n```\n", main=main)
        report = run(["brevity", "--channel", "report"], repo, stdin="z" * 801, main=main)
        self.assertEqual([long_pr[0], fenced[0], report[0]], [1, 0, 1], msg=long_pr[2] + fenced[2] + report[2])
        self.assertEqual(summaries(long_pr[1])["brevity-pr"], (0, 1, 0))
        self.assertEqual(summaries(report[1])["brevity-report"], (0, 1, 0))

    def test_invalid_channel_is_usage(self):
        # req: 37a45a
        repo = self.repo("L1", git_repo=False)
        self.assertEqual(run(["brevity", "--channel", "mail"], repo, stdin="x", main=main)[0], 2)
        self.assertEqual(run(["brevity"], repo, stdin="x", main=main)[0], 2)


class HygieneTest(Base):
    def test_loose_file_fails_until_categorized(self):
        # req: cf3c56
        loose = {"tools/fix.py": "print(1)\n"}
        _, _, err = self.check("L1", loose)
        cfg = json.dumps({**CFG, "files": {"categories": {"tooling": ["tools/*.py"]}}})
        _, out, ok = self.check("L1", {**loose, "instrumentum.json": cfg}, sub="c")
        self.assertEqual(len(with_rule(err, "M13", "tools/fix.py")), 1, msg=err)
        self.assertEqual(with_rule(ok, "M13"), [], msg=ok)
        self.assertEqual(summaries(out)["hygiene"][1], 0, msg=ok)

    def test_loose_file_debt(self):
        # req: cf3c56
        files = {"tools/fix.py": "print(1)\n", "BASE-CONFORMANCE.md": conformance("L1", debt="loose tools/fix.py")}
        _, out, err = self.check("L1", files)
        self.assertEqual(summaries(out)["hygiene"][1], 0, msg=err)

    def test_instruction_paths_must_exist(self):
        # req: 0bd87b
        body = "\nRun `scripts/gone.sh`, read `src/app.py` and `app.py`, scratch in `.tmp/`, see `object.verb`, `n/a`.\n"
        files = {"AGENTS.md": agents("L1", body), ".gitignore": "__pycache__/\n*.pyc\n.tmp/\n"}
        _, _, err = self.check("L1", files)
        found = with_rule(err, "M12")
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("scripts/gone.sh", found[0])

    def test_instruction_ids_must_exist(self):
        # req: 0bd87b
        files = {"BASE-CONFORMANCE.md": conformance("L1", extra="\nCapability `aa0a01`; also [fn:abcdef].\n")}
        _, _, err = self.check("L1", files)
        found = with_rule(err, "M12")
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("abcdef", found[0])


class InstructionTest(Base):
    def test_item_without_binding_fails_and_review_only_is_counted(self):
        # req: 8204df
        body = "\n## Rules\n\n1. Do X. `gate: review-only`\n2. Do Y.\n   - nested detail\n"
        repo = self.repo("L2", {"AGENTS.md": agents("L2", body)})
        _, _, err = run(["check"], repo, main=main)
        stdin = "".join(f"== SUMMARY {n}: 1 OK, 0 FAIL, 0 SKIP ==\n" for n in L2_SUMMARIES + ("brevity", "process"))
        _, out, _ = run(["verdict"], repo, stdin=stdin, main=main)
        self.assertEqual(len(with_rule(err, "25", "AGENTS.md:10")), 1, msg=err)
        self.assertIn("review-only instructions: 1", out)

    def test_unknown_gate_names_fail(self):
        # req: 8204df
        body = "\n- A `gate: G-TEST, trace`\n- B `gate: G-NOPE`\n- C `gate: clones`\n"
        _, _, err = self.check("L2", {"AGENTS.md": agents("L2", body)})
        found = with_rule(err, "25")
        self.assertEqual(len(found), 2, msg=err)
        self.assertEqual([("G-NOPE" in found[0]), ("clones" in found[1])], [True, True])

    def test_sections_limit_the_instructions(self):
        # req: 8204df
        body = "\n## Other\n\n- free item\n\n## Rules\n\n- bound `gate: G-SPEC`\n"
        cfg = json.dumps({**CFG, "process": {"sections": ["Rules"]}})
        _, _, all_sections = self.check("L2", {"AGENTS.md": agents("L2", body)})
        _, _, limited = self.check("L2", {"AGENTS.md": agents("L2", body), "instrumentum.json": cfg}, sub="s")
        self.assertEqual((len(with_rule(all_sections, "25")), len(with_rule(limited, "25"))), (1, 0), msg=all_sections + limited)


class CommitOrderTest(Base):
    def work(self, sub):
        repo = self.repo("L2", sub=sub)
        git(repo, "checkout", "-q", "-b", "work")
        return repo

    def test_code_without_earlier_test_fails(self):
        # req: ba66a1
        repo = self.work("a")
        self.branch_commit(repo, {"src/app.py": support._APP + "\n\n" + TAG}, "code")
        _, _, err = run(["check"], repo, main=main)
        found = with_rule(err, "26", "req aa0003")
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("observed none", found[0])

    def test_test_first_passes_and_same_commit_fails(self):
        # req: ba66a1
        first = self.work("b")
        self.branch_commit(first, {"tests/test_more.py": NEW_TEST}, "test")
        self.branch_commit(first, {"src/app.py": support._APP + "\n\n" + TAG}, "code")
        same = self.work("c")
        self.branch_commit(same, {"tests/test_more.py": NEW_TEST, "src/app.py": support._APP + "\n\n" + TAG}, "both")
        ok, bad = (run(["check"], r, main=main)[2] for r in (first, same))
        self.assertEqual(with_rule(ok, "26"), [], msg=ok)
        self.assertEqual(len(with_rule(bad, "26", "observed the same commit")), 1, msg=bad)


class RedundancyTest(Base):
    def test_structural_twins_fail(self):
        # req: 29572c
        _, out, err = self.check("L2", {"tests/test_app.py": TWIN_TESTS})
        found = with_rule(err, "§7.1")
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("tests/test_app.py:test_add ~ tests/test_app.py:test_add_again", found[0])
        self.assertGreaterEqual(summaries(out)["testing"][1], 1)

    def test_allowed_pair_passes_and_stale_pair_fails(self):
        # req: 29572c
        allowed = ALLOWED.format(pair="tests/test_app.py:test_add, tests/test_app.py:test_add_again")
        stale = ALLOWED.format(pair="tests/test_app.py:test_add, tests/test_app.py:test_report")
        _, _, ok = self.check("L2", {"tests/test_app.py": TWIN_TESTS, "BASE-CONFORMANCE.md": conformance("L2", allowed)})
        _, _, bad = self.check("L2", {"BASE-CONFORMANCE.md": conformance("L2", stale)}, sub="s")
        self.assertEqual(with_rule(ok, "§7.1"), [], msg=ok)
        self.assertEqual(len(with_rule(bad, "§7.1", "no longer redundant")), 1, msg=bad)

    def test_redundancy_debt_and_shell_twins(self):
        # req: 29572c
        debt = conformance("L2", debt="redundant tests/test_app.py:test_add~tests/test_app.py:test_add_again")
        _, _, held = self.check("L2", {"tests/test_app.py": TWIN_TESTS, "BASE-CONFORMANCE.md": debt})
        shell_cfg = json.dumps({**CFG, "tests": ["test/test-*.sh"], "testing": {"dialect": "shell-cases", "case_pattern": "^caso\\s"}})
        _, _, shell = self.check("L2", {"instrumentum.json": shell_cfg, "test/test-app.sh": SHELL_TWINS}, sub="sh")
        self.assertEqual(with_rule(held, "§7.1"), [], msg=held)
        self.assertEqual(len(with_rule(shell, "§7.1", "test/test-app.sh:one ~ test/test-app.sh:two")), 1, msg=shell)

    def test_identical_footprints_fail_at_l3(self):
        # req: 4e1734
        repo = self.repo("L3", {"tests/test_app.py": TWIN_TESTS}, git_repo=False)
        same = self.trace([("AppTest.test_add", ["src/app.py:8"]), ("AppTest.test_add_again", ["src/app.py:8"])])
        other = self.trace([("AppTest.test_add", ["src/app.py:8"]), ("AppTest.test_add_again", ["src/app.py:8", "src/app.py:14"])], "o")
        _, _, err_same = run(["runtime", "--trace", str(same)], repo, main=main)
        _, _, err_other = run(["runtime", "--trace", str(other)], repo, main=main)
        self.assertEqual(len(with_rule(err_same, "§7.1", "test_add ~ tests/test_app.py:test_add_again")), 1, msg=err_same)
        self.assertEqual(with_rule(err_other, "§7.1"), [], msg=err_other)

    def test_footprint_debt_holds_and_goes_stale(self):
        # req: 4e1734
        twins = [("AppTest.test_add", ["src/app.py:8"]), ("AppTest.test_add_again", ["src/app.py:8"])]
        debt = conformance("L3", debt="redundant-footprint tests/test_app.py:test_add~tests/test_app.py:test_add_again")
        repo = self.repo("L3", {"tests/test_app.py": TWIN_TESTS, "BASE-CONFORMANCE.md": debt}, git_repo=False)
        _, _, held = run(["runtime", "--trace", str(self.trace(twins))], repo, main=main)
        _, _, stale = run(["runtime", "--trace", str(self.trace(twins[:1], "o"))], repo, main=main)
        self.assertEqual(with_rule(held, "§7.1"), [], msg=held)
        self.assertEqual(len(with_rule(stale, "11", "redundant-footprint")), 1, msg=stale)

    def trace(self, cases, name="s"):
        path = self.tmp / f"{name}.jsonl"
        path.write_text("".join(json.dumps({"lines": ran, "test": "tests/test_app.py", "case": case}) + "\n"
                                for case, ran in cases), encoding="utf-8")
        return path


if __name__ == "__main__":
    unittest.main()
