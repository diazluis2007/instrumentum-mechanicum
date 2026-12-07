"""spec-sync: with network, finds newer releases of the base and of instrumentum without writing to the tree (rule 23)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from instrumentum.model import Project

SPEC_FILE = "BASE-TECHNICAL-SPECIFICATION.md"
ARTIFACT = "instrumentum.pyz"
_SEMVER = re.compile(r"v?\d+\.\d+\.\d+")
_LOGGED = re.compile(r"(?m)^\|\s*`v(\d+\.\d+\.\d+)`\s*\|")
_ENV = {"GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "file:https:ssh:git"}


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.lstrip("v").split("."))


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=60, check=False,
                              env={**os.environ, **_ENV})
    except (subprocess.TimeoutExpired, OSError) as e:
        return subprocess.CompletedProcess(list(args), 124, "", f"{type(e).__name__}: {e}")


def _sha_at(tmp: Path, remote: str, tag: str, filename: str) -> str:
    """sha256 (12 hex) of FILENAME at the remote tag, or '' when the tag or the file cannot be read."""
    target = tmp / filename
    target.unlink(missing_ok=True)
    fetched = _git(tmp, "fetch", "-q", "--depth", "1", "--", remote, f"refs/tags/{tag}")
    if fetched.returncode or _git(tmp, "checkout", "-q", "FETCH_HEAD", "--", filename).returncode or not target.is_file():
        return ""
    return hashlib.sha256(target.read_bytes()).hexdigest()[:12]


def _sync_remote(remote: str, current: str, logged: set[str], filename: str, log_doc: str, prefix: str) -> tuple[int, list[str]]:
    """Lines for one remote: ignored tags and releases, new releases, or up to date. rc 1 new, 0 none, 2 unreadable."""
    if remote.startswith("-"):
        return 2, [f"{prefix}spec-sync: cannot read {remote}: not a repository address"]
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        tags = _git(tmp, "ls-remote", "--tags", "--refs", "--", remote)
        _git(tmp, "init", "-q")
        fetched = _git(tmp, "fetch", "-q", "--depth", "1", "--", remote, "HEAD")
        manifest = _git(tmp, "show", "FETCH_HEAD:releases-manifest.json")
        if tags.returncode or fetched.returncode or manifest.returncode:
            why = " ".join((tags.stderr or fetched.stderr or manifest.stderr).split()) or "unreadable"
            return 2, [f"{prefix}spec-sync: cannot read {remote}: {why[:160]}"]
        published = {x.rsplit("/", 1)[-1] for x in tags.stdout.splitlines()}
        try:
            data = json.loads(manifest.stdout)
            releases = [r for r in data["releases"] if isinstance(r, dict) and _SEMVER.fullmatch(str(r.get("version", "")))]
        except (json.JSONDecodeError, KeyError, TypeError):
            return 2, [f"{prefix}spec-sync: releases-manifest.json of {remote} is unreadable"]
        tag_of = {str(r["version"]): str(r.get("tag") or f"v{str(r['version']).lstrip('v')}") for r in releases}
        lines = [f"{prefix}spec-sync: ignored {t}: tag outside releases-manifest.json"
                 for t in sorted(published - set(tag_of.values())) if _SEMVER.fullmatch(t)]
        new = []
        for r in sorted(releases, key=lambda x: _version(str(x["version"]))):
            v = str(r["version"]).lstrip("v")
            tag = tag_of[str(r["version"])]
            if _version(v) <= _version(current) or v in logged:
                continue
            if r.get("withdrawn") is True:
                lines.append(f"{prefix}spec-sync: ignored v{v}: withdrawn in releases-manifest.json")
                continue
            if tag not in published:
                lines.append(f"{prefix}spec-sync: ignored v{v}: tag {tag} is not published")
                continue
            sha = _sha_at(tmp, remote, tag, filename)
            if sha != r.get("sha256_12"):
                lines.append(f"{prefix}spec-sync: ignored v{v}: sha256_12 {r.get('sha256_12')} in the manifest, {sha or 'none'} at the tag")
                continue
            new.append(f"{prefix}spec-sync: new release v{v} (sha256 {sha}): evaluate it with the 4 gates of §16.2 and log the decision in {log_doc}")
    if new:
        return 1, lines + new
    skipped = sum(_version(v) > _version(current) for v in logged)
    return 0, [*lines, f"{prefix}spec-sync: up to date with v{current} (newer releases already evaluated and logged: {skipped})"]


# [fn:d82b68] upstream.fetch: fetches, with network, the newer releases of the base and of instrumentum whose tag, manifest and sha256 agree, never a withdrawn one
#   type: governance · importance: medium · effects: external · distinct_from: - · verification: tests/test_evals_sync.py · requirement: 9b5d30,0a68e3
def spec_sync(project: Project) -> tuple[int, list[str]]:
    head = project.header()
    if not head:
        return 2, [f"spec-sync: line 1 of {project.doc('agents')} does not declare Mandatory-Base with Repo"]
    doc = project.doc("conformance")
    rc, lines = _sync_remote(head["repo"], head["ver"], set(_LOGGED.findall(project.text(doc))), SPEC_FILE, doc, "")
    tool = project.cfg["tool"]
    if tool and tool.get("repo"):
        version = tool.get("version", "")
        if not _SEMVER.fullmatch(version):
            return 2, [*lines, "instrumentum: spec-sync: tool.version must be X.Y.Z to look for newer releases"]
        rc2, more = _sync_remote(tool["repo"], version.lstrip("v"), set(), ARTIFACT, doc, "instrumentum: ")
        rc, lines = (2 if 2 in (rc, rc2) else max(rc, rc2)), lines + more
    return rc, lines
