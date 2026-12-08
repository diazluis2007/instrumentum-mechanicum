"""Tests of the example L2 repository and of the verification scripts (reqs be7b3e, c84c23)."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import support
from instrumentum.cli import main
from support import ROOT, commit_all, git, run, write

EXAMPLE = ROOT / "evals" / "examples" / "minimal-l2"
FAKE_PODMAN = """#!/bin/sh
# Fake podman: `image exists` answers IMAGE_RC; `run` executes the command locally for the verification image.
if [ "$1" = image ]; then exit IMAGE_RC; fi
[ "$1" = run ] || exit 0
shift
# The nested test suite would run this test again (endless recursion): answer it with a green summary.
case "$*" in *" run-tests"*) echo "== SUMMARY tests: 1 OK, 0 FAIL, 0 SKIP =="; exit 0 ;; esac
# The traced test run would recurse the same way: answer the runtime gate with a green summary.
case "$*" in *" trace --out "*) echo "== SUMMARY runtime: 1 OK, 0 FAIL, 0 SKIP =="; exit 0 ;; esac
while [ "$#" -gt 0 ]; do
  case "$1" in
    *ruff@*) echo "All checks passed!"; exit 0 ;;
    *shellcheck@*) exit 0 ;;
    *gitleaks@*) echo "[]"; exit 0 ;;
    localhost/*) shift; exec "$@" ;;
  esac
  shift
done
exit 0
"""
HOST_PODMAN = """#!/bin/sh
# Fake podman for host steps: logs the argv of `run`; answers only the verdict, with a local instrumentum.
if [ "$1" = image ]; then exit 0; fi
[ "$1" = run ] || exit 0
echo "$*" >> "$PODMAN_LOG"
for a in "$@"; do prev="$last"; last="$a"; done
if [ "$prev" = -c ]; then sh -c "$last"; exit 0; fi
case "$*" in
  *verdict*) PYTHONPATH="$INSTRUMENTUM_ROOT" exec python3 -m instrumentum verdict --expect real,evals,inner ;;
esac
exit 0
"""
HOST_STEPS_LINE = "HOST_STEPS=(\"echo '== SUMMARY evals: 1 OK, 0 FAIL, 0 SKIP =='\" \"echo '== SUMMARY real: 1 OK, 0 FAIL, 0 SKIP =='\")"
CONTAINER_STEPS_LINE = "CONTAINER_STEPS=(\"echo '== SUMMARY inner: 1 OK, 0 FAIL, 0 SKIP =='\")"
EXPECTED_NAMES = ["spec", "testing", "oracles", "hygiene", "releases", "tests", "lint", "secrets",
                  "trace", "flows", "graph", "evals", "build", "example", "clones", "runtime"]
GREEN = "== SUMMARY {}: 1 OK, 0 FAIL, 0 SKIP ==\n"


def example_copy(tmp: Path) -> Path:
    """Copy of the example committed on main, with a stand-in for the tool its verify script copies in."""
    repo = tmp / "example"
    shutil.copytree(EXAMPLE, repo, ignore=shutil.ignore_patterns("__pycache__"))
    write(repo, {"tools/instrumentum.pyz": "stand-in\n"})
    git(repo, "init", "-q", "-b", "main")
    commit_all(repo, "initial")
    return repo


def without_assignments(text: str) -> tuple[list[str], list[str]]:
    """(names of the top-level variable assignments, every other line) of a verification script."""
    names, rest = [], []
    for line in text.splitlines():
        m = re.match(r"^([A-Z_]+)=", line)
        if m:
            names.append(m.group(1))
        else:
            rest.append(line)
    return names, rest


def commandments(text: str) -> list[tuple[str, str]]:
    """(row, title) of each commandment row of a conformance document."""
    return re.findall(r"^\| (M\d+) \| ([^|]+?) \|", text, re.MULTILINE)


def gate_outputs(repo: Path) -> tuple[str, str]:
    """Run every gate of L2 in-process; return (all stdout with the stubbed lint and secrets, all stderr)."""
    out, err = "", ""
    for argv in (["check"], ["run-tests"], ["evals"]):
        rc, o, e = run(argv, repo, main=main)
        out, err = out + o, err + e
    rc, o, e = run(["graph", "check"], repo, main=main)
    out += GREEN.format("graph") if rc == 0 else "== SUMMARY graph: 0 OK, 1 FAIL, 0 SKIP ==\n"
    err += o + e
    return out + GREEN.format("lint") + GREEN.format("secrets"), err


def fake_bin(tmp: Path, image_rc: int) -> dict:
    """Environment whose PATH starts with a directory holding the fake podman."""
    bindir = tmp / f"bin{image_rc}"
    bindir.mkdir()
    podman = bindir / "podman"
    podman.write_text(FAKE_PODMAN.replace("IMAGE_RC", str(image_rc)), encoding="utf-8")
    podman.chmod(0o755)
    return {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}"}


def run_script(script: str, env: dict) -> subprocess.CompletedProcess:
    """Run a verification script from the repository root."""
    return subprocess.run(["bash", script], cwd=ROOT, env=env, capture_output=True, text=True, check=False)


def host_steps_script(text: str) -> str:
    """Template text with HOST_STEPS and SKIP_GATES set (lines replaced by prefix)."""
    lines = []
    for line in text.splitlines():
        if line.startswith("CONTAINER_STEPS=()"):
            line = CONTAINER_STEPS_LINE
        elif line.startswith("HOST_STEPS=()"):
            line = HOST_STEPS_LINE
        elif line.startswith("SKIP_GATES=()"):
            line = "SKIP_GATES=(evals)"
        lines.append(line)
    return "\n".join(lines) + "\n"


def evals_calls(log: Path) -> list[str]:
    """Logged podman invocations that run the evals gate."""
    found = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if " evals" in line:
            found.append(line)
    return found


def verdict_line(out: str) -> str:
    """Last verdict line of out ('' if none)."""
    found = re.findall(r"^(?:UN)?VERIFIED \(L\d\)$", out, re.MULTILINE)
    return found[-1] if found else ""


def missing_names(out: str) -> list[str]:
    """Expected summary names that do not appear in out."""
    return [n for n in EXPECTED_NAMES if f"SUMMARY {n}:" not in out]


class VerifyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_example_reaches_verified(self):
        # req: be7b3e
        repo = example_copy(self.tmp)
        out, err = gate_outputs(repo)
        rc, verdict_out, verdict_err = run(["verdict"], repo, out, main=main)
        self.assertEqual((rc, verdict_line(verdict_out)), (0, "VERIFIED (L2)"), msg=err + verdict_err)
        self.assertEqual(support.summaries(out)["graph"], (1, 0, 0))

    def test_example_is_built_from_templates(self):
        # req: be7b3e
        example = without_assignments((EXAMPLE / "scripts/verify").read_text(encoding="utf-8"))
        template = without_assignments((ROOT / "templates/scripts/verify").read_text(encoding="utf-8"))
        self.assertEqual(example, template)
        spec = (ROOT / "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md").read_text(encoding="utf-8")
        titles = [(m, t.rstrip(".")) for m, t in re.findall(r"^\| \*\*(M\d+)\*\* \| \*\*([^*]+)\*\*", spec, re.MULTILINE)]
        for doc in (EXAMPLE / "BASE-CONFORMANCE.md", ROOT / "templates/BASE-CONFORMANCE.md"):
            self.assertEqual(commandments(doc.read_text(encoding="utf-8")), titles, msg=str(doc))

    def test_verify_script_with_images_missing(self):
        # req: c84c23
        result = run_script("scripts/verify", fake_bin(self.tmp, 1))
        self.assertEqual(result.returncode, 2)
        self.assertIn("scripts/verify --prepare", result.stderr)

    def test_verify_script_runs_every_gate(self):
        # req: c84c23
        # Slow on purpose (exceeds 500 ms): it builds twice and runs every gate through the fake podman.
        result = run_script("scripts/verify", fake_bin(self.tmp, 0))
        self.assertEqual(missing_names(result.stdout), [], msg=result.stdout + result.stderr)
        self.assertRegex(verdict_line(result.stdout), r"^(UN)?VERIFIED \(L[123]\)$", msg=result.stdout)

    def test_template_script_with_images_missing(self):
        # req: c84c23
        result = run_script("templates/scripts/verify", fake_bin(self.tmp, 1))
        self.assertEqual(result.returncode, 2)
        self.assertIn("scripts/verify --prepare", result.stderr)

    def test_template_project_steps_and_skipped_gate(self):
        # req: 4e7c09
        repo = self.tmp / "proj"
        (repo / "scripts").mkdir(parents=True)
        shutil.copy(EXAMPLE / "AGENTS.md", repo / "AGENTS.md")
        script = repo / "scripts" / "verify"
        script.write_text(host_steps_script((ROOT / "templates/scripts/verify").read_text(encoding="utf-8")),
                          encoding="utf-8")
        bindir, log = self.tmp / "bin", self.tmp / "podman.log"
        bindir.mkdir()
        log.write_text("", encoding="utf-8")
        (bindir / "podman").write_text(HOST_PODMAN, encoding="utf-8")
        (bindir / "podman").chmod(0o755)
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "PODMAN_LOG": str(log),
               "INSTRUMENTUM_ROOT": str(ROOT)}
        result = subprocess.run(["bash", "scripts/verify"], cwd=repo, env=env, capture_output=True, text=True,
                                check=False)
        self.assertEqual(evals_calls(log), [], msg=result.stdout + result.stderr)
        self.assertIn("SUMMARY real: 1 OK, 0 FAIL, 0 SKIP", result.stdout)
        self.assertIn("SUMMARY inner: 1 OK, 0 FAIL, 0 SKIP", result.stdout)
        self.assertEqual(verdict_line(result.stdout), "VERIFIED (L2)", msg=result.stdout + result.stderr)


class TemplateLevelThreeTest(unittest.TestCase):
    def test_template_runs_clones_at_l3(self):
        # req: 36391d
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo, bindir, log = Path(tmp.name) / "proj", Path(tmp.name) / "bin", Path(tmp.name) / "podman.log"
        (repo / "scripts").mkdir(parents=True)
        bindir.mkdir()
        log.write_text("", encoding="utf-8")
        agents = (EXAMPLE / "AGENTS.md").read_text(encoding="utf-8").replace("Level: L2", "Level: L3", 1)
        (repo / "AGENTS.md").write_text(agents, encoding="utf-8")
        shutil.copy(ROOT / "templates/scripts/verify", repo / "scripts/verify")
        (bindir / "podman").write_text(HOST_PODMAN, encoding="utf-8")
        (bindir / "podman").chmod(0o755)
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "PODMAN_LOG": str(log), "INSTRUMENTUM_ROOT": str(ROOT)}
        subprocess.run(["bash", "scripts/verify"], cwd=repo, env=env, capture_output=True, text=True, check=False)
        self.assertTrue(any(line.endswith(" clones") for line in log.read_text(encoding="utf-8").splitlines()),
                        msg=log.read_text(encoding="utf-8"))


class LevelThreeExampleTest(unittest.TestCase):
    def test_template_runs_the_runtime_gates_at_l3(self):
        # req: 33a316
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo, bindir, log = Path(tmp.name) / "proj", Path(tmp.name) / "bin", Path(tmp.name) / "podman.log"
        (repo / "scripts").mkdir(parents=True)
        bindir.mkdir()
        log.write_text("", encoding="utf-8")
        shutil.copy(EXAMPLE.parent / "minimal-l3/AGENTS.md", repo / "AGENTS.md")
        shutil.copy(ROOT / "templates/scripts/verify", repo / "scripts/verify")
        (bindir / "podman").write_text(HOST_PODMAN, encoding="utf-8")
        (bindir / "podman").chmod(0o755)
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "PODMAN_LOG": str(log), "INSTRUMENTUM_ROOT": str(ROOT)}
        subprocess.run(["bash", "scripts/verify"], cwd=repo, env=env, capture_output=True, text=True, check=False)
        calls = log.read_text(encoding="utf-8")
        self.assertIn(" trace --out ", calls)
        self.assertIn(" runtime --trace ", calls)

    def test_l3_example_is_built_from_templates(self):
        # req: 33a316
        l3 = EXAMPLE.parent / "minimal-l3"
        example = without_assignments((l3 / "scripts/verify").read_text(encoding="utf-8"))
        template = without_assignments((ROOT / "templates/scripts/verify").read_text(encoding="utf-8"))
        self.assertEqual(example, template)
        same = [re.sub(r"v\d+\.\d+\.\d+", "vX", h.rsplit("|", 1)[0]) for h in (support.header("L3"), (l3 / "AGENTS.md").read_text(encoding="utf-8").splitlines()[0])]
        self.assertEqual(same[0], same[1])


HOOK_PODMAN = """#!/bin/sh
# Fake podman for the pre-commit hook: logs its arguments and answers with HOOK_RC.
echo "$*" >> "$PODMAN_LOG"
exit "$HOOK_RC"
"""


class HookTest(unittest.TestCase):
    def run_hook(self, rc: int) -> tuple[subprocess.CompletedProcess, str]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        repo, bindir, log = base / "repo", base / "bin", base / "podman.log"
        repo.mkdir()
        bindir.mkdir()
        git(repo, "init", "-q", "-b", "main")
        (bindir / "podman").write_text(HOOK_PODMAN, encoding="utf-8")
        (bindir / "podman").chmod(0o755)
        env = {**support.GIT_ENV, "PATH": f"{bindir}:{os.environ['PATH']}", "PODMAN_LOG": str(log), "HOOK_RC": str(rc)}
        result = subprocess.run(["bash", str(ROOT / "templates/hooks/pre-commit")], cwd=repo, env=env,
                                capture_output=True, text=True, check=False)
        return result, log.read_text(encoding="utf-8") if log.exists() else ""

    def test_clean_staged_changes_pass(self):
        # req: b45324
        result, calls = self.run_hook(0)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("gitleaks@sha256:", calls)
        self.assertTrue(all(word in calls for word in ("--staged", "--redact", "--network none")), msg=calls)

    def test_finding_blocks_the_commit(self):
        # req: b45324
        result, _ = self.run_hook(1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("commit blocked", result.stderr)


if __name__ == "__main__":
    unittest.main()
