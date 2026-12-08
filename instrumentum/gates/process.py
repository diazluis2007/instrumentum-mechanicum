"""Process evidence (§4.6): rules 25 (instructions name their gate), 26 (criterion before code), 27 (impact trailer)."""

from __future__ import annotations

import re
from collections.abc import Callable

from instrumentum.config import ConfigError
from instrumentum.gates.oracles import _git
from instrumentum.gates.levels import expected_summaries
from instrumentum.graph import Usage, fetch_change_impact
from instrumentum.model import ID, Project, _split_fields
from instrumentum.report import Finding

GATES = {"G-SPEC": ("spec",), "G-TEST": ("testing", "oracles", "tests"), "G-LINT": ("lint", "brevity"),
         "G-HYGIENE": ("hygiene", "secrets"), "G-TRACE": ("trace",), "G-GRAPH": ("graph",), "G-EVAL": ("evals",),
         "G-CLONE": ("trace", "clones"), "G-FLOW": ("flows", "runtime"), "G-PROCESS": ("process",)}
_ITEM = re.compile(r"^(?:[-*]|\d+\.)\s+")
_BINDING = re.compile(r"`gate:\s*([^`]+)`")
_HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*$")
_IMPACT = re.compile(r"^Impact:\s*([0-9a-f]{12})\s*$", re.M)


def _items(project: Project) -> list[tuple[int, str]]:
    """(line, text) of the top-level list items of the instruction sections, outside fenced code blocks."""
    sections = project.cfg["process"]["sections"]
    inside, fenced, out = sections is None, False, []
    for n, line in enumerate(project.text(project.doc("agents")).splitlines()[1:], 2):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and (h := _HEADING.match(line)):
            inside = sections is None or h.group(1) in sections
        elif not fenced and inside and _ITEM.match(line):
            out.append((n, line))
    return out


# [fn:0dcd71] review-only.list: counts the agent instructions declared review-only (rule 25)
#   type: governance · importance: low · effects: read · distinct_from: b6bdf8 · verification: tests/test_base120.py · requirement: 8204df
def count_review_only(project: Project) -> int:
    return sum(1 for _, line in _items(project) if (m := _BINDING.search(line)) and m.group(1).strip() == "review-only")


# [fn:b6bdf8] instructions.verify: every agent instruction names a gate of the declared level or declares itself review-only (rule 25)
#   type: governance · importance: high · effects: read · distinct_from: 053131 · verification: tests/test_base120.py · requirement: 8204df
def check_instructions(project: Project) -> list[Finding]:
    doc, level = project.doc("agents"), project.level()
    summaries = set(expected_summaries(project))
    known = summaries | {g for g, names in GATES.items() if summaries & set(names)}
    out = []
    for n, line in _items(project):
        m = _BINDING.search(line)
        if not m:
            out.append(Finding("25", f"{doc}:{n}", "a gate binding (`gate: NAME` or `gate: review-only`)", "none",
                               "name the gate that checks it or declare it review-only"))
            continue
        names = [x.strip() for x in m.group(1).split(",") if x.strip()]
        for name in names if names != ["review-only"] else []:
            if name not in known:
                out.append(Finding("25", f"{doc}:{n} {name}", f"a gate of level {level} or review-only", "unknown",
                                   "bind it to an existing gate or update the instruction"))
    return out


def _cited(project: Project, rev: str, globs: list[str], word: str, pick: Callable[[str], list[str]]) -> set[str]:
    """Requirement IDs `pick` finds in the lines holding `word:` of the files of `globs` at `rev`."""
    if not globs:
        return set()
    text = _git(project.root, "grep", "-h", "-I", "-F", "-e", f"{word}:", rev, "--", *(f":(glob){g}" for g in globs))[1]
    return {r for line in text.splitlines() for r in pick(line)}


def _commit_lines(project: Project, commit: str) -> list[tuple[str, str]]:
    """(file, added line) of a commit against its first parent."""
    out, current = [], ""
    for line in _git(project.root, "show", "--format=", "--unified=0", "--no-color", "--no-renames", "--first-parent", commit)[1].splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("+") and current:
            out.append((current, line[1:]))
    return out


# [fn:053131] commit-order.verify: a requirement first cited by a tag on the branch is cited by a test in an earlier commit (rule 26)
#   type: governance · importance: high · effects: external · distinct_from: b6bdf8 · verification: tests/test_base120.py · requirement: ba66a1
def check_commit_order(project: Project) -> list[Finding]:
    if not (project.root / ".git").exists():
        return []
    rc, base, _ = _git(project.root, "merge-base", project.cfg["oracles"]["main"], "HEAD")
    if rc != 0:
        return []  # reported by the oracles gate
    base, field, cite = base.strip(), project.cfg["grammar"]["fields"]["requirement"], project.citation()

    def tag_reqs(line: str) -> list[str]:
        return re.findall(ID, _split_fields(line).get(field, "")) if "·" in line else []

    def test_reqs(line: str) -> list[str]:
        m = cite.match(line)
        return re.findall(ID, m.group(1)) if m else []

    test_globs = project.cfg["tests"] + list(project.cfg["evals"]["invariants"])
    tagged_before = _cited(project, base, project.cfg["sources"], field, tag_reqs)
    tested_before = _cited(project, base, test_globs, project.cfg["grammar"]["test_citation"], test_reqs)
    sources, tests = set(project.sources()), set(project.test_files()) | set(project.cfg["evals"]["invariants"])
    first_tag: dict[str, tuple[int, str]] = {}
    first_test: dict[str, int] = {}
    commits = _git(project.root, "rev-list", "--reverse", "--topo-order", "--no-merges", f"{base}..HEAD")[1].split()
    for i, commit in enumerate(commits):
        for rel, line in _commit_lines(project, commit):
            for r in tag_reqs(line) if rel in sources else []:
                first_tag.setdefault(r, (i, commit))
            for r in test_reqs(line) if rel in tests else []:
                first_test.setdefault(r, i)
    out = []
    for req, (i, commit) in sorted(first_tag.items()):
        j = first_test.get(req)
        if req in tagged_before or req in tested_before or (j is not None and j < i):
            continue
        seen = "none" if j is None else "the same commit" if j == i else "a later commit"
        out.append(Finding("26", f"req {req}", f"a test citing it committed before {commit[:10]}", seen,
                           "commit the test that cites the requirement first, red, then the code"))
    return out


# [fn:acd201] impact.verify: a commit that edits an existing capability or contract carries the Impact digest of its parent's graph (rule 27)
#   type: governance · importance: high · effects: external · distinct_from: 053131 · verification: tests/test_impact.py · requirement: 1c6b0d
def check_impact(project: Project) -> list[Finding]:
    if not project.base_at_least((1, 4, 0)) or project.level() not in ("L2", "L3") or not (project.root / ".git").exists():
        return []
    rc, base, _ = _git(project.root, "merge-base", project.cfg["oracles"]["main"], "HEAD")
    if rc != 0:
        return []  # reported by the oracles gate
    commits = _git(project.root, "rev-list", "--reverse", "--topo-order", "--no-merges", f"{base.strip()}..HEAD")[1].split()
    cap = project.cfg["process"]["impact_commits"]
    if len(commits) > cap:
        return [Finding("27", "branch", f"at most {cap} commits to check (process.impact_commits)", f"{len(commits)} commits",
                        "squash the branch or raise process.impact_commits")]
    out = []
    for commit in commits:
        short = commit[:10]
        try:
            ids, _, digest = fetch_change_impact(project.root, commit)
        except (Usage, ConfigError) as e:
            out.append(Finding("27", f"commit {short}", "an impact that can be computed", str(e)[:120], "fix the parent's graph or configuration"))
            continue
        if not ids:
            continue
        last = re.split(r"\n[ \t]*\n", _git(project.root, "log", "-1", "--format=%B", commit)[1].strip())[-1]
        found = _IMPACT.findall(last)
        if digest not in found:
            out.append(Finding("27", f"commit {short}", f"a last-paragraph line `Impact: HEX` from `graph impact --commit {short}` for {', '.join(ids)}",
                               f"Impact: {found[-1]}" if found else "none", f"run `graph impact --commit {short}`, review the dependents and add its `Impact:` line"))
    return out
