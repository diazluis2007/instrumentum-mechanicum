"""Shared fixture helpers for the test suite (contains no tests)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "tester",
    "GIT_AUTHOR_EMAIL": "tester@example.invalid",
    "GIT_COMMITTER_NAME": "tester",
    "GIT_COMMITTER_EMAIL": "tester@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null",
}

# Fixtures declare base v1.1.0: the adopted copy with its version line set to 1.1.0 (test_base120 builds v1.2.0 ones).
SPEC_TEXT = re.sub(
    r"^> \*\*Version \d+\.\d+\.\d+", "> **Version 1.1.0",
    (ROOT / "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md").read_text(encoding="utf-8"), count=1, flags=re.M,
)
SPEC_SHA = hashlib.sha256(SPEC_TEXT.encode("utf-8")).hexdigest()[:12]


def run(argv: list[str], repo: Path | None = None, stdin: str = "", main=None) -> tuple[int, str, str]:
    """Run the CLI in-process (`main`, by default `instrumentum.cli.main`); return (exit code, stdout, stderr)."""
    if main is None:
        from instrumentum.cli import main

    full = ["--repo", str(repo), *argv] if repo is not None else list(argv)
    out, err = io.StringIO(), io.StringIO()
    old_stdin = sys.stdin
    sys.stdin = io.StringIO(stdin)
    rc = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                result = main(full)
                rc = result if isinstance(result, int) else 0
            except SystemExit as exc:
                code = exc.code
                rc = 0 if code is None else code if isinstance(code, int) else 2
    finally:
        sys.stdin = old_stdin
    return rc, out.getvalue(), err.getvalue()


def write(repo: Path, files: dict[str, str]) -> None:
    """Write relative paths under repo, creating parent directories."""
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def git(repo: Path, *args: str) -> str:
    """Run git in repo and return stdout."""
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        env=GIT_ENV, check=True, capture_output=True, text=True,
    )
    return proc.stdout


def commit_all(repo: Path, message: str) -> None:
    """Stage everything and commit."""
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def header(level: str = "L2", modules: str = "S") -> str:
    """Line 1 of AGENTS.md / BASE-CONFORMANCE.md."""
    return (
        "Mandatory-Base: v1.1.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | "
        f"Profile: Library / SDK / CLI | Modules: {modules} | Level: {level} | SHA256: {SPEC_SHA}"
    )


_APP = '''"""Sample application."""


# [fn:aa0a01] sum.compute: adds two integers
#   type: domain · importance: high · effects: none · distinct_from: - · verification: tests/test_app.py · requirement: aa0001
def add(a: int, b: int) -> int:
    return a + b


# [fn:aa0a02] sum.format: formats a sum as text
#   type: public_surface · importance: medium · effects: none · distinct_from: - · verification: tests/test_app.py · requirement: aa0002
def report(a: int, b: int) -> str:
    return f"{a} + {b} = {add(a, b)}"


if __name__ == "__main__":
    print(report(2, 3))
'''

_TEST_APP = '''import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import app  # noqa: E402


class AppTest(unittest.TestCase):
    def test_add(self):
        # req: aa0001
        self.assertEqual(app.add(2, 3), 5)

    def test_report(self):
        # req: aa0002
        self.assertEqual(app.report(2, 3), "2 + 3 = 5")
'''


def valid_files(level: str = "L2") -> dict[str, str]:
    """Files of a small project that passes every gate of `check` at level."""
    rows = "".join(f"| M{i} | sample | meets |\n" for i in range(1, 17))
    conformance = (
        header(level)
        + "\n\n# Conformance\n\n| # | How | Status |\n|---|---|---|\n"
        + rows
        + "\n## Shrinking debt (rule 11)\n\nNone.\n\n## Base release evaluation log\n\n"
        "| Version | Date | Decision | Reasoning |\n|---|---|---|---|\n"
        "| `v1.1.0` | 2026-12-07 | `ADOPTED` | sample |\n"
    )
    spec = SPEC_TEXT
    return {
        "instrumentum.json": '{"sources": ["src/*.py"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"]}',
        "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md": spec,
        "AGENTS.md": header(level) + "\n\n# AGENTS.md\n\nSample project.\n",
        "BASE-CONFORMANCE.md": conformance,
        "docs/REQUIREMENTS.md": (
            "# Requirements\n\n"
            "[req:aa0001] The system must add numbers · criterion: add(2, 3) == 5 · method: T · priority: high · status: active\n\n"
            "[req:aa0002] The system must format sums · criterion: report(2, 3) == '2 + 3 = 5' · method: T · priority: medium · status: active\n"
        ),
        "docs/ARCHITECTURE.md": (
            "# Architecture\n\n"
            "[fl:aa0f01] sum.report_flow: report(a, b) → text with the sum\n"
            "  trigger: report · spans: aa0a02 -> aa0a01 · output: text · verification: tests/test_app.py · requirement: aa0001,aa0002\n"
        ),
        "src/app.py": _APP,
        "tests/test_app.py": _TEST_APP,
        "README.md": "# Sample\n\nHigh-importance capabilities: [fn:aa0a01] sum.compute.\n",
        "CHANGELOG.md": (
            "# Changelog\n\n### App (src/)\n\n**Current state:** adds and formats sums.\n"
            "**Latest changes:**\n- 2026-12-07 · added: `aa0a01`, `aa0a02` (`aa0001`, `aa0002`).\n\n"
            "Retired elements: none.\n"
        ),
        ".gitignore": "__pycache__/\n*.pyc\n",
    }


def make_repo(tmp: Path, level: str = "L2", files: dict[str, str | None] | None = None,
              git_repo: bool = True) -> Path:
    """Create tmp/repo from valid_files(level) plus overrides (None deletes)."""
    repo = tmp / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    merged: dict[str, str | None] = dict(valid_files(level))
    merged.update(files or {})
    write(repo, {k: v for k, v in merged.items() if v is not None})
    if git_repo:
        git(repo, "init", "-q", "-b", "main")
        commit_all(repo, "initial")
    return repo


def failures(err: str) -> list[str]:
    """Lines of err that start with '[FAIL] '."""
    return [line for line in err.splitlines() if line.startswith("[FAIL] ")]


_SUMMARY = re.compile(r"^== SUMMARY (\S+): (\d+) OK, (\d+) FAIL, (\d+) SKIP ==$")


def summaries(out: str) -> dict[str, tuple[int, int, int]]:
    """Parse summary lines into {name: (ok, fail, skip)}."""
    result: dict[str, tuple[int, int, int]] = {}
    for line in out.splitlines():
        m = _SUMMARY.match(line.strip())
        if m:
            result[m.group(1)] = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
    return result
