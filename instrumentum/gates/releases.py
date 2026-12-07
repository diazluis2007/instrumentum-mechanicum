"""R23 applied to the project's own artifact: local tags, the releases manifest and the artifact at each tag."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

from instrumentum.model import Project
from instrumentum.report import Finding

MANIFEST = "releases-manifest.json"
RE_TAG_NAME = re.compile(r"^v\d+\.\d+\.\d+$")


def _git(root: Path, *args: str, binary: bool = False) -> tuple[int, str | bytes, str]:
    """Runs git in `root`; returns (rc, stdout, stderr text). With `binary`, stdout is bytes."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    try:
        p = subprocess.run(["git", "-c", "safe.directory=*", *args], cwd=root, env=env, capture_output=True, text=not binary,
                           timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, b"" if binary else "", str(e)
    err = p.stderr.decode("utf-8", "replace") if binary else p.stderr
    return p.returncode, p.stdout, err


def _sha12(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def _read_manifest(project: Project, rel: str) -> dict[str, dict] | None:
    """Manifest entries by tag, or None when the manifest is unreadable."""
    if not project.exists(rel):
        return None
    try:
        data = json.loads(project.text(rel))
    except json.JSONDecodeError:
        return None
    entries = data.get("releases") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get("tag"), str) for e in entries):
        return None
    return {e["tag"]: e for e in entries}


def _extract(archive: bytes, dest: Path) -> None:
    """Extracts regular files and directories of a tar into `dest`; anything else or any unsafe name is skipped."""
    with tarfile.open(fileobj=io.BytesIO(archive)) as tf:
        for member in tf.getmembers():
            parts = Path(member.name).parts
            if not member.isfile() or Path(member.name).is_absolute() or ".." in parts:
                continue
            handle = tf.extractfile(member)
            if handle is None:
                continue
            target = dest.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(handle.read())
            target.chmod(0o755 if member.mode & 0o111 else 0o644)


def _build(project: Project, argv: list[str], src: Path, out_dir: Path) -> bytes | str:
    """Runs the build command; returns the bytes of its output file or the reason it failed."""
    out_file = out_dir / "artifact"
    cmd = [a.replace("{src}", str(src)).replace("{out}", str(out_file)) for a in argv]
    try:
        p = subprocess.run(cmd, cwd=project.root, capture_output=True, text=True, timeout=300, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"the build did not run ({type(e).__name__})"
    if p.returncode != 0 or not out_file.is_file():
        return f"the build ended with rc {p.returncode} and {'an' if out_file.is_file() else 'no'} output file"
    return out_file.read_bytes()


def _artifact_at_tag(project: Project, cfg: dict, tag: str) -> bytes | str | None:
    """Bytes of the artifact at `tag` (file or build), a failure reason, or None when nothing is configured."""
    if cfg.get("artifact"):
        rc, data, _ = _git(project.root, "show", f"{tag}:{cfg['artifact']}", binary=True)
        return data if rc == 0 and isinstance(data, bytes) else f"no {cfg['artifact']} at the tag"
    if cfg.get("build"):
        rc, archive, _ = _git(project.root, "archive", "--format=tar", tag, binary=True)
        if rc != 0 or not isinstance(archive, bytes):
            return "git archive failed"
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "src").mkdir()
            (Path(tmp) / "out").mkdir()
            _extract(archive, Path(tmp) / "src")
            return _build(project, cfg["build"], Path(tmp) / "src", Path(tmp) / "out")
    return None


def _artifact_now(project: Project, cfg: dict) -> bytes | str | None:
    if cfg.get("artifact"):
        return project.root.joinpath(cfg["artifact"]).read_bytes() if project.exists(cfg["artifact"]) else f"no {cfg['artifact']}"
    if cfg.get("build"):
        with tempfile.TemporaryDirectory() as tmp:
            return _build(project, cfg["build"], project.root, Path(tmp))
    return None


def _tag_findings(project: Project, cfg: dict, manifest: dict[str, dict]) -> list[Finding]:
    if not (project.root / ".git").exists():
        return []
    tags = _git(project.root, "tag", "--list")[1]
    out: list[Finding] = []
    for tag in (t for t in str(tags).split() if RE_TAG_NAME.match(t)):
        if tag not in manifest:
            out.append(Finding("23", tag, f"a release listed in {cfg.get('manifest', MANIFEST)}", "missing", "add its entry or delete the local tag"))
            continue
        built = _artifact_at_tag(project, cfg, tag)
        if isinstance(built, str):
            out.append(Finding("23", tag, "the artifact of the release", built, "fix the artifact or the build command"))
        elif built is not None and _sha12(built) != manifest[tag].get("sha256_12"):
            out.append(Finding("23", tag, f"artifact sha256_12 {manifest[tag].get('sha256_12')}", _sha12(built),
                               "correct the manifest entry: a published tag never moves"))
    return out


def _withdrawn_findings(cfg: dict, manifest: dict[str, dict]) -> list[Finding]:
    """`withdrawn`, when present, is a boolean (a withdrawn release keeps its tag: a published tag never moves)."""
    name = cfg.get("manifest", MANIFEST)
    return [Finding("23", f"{name} {tag}", "withdrawn as true or false", repr(e["withdrawn"])[:40], "write a boolean")
            for tag, e in manifest.items() if "withdrawn" in e and not isinstance(e["withdrawn"], bool)]


def _version_findings(project: Project, cfg: dict, manifest: dict[str, dict]) -> list[Finding]:
    rel, pattern = cfg.get("version_file"), cfg.get("version_pattern")
    if not rel or not pattern:
        return []
    try:
        found = re.search(pattern, project.text(rel), re.M)
    except re.error:
        found = None
    if not found:
        return [Finding("23", rel, f"a version matching {pattern}", "none", "fix version_file or version_pattern")]
    version = found.group(1)
    listed = manifest.get(f"v{version}")
    if listed is None:
        return []
    obj = f"{rel} version {version}"
    if listed.get("withdrawn") is True:
        return [Finding("23", obj, "a current version that is not withdrawn", "withdrawn in the manifest", "bump the version")]
    built = _artifact_now(project, cfg)
    if isinstance(built, str):
        return [Finding("23", obj, "the artifact of the working tree", built, "fix the artifact or the build command")]
    if built is not None and _sha12(built) != listed.get("sha256_12"):
        return [Finding("23", obj, f"artifact sha256_12 {listed.get('sha256_12')}", _sha12(built), "bump the version or fix the manifest entry")]
    return []


# [fn:9680c5] releases.verify: local tags, the artifact at each tag and the current version agree with the releases manifest (rule 23)
#   type: governance · importance: high · effects: external · distinct_from: - · verification: tests/test_git_gates.py · requirement: 3ef31f,0a68e3
def check_releases(project: Project) -> list[Finding]:
    cfg = project.cfg["releases"]
    if cfg is None:
        return []
    manifest = _read_manifest(project, cfg.get("manifest", MANIFEST))
    if manifest is None:
        return [Finding("23", cfg.get("manifest", MANIFEST), "JSON with releases[].tag", "unreadable", "fix it")]
    return _tag_findings(project, cfg, manifest) + _withdrawn_findings(cfg, manifest) + _version_findings(project, cfg, manifest)
