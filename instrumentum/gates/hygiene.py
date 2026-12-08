"""G-HYGIENE: living documents (M11, rule 3), clutter (§10.3), required documents (§10), conformance rows (§16),
expired feature flags (O6) and the pinned tool (S5)."""

from __future__ import annotations

import os
import re
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

from instrumentum.gates.oracles import _git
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


def _glob_regex(pattern: str) -> re.Pattern[str]:
    """A repository glob (`**` any depth, `*` and `?` within one path segment) as an anchored regex."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        else:
            out += {"*": "[^/]*", "?": "[^/]"}.get(pattern[i], re.escape(pattern[i]))
            i += 1
    return re.compile(out + r"\Z")


def _category_globs(project: Project) -> list[str]:
    """Declared categories plus the implicit ones: configured globs, documents and the files of other keys."""
    cfg = project.cfg
    docs = cfg["documents"]
    globs = [g for v in cfg["files"]["categories"].values() for g in v] + cfg["sources"] + cfg["tests"] + cfg["docs"]
    globs += [docs[k] for k in ("agents", "conformance", "spec", "requirements", "architecture", "changelog")]
    globs += docs["overview"] + docs["required"] + cfg["evals"]["invariants"] + [cfg["evals"]["scenarios"].rstrip("/") + "/**"]
    globs += [cfg["graph"]["stored"], "instrumentum.json", ".gitignore", ".gitattributes", "LICENSE*"]
    for key, fields in (("tool", ("path",)), ("flags", ("registry",)), ("releases", ("manifest", "artifact", "version_file"))):
        globs += [cfg[key][f] for f in fields if cfg[key] and cfg[key].get(f)]
    return globs + ([cfg["debt"]["file"]] if cfg["debt"]["file"] else [])


# [fn:f3d4d6] file-categories.verify: every tracked file belongs to a declared or implicit file category (M13, no loose code)
#   type: governance · importance: high · effects: external · distinct_from: 6cce23 · verification: tests/test_base120.py · requirement: cf3c56
def check_loose(project: Project) -> list[Finding]:
    if not (project.root / ".git").exists():
        return []
    patterns = [_glob_regex(g) for g in _category_globs(project)]
    tracked = [p for p in _git(project.root, "ls-files", "-z")[1].split("\0") if p]
    return [Finding("M13", rel, "a declared file category", "none", "add a glob to files.categories or delete the file",
                    kind="loose", key=rel) for rel in tracked if not any(p.match(rel) for p in patterns)]


_EXTENSIONS = "md|py|sh|bash|json|jsonl|txt|toml|yml|yaml|cfg|ini|js|ts|go|pyz|xml|lock|html|css|sql"
_CHAR = r"[^\s<>*?{}$|@:`]"
_PATH = re.compile(rf"^(?:\./)?(?:(?P<file>{_CHAR}+?\.(?:{_EXTENSIONS}))(?::\d+)?|(?P<dir>{_CHAR}*/{_CHAR}*))$")
_REF_ID = re.compile(rf"\[(?:req|fn|fl):({ID})\]|`({ID})`")


def _instruction_lines(project: Project, rel: str) -> list[tuple[int, str]]:
    fenced, out = False, []
    for n, line in enumerate(project.text(rel).splitlines()[1:], 2):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            out.append((n, line))
    return out


def _missing_path(project: Project, target: str, names: set[str]) -> bool:
    """Whether a cited path is missing: a bare file name exists when a tracked file has it; ignored paths exist."""
    if target.startswith(("/", "~")) or "://" in target or (project.root / target).exists():
        return False
    if "/" not in target:
        return target not in names
    return not (project.root / ".git").exists() or _git(project.root, "check-ignore", "-q", "--no-index", target)[0] != 0


# [fn:5bfb57] references.verify: the paths and IDs that the instruction documents cite exist (M12, no obsolete instruction)
#   type: governance · importance: high · effects: external · distinct_from: b3774a · verification: tests/test_base120.py · requirement: 0bd87b
def check_references(project: Project) -> list[Finding]:
    known = _known_ids(project, _split_changelog(project)[1])
    names = {p.rsplit("/", 1)[-1] for p in _git(project.root, "ls-files", "-z")[1].split("\0") if p}
    out = []
    for rel in dict.fromkeys((project.doc("agents"), project.doc("conformance"))):
        for n, line in _instruction_lines(project, rel):
            for token in re.findall(r"`([^`\n]+)`", line):
                m = _PATH.match(token.strip())
                path = (m.group("file") or m.group("dir")) if m else ""
                if m and m.group("dir") and not path.endswith("/") and not (project.root / path.split("/")[0]).is_dir():
                    path = ""  # `n/a`, `and/or`: a slash in a word, not a path
                if path and _missing_path(project, path, names):
                    out.append(Finding("M12", f"{rel}:{n} {path}", "an existing path or one ignored by git", "missing",
                                       "fix the instruction or restore the file", kind="reference", key=f"{rel}:{path}"))
            for found in _REF_ID.finditer(line):
                rid = found.group(1) or found.group(2)
                if rid not in known:
                    out.append(Finding("M12", f"{rel}:{n} {rid}", "a known requirement, capability, flow or retired ID", "unknown",
                                       "fix the instruction or the ID", kind="reference", key=f"{rel}:{rid}"))
    return out
