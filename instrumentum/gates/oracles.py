"""G-ORACLE (§7.3, M6): tests, evals and requirements change only in commits authorized by the verifier."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from instrumentum.model import Project
from instrumentum.report import Finding

RE_GENERATED = re.compile(r"<!-- BEGIN (GENERADO|GENERATED) -->.*?<!-- END \1 -->", re.S)


def _git(root: Path, *args: str) -> tuple[int, str, str]:
    """Runs git in `root` (never taking optional locks); returns (rc, stdout, stderr)."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    try:
        p = subprocess.run(["git", "-c", "safe.directory=*", "-c", "core.quotepath=off", *args], cwd=root, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)
    return p.returncode, p.stdout, p.stderr


def _requirements_changed(before: str, after: str) -> bool:
    return RE_GENERATED.sub("", before) != RE_GENERATED.sub("", after)


def _commit_findings(project: Project, base: str) -> list[Finding]:
    cfg = project.cfg["oracles"]
    root, trailer = project.root, cfg["trailer"]
    authorized = re.compile(rf"(?m)^{re.escape(trailer)}:[ \t]*\S")
    requirements = project.doc("requirements") if cfg["requirements"] else None
    out: list[Finding] = []
    for commit in _git(root, "rev-list", f"{base}..HEAD")[1].split():
        if authorized.search(_git(root, "log", "-1", "--format=%B", commit)[1]):
            continue
        names = _git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "-m", "-z", commit)[1].split("\0")
        for name in dict.fromkeys(n for n in names if n):
            touched = name.startswith(tuple(cfg["protected"]))
            if not touched and name == requirements:
                touched = _requirements_changed(_git(root, "show", f"{commit}^:{name}")[1], _git(root, "show", f"{commit}:{name}")[1])
            if touched:
                out.append(Finding("§7.3", f"commit {commit[:10]} {name}", f"«{trailer}:» in the message", "no authorization",
                                   "ask the verifier for authorization"))
    return out


def _tree_paths(root: Path) -> list[str]:
    """Paths reported by `git status` (both sides of a rename), in order and without repeats."""
    entries = _git(root, "status", "--porcelain", "-z", "--untracked-files=all")[1].split("\0")
    paths: list[str] = []
    i = 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC" and i < len(entries):
            paths.append(entries[i])
            i += 1
    return list(dict.fromkeys(paths))


def _tree_findings(project: Project) -> list[Finding]:
    cfg = project.cfg["oracles"]
    requirements = project.doc("requirements") if cfg["requirements"] else None
    out: list[Finding] = []
    for path in _tree_paths(project.root):
        touched = path.startswith(tuple(cfg["protected"]))
        if not touched and path == requirements:
            now = (project.root / path).read_text(encoding="utf-8", errors="replace") if (project.root / path).is_file() else ""
            touched = _requirements_changed(_git(project.root, "show", f"HEAD:{path}")[1], now)
        if touched:
            out.append(Finding("§7.3", path, "unchanged oracles outside an authorized commit", "uncommitted change",
                               "commit it with authorization"))
    return out


# [fn:29bef4] oracles.verify: protected paths and requirements change only in commits that carry the verifier's authorization (§7.3)
#   type: governance · importance: high · effects: external · distinct_from: - · verification: tests/test_git_gates.py · requirement: 0cda1c
def check_oracles(project: Project) -> list[Finding]:
    if not (project.root / ".git").exists():
        return [Finding("§7.3", "git", "a git repository with commits", "none", "run git init and commit")]
    out: list[Finding] = []
    rc, base, err = _git(project.root, "merge-base", project.cfg["oracles"]["main"], "HEAD")
    if rc != 0:
        out.append(Finding("§7.3", "git", "a main branch to compare with", " ".join(err.split())[:80], "create the main branch"))
    else:
        out += _commit_findings(project, base.strip())
    return out + _tree_findings(project)
