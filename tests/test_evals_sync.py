"""CLI tests for evals and spec-sync."""
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from instrumentum.cli import main
from support import ROOT, commit_all, failures, git, make_repo, run, summaries, valid_files, write

REAL_URL = "https://github.com/diazluis2007/lex-mechanicum.git"


def current_version() -> str:
    """VERSION of the source tree, read by regex."""
    text = (ROOT / "instrumentum/__init__.py").read_text(encoding="utf-8")
    return re.search(r'VERSION\s*=\s*"([^"]+)"', text).group(1)


def scenario(expected: str) -> dict:
    """Files of one scenario `s1` running `version`."""
    return {
        "evals/scenarios/s1/steps.json": json.dumps([["version"]]),
        "evals/scenarios/s1/expected.txt": expected,
    }


class EvalsTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def test_scenario_matches_transcript(self):
        # req: ab18fe
        expected = f"$ instrumentum version\nrc 0\ninstrumentum {current_version()}\n"
        repo = make_repo(self.tmp, files=scenario(expected), git_repo=False)
        rc, out, err = run(["evals"], repo, main=main)
        self.assertEqual((rc, summaries(out)["evals"]), (0, (1, 0, 0)))
        self.assertIn("== SUMMARY evals: 1 OK, 0 FAIL, 0 SKIP ==", out)

    def test_project_command_runs_from_root(self):
        # req: ab18fe
        config = json.loads(valid_files()["instrumentum.json"])
        config["evals"] = {"command": ["sh", "prog.sh"], "invariants": [], "scenarios": "evals/scenarios"}
        files = {
            "instrumentum.json": json.dumps(config),
            "prog.sh": 'echo "args: $*"\n',
            "evals/scenarios/hello/steps.json": json.dumps([["hi", "there"]]),
            "evals/scenarios/hello/expected.txt": "$ instrumentum hi there\nrc 0\nargs: hi there\n",
        }
        repo = make_repo(self.tmp, files=files, git_repo=False)
        rc, out, err = run(["evals"], repo, main=main)
        self.assertEqual((rc, summaries(out)["evals"]), (0, (1, 0, 0)), msg=err)
        self.assertIn("== SUMMARY evals: 1 OK, 0 FAIL, 0 SKIP ==", out)

    def test_scenario_difference_names_line(self):
        # req: ab18fe
        expected = "$ instrumentum version\nrc 0\ninstrumentum 99.99.99\n"
        repo = make_repo(self.tmp, files=scenario(expected), git_repo=False)
        rc, out, err = run(["evals"], repo, main=main)
        self.assertEqual((rc, summaries(out)["evals"][1]), (1, 1))
        self.assertIn("[FAIL] [rule 21] evals s1 line 3", err)

    def test_invariant_violation_fails(self):
        # req: ab18fe
        files = {"evals/invariants.py": 'def invariant_bad():\n    return ["boom"]\n'}
        repo = make_repo(self.tmp, files=files, git_repo=False)
        rc, out, err = run(["evals"], repo, main=main)
        self.assertEqual((rc, summaries(out)["evals"][1]), (1, 1))
        self.assertIn("boom", err)
        self.assertIn("[FAIL] [rule 21] ", err)

    def test_nothing_to_run_fails(self):
        # req: ab18fe
        repo = make_repo(self.tmp, git_repo=False)
        rc, out, err = run(["evals"], repo, main=main)
        self.assertEqual(rc, 1)
        self.assertGreaterEqual(summaries(out)["evals"][1], 1)
        self.assertTrue(failures(err)[0].startswith("[FAIL] [rule 21] "))


def make_remote(tmp: Path, sha: str | None = None, extra_tags: tuple = (), withdrawn: bool = False) -> Path:
    """Local git 'remote' with spec v1.2.0 listed in its manifest (withdrawn if asked); extra_tags are unlisted tags."""
    remote = tmp / "remote"
    spec = (ROOT / "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md").read_text(encoding="utf-8") + "\nv1.2.0 changes\n"
    digest = hashlib.sha256(spec.encode("utf-8")).hexdigest()[:12]
    manifest = {"schema_version": "1.0", "latest_version": "1.2.0", "releases": [
        {"version": "1.2.0", "tag": "v1.2.0", "released_at": "2027-01-01", "breaking": False,
         "sha256_12": sha or digest, "migration_notes": "none", **({"withdrawn": True} if withdrawn else {})}]}
    remote.mkdir()
    git(remote, "init", "-q", "-b", "main")
    write(remote, {"BASE-TECHNICAL-SPECIFICATION.md": spec, "releases-manifest.json": json.dumps(manifest)})
    commit_all(remote, "release")
    git(remote, "tag", "-a", "v1.2.0", "-m", f"v1.2.0 sha256:{digest}")
    for tag in extra_tags:
        git(remote, "tag", "-a", tag, "-m", tag)
    return remote


def pointed_at(remote: Path | str, logged: bool = False) -> dict:
    """File overrides that point the fixture's line 1 at the remote."""
    files = valid_files()
    agents = files["AGENTS.md"].replace(REAL_URL, str(remote))
    conf = files["BASE-CONFORMANCE.md"].replace(REAL_URL, str(remote))
    if logged:
        conf += "| `v1.2.0` | 2027-01-02 | `ADOPTED` | sample |\n"
    return {"AGENTS.md": agents, "BASE-CONFORMANCE.md": conf}


class SpecSyncTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def test_new_release_reported(self):
        # req: 9b5d30
        remote = make_remote(self.tmp)
        repo = make_repo(self.tmp, files=pointed_at(remote), git_repo=False)
        rc, out, err = run(["spec-sync"], repo, main=main)
        self.assertEqual(rc, 1)
        self.assertIn("v1.2.0", out)

    def test_logged_release_is_up_to_date(self):
        # req: 9b5d30
        remote = make_remote(self.tmp)
        repo = make_repo(self.tmp, files=pointed_at(remote, logged=True), git_repo=False)
        rc, out, err = run(["spec-sync"], repo, main=main)
        self.assertEqual(rc, 0)

    def test_tag_outside_manifest_is_ignored(self):
        # req: 9b5d30
        remote = make_remote(self.tmp, extra_tags=("v1.3.0",))
        repo = make_repo(self.tmp, files=pointed_at(remote, logged=True), git_repo=False)
        rc, out, err = run(["spec-sync"], repo, main=main)
        self.assertEqual(rc, 0)
        self.assertIn("v1.3.0", out)
        self.assertIn("ignored", out.lower())

    def test_wrong_digest_is_not_a_release(self):
        # req: 9b5d30
        remote = make_remote(self.tmp, sha="000000000000")
        repo = make_repo(self.tmp, files=pointed_at(remote), git_repo=False)
        rc, out, err = run(["spec-sync"], repo, main=main)
        self.assertEqual(rc, 0)

    def test_withdrawn_release_is_not_new(self):
        # req: 0a68e3
        remote = make_remote(self.tmp, withdrawn=True)
        repo = make_repo(self.tmp, files=pointed_at(remote), git_repo=False)
        rc, out, err = run(["spec-sync"], repo, main=main)
        self.assertEqual(rc, 0, msg=out + err)
        self.assertIn("ignored v1.2.0: withdrawn", out)
        self.assertNotIn("new release", out)

    def test_unreadable_remote_is_rc_2(self):
        # req: 9b5d30
        repo = make_repo(self.tmp, files=pointed_at(self.tmp / "missing-remote"), git_repo=False)
        rc, out, err = run(["spec-sync"], repo, main=main)
        self.assertEqual(rc, 2)


EXTRA_ARGUMENTS = [["check", "--fast"], ["evals", "x"], ["lint", "x"], ["secrets", "x"], ["catalog", "x"], ["id", "x"],
                   ["version", "x"], ["spec-sync", "--force"], ["clones", "x"]]


def usage_outcomes(repo: Path, calls: list[list[str]]) -> list[tuple[int, str, bool]]:
    """(rc, stdout, stderr names the unexpected argument) of each call."""
    outcomes = []
    for argv in calls:
        rc, out, err = run(argv, repo, main=main)
        outcomes.append((rc, out, "instrumentum: unexpected argument" in err))
    return outcomes


class ArgumentsTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def test_spec_sync_check_is_the_base_name(self):
        # req: e62a42
        remote = make_remote(self.tmp)
        repo = make_repo(self.tmp, files=pointed_at(remote), git_repo=False)
        plain = run(["spec-sync"], repo, main=main)
        checked = run(["spec-sync", "--check"], repo, main=main)
        self.assertEqual(checked, plain)
        self.assertEqual(checked[0], 1)

    def test_unexpected_arguments_are_usage_errors(self):
        # req: e62a42
        repo = make_repo(self.tmp, git_repo=False)
        self.assertEqual(usage_outcomes(repo, EXTRA_ARGUMENTS), [(2, "", True)] * len(EXTRA_ARGUMENTS))


if __name__ == "__main__":
    unittest.main()
