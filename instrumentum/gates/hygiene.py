"""G-HYGIENE: living documents (M11, rule 3), clutter (§10.3), required documents (§10), conformance rows (§16),
expired feature flags (O6) and the pinned tool (S5)."""

from __future__ import annotations

import os
import re
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

from instrumentum.model import ID, RE_ID, Project
from instrumentum.report import Finding

RE_BACKTICK_ID = re.compile(rf"`({ID})`")
RE_FLAG = re.compile(r"^\s*(?:[-*]\s+)?\[flag:([^\]\s]+)\]\s*(.*)$")
FLAG_FIELDS = ("owner", "requirement", "removal", "expires")


def _split_changelog(project: Project) -> tuple[str, str]:
    """(current part, retired part): the text is cut at the start of the line holding the `changelog.retired` text."""
    text = project.text(project.doc("changelog"))
    at = text.find(project.cfg["changelog"]["retired"])
    if at < 0:
        return text, ""
    cut = text.rfind("\n", 0, at) + 1
    return text[:cut], text[cut:]


def _sections(current: str) -> list[tuple[str, list[str]]]:
    out: list[tuple[str, list[str]]] = []
    for line in current.splitlines():
        if line.startswith("### "):
            out.append((line[4:].strip(), []))
        elif out:
            out[-1][1].append(line)
    return out


def _external_ids(project: Project) -> set[str]:
    """First-column IDs of the externals table of the requirements document (when `rules.externals` is set)."""
    ext = project.cfg["rules"]["externals"]
    if not ext:
        return set()
    found: set[str] = set()
    inside = False
    for line in project.text(project.doc("requirements")).splitlines():
        if line.startswith("#"):
            inside = line.strip() == ext["section"].strip()
        elif inside and (m := re.match(rf"^\|\s*`?({ID})`?\s*\|", line)):
            found.add(m.group(1))
    return found


def _known_ids(project: Project, retired: str) -> set[str]:
    known = set(project.requirements()) | {t.id for t in project.tags()} | {f.id for f in project.flows()}
    known |= set(re.findall(rf"\b{ID}\b", retired))
    return known | _external_ids(project)


# [fn:b3774a] changelog.verify: each changelog element has a state and 1 to 3 changes, cites known IDs and keeps no hand-made catalog (M11, rule 3)
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_l1.py · requirement: 3cb694
def check_changelog(project: Project) -> list[Finding]:
    cfg, rel = project.cfg["changelog"], project.doc("changelog")
    current, retired = _split_changelog(project)
    out: list[Finding] = []
    for title, body in _sections(current):
        has_state = any(cfg["state"] in line for line in body)
        labels = [i for i, line in enumerate(body) if cfg["changes"] in line]
        changes = sum(1 for line in body[labels[0] + 1:] if line.startswith("- ")) if labels else 0
        if not has_state or not 1 <= changes <= 3:
            observed = f"{changes} changes" if has_state else f"no state label, {changes} changes"
            out.append(Finding("M11", f"{rel} «{title}»", "a current state and 1 to 3 changes", observed, "keep the 3 most recent"))
    known = _known_ids(project, retired)
    for cited in dict.fromkeys(RE_BACKTICK_ID.findall(current)):
        if cited not in known:
            out.append(Finding("3", f"{rel} `{cited}`", "an existing or tombstoned ID", "missing", "fix the citation or add the tombstone"))
    for regex in cfg["forbidden"]:
        try:
            hit = re.search(regex, current, re.M)
        except re.error:
            out.append(Finding("3", rel, "a valid changelog.forbidden regex", regex, "fix the configuration"))
            continue
        if hit:
            out.append(Finding("3", rel, "no hand-kept catalog", f"matches {regex}", "remove it"))
    return out


def _untracked(root: Path) -> list[str]:
    """Untracked, non-ignored files; empty when `root` is not a git repository."""
    if not (root / ".git").exists():
        return []
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    try:
        p = subprocess.run(["git", "-c", "safe.directory=*", "status", "--porcelain", "-z", "--untracked-files=all"], cwd=root,
                           env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if p.returncode != 0:
        return []
    return [e[3:] for e in p.stdout.split("\0") if e.startswith("?? ")]


# [fn:6cce23] clutter.verify: every file of the working tree is tracked or ignored (§10.3)
#   type: governance · importance: high · effects: external · distinct_from: - · verification: tests/test_l1.py · requirement: 3cb694
def check_clutter(project: Project) -> list[Finding]:
    return [Finding("§10.3", path, "a tracked or ignored file", "untracked", "git add or delete it") for path in _untracked(project.root)]


# [fn:74f970] documents.verify: every required document exists (§10)
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_l1.py · requirement: 3cb694
def check_documents(project: Project) -> list[Finding]:
    return [Finding("§10", rel, "the document exists", "missing", "create it")
            for rel in project.doc("required") if not project.exists(rel)]


# [fn:e737d8] conformance.verify: each conformance row appears once and carries a permitted status (§16)
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_l1.py · requirement: 3cb694
def check_conformance(project: Project) -> list[Finding]:
    cfg, rel = project.cfg["conformance"], project.doc("conformance")
    rows: dict[str, list[str]] = {key: [] for key in cfg["rows"]}
    for line in project.text(rel).splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        key = cells[0].replace("*", "").replace("`", "").strip()
        if key in rows:
            rows[key].append(cells[-1])
    out: list[Finding] = []
    for key, cells in rows.items():
        if len(cells) != 1:
            out.append(Finding("§16", f"{rel} {key}", "one row", f"{len(cells)} rows", "add it or remove the repeated one"))
        for cell in cells:
            if not cell.lower().replace("*", "").strip().startswith(tuple(cfg["states"])):
                out.append(Finding("§16", f"{rel} {key}", f"a status in {', '.join(cfg['states'])}", cell or "empty", "fix it"))
    return out


def _today(out: list[Finding]) -> date:
    raw = os.environ.get("INSTRUMENTUM_TODAY")
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            out.append(Finding("O6", "INSTRUMENTUM_TODAY", "a YYYY-MM-DD date", raw, "fix the variable"))
    return datetime.now(timezone.utc).date()


def _flag_fields(rest: str) -> dict[str, str]:
    fields = {}
    for part in rest.split(" · "):
        name, sep, value = part.partition(":")
        if sep:
            fields[name.strip()] = value.strip()
    return fields


def _flag_findings(project: Project, name: str, fields: dict[str, str], today: date) -> list[Finding]:
    obj = f"flag {name}"
    missing = [f for f in FLAG_FIELDS if not fields.get(f)]
    out: list[Finding] = []
    if missing:
        out.append(Finding("O6", obj, "owner, requirement, removal and expires", f"missing {', '.join(missing)}", "complete the registry line"))
    requirements = project.requirements()
    for rid in RE_ID.findall(fields.get("requirement", "")):
        status = requirements[rid].status if rid in requirements else "missing"
        if status not in ("active", "planned"):
            out.append(Finding("O6", obj, "an active or planned requirement", f"{rid} is {status}", "cite a live requirement"))
    if fields.get("expires"):
        try:
            expires = date.fromisoformat(fields["expires"])
        except ValueError:
            out.append(Finding("O6", obj, "an expiry date YYYY-MM-DD", fields["expires"], "write a valid date"))
        else:
            if expires < today:
                out.append(Finding("O6", obj, f"an expiry date not before {today}", fields["expires"], "remove the flag or extend it with a reason"))
    return out


# [fn:5360bc] flags.verify: feature flags are registered, complete, tied to a live requirement, unexpired and not used unregistered (O6)
#   type: governance · importance: medium · effects: read · distinct_from: - · verification: tests/test_l1.py · requirement: 3ebf26
def check_flags(project: Project) -> list[Finding]:
    cfg = project.cfg["flags"]
    if not cfg:
        return []
    registry = cfg["registry"]
    if not project.exists(registry):
        return [Finding("O6", registry, "the flag registry", "missing", "create it")]
    out: list[Finding] = []
    today = _today(out)
    registered: set[str] = set()
    for line in project.text(registry).splitlines():
        if (m := RE_FLAG.match(line)):
            registered.add(m.group(1))
            out += _flag_findings(project, m.group(1), _flag_fields(m.group(2)), today)
    if cfg.get("usage"):
        usage = re.compile(cfg["usage"])
        seen: dict[str, str] = {}
        for rel in project.sources():
            for m in usage.finditer(project.text(rel)):
                seen.setdefault(m.group(1), rel)
        out += [Finding("O6", f"flag {name}", "a line of the flag registry", f"used in {rel} but not registered", "register it")
                for name, rel in seen.items() if name not in registered]
    return out


# [fn:52581e] tool-pin.verify: the pinned copy of instrumentum has the published sha256 (S5)
#   type: governance · importance: medium · effects: read · distinct_from: - · verification: tests/test_l1.py · requirement: c37db9
def check_tool(project: Project) -> list[Finding]:
    tool = project.cfg["tool"]
    if not tool or not tool.get("path") or not tool.get("sha256_12"):
        return []
    actual = project.sha12(tool["path"])
    if not actual:
        return [Finding("S5", tool["path"], "the pinned copy of instrumentum", "missing", "copy the published artifact")]
    if actual != tool["sha256_12"]:
        return [Finding("S5", tool["path"], f"sha256 {tool['sha256_12']} (first 12 hex)", actual, "copy the published artifact or fix the pin")]
    return []
