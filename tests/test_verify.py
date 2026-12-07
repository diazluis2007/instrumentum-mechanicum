"""Tests of the example L2 repository and of the verification scripts (reqs be7b3e, c84c23)."""
import json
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
                  "trace", "flows", "graph", "evals", "build"]
GREEN = "== SUMMARY {}: 1 OK, 0 FAIL, 0 SKIP ==\n"


def installed_version() -> str:
    """VERSION declared by the source tree."""
    text = (ROOT / "instrumentum" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'VERSION = "([^"]+)"', text).group(1)


def example_copy(tmp: Path) -> Path:
    """Copy of the example with one version scenario, committed on main."""
    repo = tmp / "example"
    shutil.copytree(EXAMPLE, repo, ignore=shutil.ignore_patterns("__pycache__"))
    scenario = repo / "evals" / "scenarios" / "version"
    write(scenario, {
        "steps.json": json.dumps([["version"]]),
        "expected.txt": f"$ instrumentum version\nrc 0\ninstrumentum {installed_version()}\n",
    })
    git(repo, "init", "-q", "-b", "main")
    commit_all(repo, "initial")
    return repo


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
        self.assertIn(verdict_line(result.stdout), ("VERIFIED (L2)", "UNVERIFIED (L2)"), msg=result.stdout)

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


if __name__ == "__main__":
    unittest.main()
