"""CLI tests for the git-based gates of `check`: oracle protection (§7.3) and own releases (rule 23)."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import support
from support import make_repo, run, failures, summaries, write, git, commit_all
from instrumentum.cli import main

L1_CFG = {"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"]}


def lines_with(err, prefix, text=""):
    """Failure lines starting with `[FAIL] ` + prefix that contain text."""
    return [ln for ln in failures(err) if ln.startswith("[FAIL] " + prefix) and text in ln]


class Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def check(self, repo):
        return run(["check"], repo, main=main)


class OracleTest(Base):
    def work_commit(self, message):
        repo = make_repo(self.tmp, "L1")
        git(repo, "checkout", "-q", "-b", "work")
        path = repo / "tests/test_app.py"
        path.write_text(path.read_text() + "\n# touched\n", encoding="utf-8")
        commit_all(repo, message)
        return repo, git(repo, "rev-parse", "HEAD").strip()

    def test_commit_without_trailer_fails(self):
        # req: 0cda1c
        repo, sha = self.work_commit("change a test")
        rc, out, err = self.check(repo)
        found = lines_with(err, "[rule §7.3] ", sha[:10])
        self.assertEqual(rc, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("tests/test_app.py", found[0])
        self.assertGreaterEqual(summaries(out)["oracles"][1], 1)

    def test_commit_with_trailer_passes(self):
        # req: 0cda1c
        repo, _ = self.work_commit("change a test\n\nOracle-authorized-by: verifier")
        _, out, err = self.check(repo)
        self.assertEqual(lines_with(err, "[rule §7.3]"), [])
        self.assertEqual(summaries(out)["oracles"][1], 0)

    def test_uncommitted_change_fails(self):
        # req: 0cda1c
        repo = make_repo(self.tmp, "L1")
        write(repo, {"tests/test_app.py": "# rewritten\n"})
        _, out, err = self.check(repo)
        self.assertTrue(lines_with(err, "[rule §7.3] ", "tests/test_app.py"))
        self.assertGreaterEqual(summaries(out)["oracles"][1], 1)

    def test_missing_main_branch_fails(self):
        # req: 0cda1c
        repo = make_repo(self.tmp, "L1")
        git(repo, "branch", "-m", "main", "trunk")
        rc, _, err = self.check(repo)
        self.assertEqual(rc, 1)
        self.assertIn("[FAIL] [rule §7.3] git: expected a main branch to compare with", err)


def release_files(manifest_sha=None, manifest_text=None, withdrawn=None):
    """Files for an L1 project with its own releases configured; returns (files, sha of the artifact)."""
    app = support.valid_files("L1")["src/app.py"] + 'VERSION = "1.0.0"\n'
    sha = hashlib.sha256(app.encode()).hexdigest()[:12]
    releases = {
        "manifest": "releases-manifest.json", "artifact": "src/app.py", "version_file": "src/app.py",
        "version_pattern": 'VERSION = "(\\d+\\.\\d+\\.\\d+)"',
    }
    entry = {"version": "1.0.0", "tag": "v1.0.0", "sha256_12": manifest_sha or sha}
    if withdrawn is not None:
        entry["withdrawn"] = withdrawn
    manifest = manifest_text if manifest_text is not None else json.dumps({"releases": [entry]})
    files = {
        "instrumentum.json": json.dumps({**L1_CFG, "releases": releases}),
        "src/app.py": app,
        "releases-manifest.json": manifest,
    }
    return files, sha


class ReleasesTest(Base):
    def released(self, **kwargs):
        files, sha = release_files(**kwargs)
        repo = make_repo(self.tmp, "L1", files)
        git(repo, "tag", "-a", "v1.0.0", "-m", f"v1.0.0 sha256:{sha}")
        return repo

    def test_consistent_release_passes(self):
        # req: 3ef31f
        repo = self.released()
        _, out, err = self.check(repo)
        self.assertEqual(lines_with(err, "[rule 23]"), [])
        self.assertEqual(summaries(out)["releases"][1], 0)

    def test_tag_not_in_manifest_fails(self):
        # req: 3ef31f
        repo = self.released()
        git(repo, "tag", "-a", "v1.1.0", "-m", "v1.1.0 sha256:000000000000")
        rc, out, err = self.check(repo)
        self.assertEqual(rc, 1)
        self.assertEqual(len(lines_with(err, "[rule 23] ", "v1.1.0")), 1)
        self.assertGreaterEqual(summaries(out)["releases"][1], 1)

    def test_wrong_sha_in_manifest_fails(self):
        # req: 3ef31f
        repo = self.released(manifest_sha="111111111111")
        _, out, err = self.check(repo)
        self.assertTrue(lines_with(err, "[rule 23] "))
        self.assertGreaterEqual(summaries(out)["releases"][1], 1)

    def test_artifact_edited_after_tag_fails(self):
        # req: 3ef31f
        repo = self.released()
        path = repo / "src/app.py"
        path.write_text(path.read_text() + "\n# edited after the tag\n", encoding="utf-8")
        commit_all(repo, "edit the artifact without a new version")
        _, out, err = self.check(repo)
        self.assertTrue(lines_with(err, "[rule 23] "))
        self.assertGreaterEqual(summaries(out)["releases"][1], 1)

    def test_unreadable_manifest_fails(self):
        # req: 3ef31f
        repo = self.released(manifest_text="{not json")
        _, out, err = self.check(repo)
        self.assertTrue(lines_with(err, "[rule 23] "))
        self.assertGreaterEqual(summaries(out)["releases"][1], 1)


class WithdrawnTest(Base):
    def test_current_version_cannot_be_withdrawn(self):
        # req: 0a68e3
        files, sha = release_files(withdrawn=True)
        repo = make_repo(self.tmp, "L1", files)
        git(repo, "tag", "-a", "v1.0.0", "-m", f"v1.0.0 sha256:{sha}")
        rc, out, err = self.check(repo)
        self.assertEqual(rc, 1)
        self.assertEqual(len(lines_with(err, "[rule 23] ", "withdrawn")), 1, msg=err)

    def test_withdrawn_must_be_boolean(self):
        # req: 0a68e3
        files, _ = release_files(withdrawn="yes")
        repo = make_repo(self.tmp, "L1", files)
        rc, out, err = self.check(repo)
        self.assertEqual(rc, 1)
        self.assertEqual(len(lines_with(err, "[rule 23] ", "withdrawn")), 1, msg=err)


if __name__ == "__main__":
    unittest.main()
