"""Brevity budget (§7.7, base v1.2.0): comments, docstrings and commit messages in the tree; PR descriptions and
agent reports through stdin."""

from __future__ import annotations

import ast
import io
import re
import tokenize

from instrumentum.gates.debt import verify_ratchet
from instrumentum.gates.oracles import _git
from instrumentum.model import RE_TAG, Project
from instrumentum.report import Finding, emit_summary

_FENCED = re.compile(r"(?ms)^\s*```.*?^\s*```[^\n]*$")
_TRAILER = re.compile(r"^[A-Za-z][\w-]*: \S")


def _python_comments(text: str) -> dict[int, tuple[str, bool]]:
    """Line → (comment text, whole line is a comment) by tokenize; empty on a tokenize error."""
    out: dict[int, tuple[str, bool]] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                out[tok.start[0]] = (tok.string.strip(), not tok.line[: tok.start[1]].strip())
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return {}
    return out


def _line_comments(text: str) -> dict[int, tuple[str, bool]]:
    return {n: (x.strip(), True) for n, x in enumerate(text.splitlines(), 1) if x.lstrip().startswith(("#", "//"))}


def _excluded(project: Project, lines: list[str]) -> set[int]:
    """Tag lines with their fields line, citation lines, a shebang and the comment block that opens the file."""
    cites = [project.citation()] + ([project.citation(project.cfg["grammar"]["flow_citation"])]
                                    if project.cfg["grammar"]["flow_citation"] else [])
    out = {n for n, x in enumerate(lines, 1) if any(c.match(x) for c in cites)}
    for n, x in enumerate(lines, 1):
        if RE_TAG.match(x):
            out |= {n, n + 1}
    first = 2 if lines and lines[0].startswith("#!") else 1
    out |= set(range(1, first))
    n = first
    while n <= len(lines) and lines[n - 1].lstrip().startswith(("#", "//")):
        out.add(n)
        n += 1
    return out


def _comment_findings(project: Project, rel: str) -> list[Finding]:
    text, cfg = project.text(rel), project.cfg["brevity"]
    lines = text.splitlines()
    comments = _python_comments(text) if project.language(rel) == "python" else _line_comments(text)
    skip = _excluded(project, lines)
    out, run = [], []
    for n in range(1, len(lines) + 2):
        body, whole = comments.get(n, ("", False))
        if n in comments and n not in skip and len(body) > cfg["comment_line"]:
            out.append(Finding("§7.7", f"{rel}:{n}", f"a comment ≤ {cfg['comment_line']} characters", str(len(body)),
                               "shorten it or move the detail to a document"))
        if whole and n not in skip:
            run.append(n)
            continue
        if len(run) > cfg["comment_block"]:
            out.append(Finding("§7.7", f"{rel}:{run[0]}", f"≤ {cfg['comment_block']} consecutive comment lines", str(len(run)),
                               "keep the comment short or move the detail to a document"))
        run = []
    return out


def _docstring_findings(project: Project, rel: str) -> list[Finding]:
    if project.language(rel) != "python":
        return []
    try:
        tree = ast.parse(project.text(rel))
    except SyntaxError:
        return []
    limit = project.cfg["brevity"]["docstring"]
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node)
            if doc is not None and len(doc) > limit:
                where = f"{rel}:{node.body[0].lineno} {getattr(node, 'name', 'module')}"
                out.append(Finding("§7.7", where, f"a docstring ≤ {limit} characters", str(len(doc)), "shorten it"))
    return out


def _commit_findings(project: Project) -> list[Finding]:
    if not (project.root / ".git").exists():
        return []
    rc, base, _ = _git(project.root, "merge-base", project.cfg["oracles"]["main"], "HEAD")
    if rc != 0:
        return []  # reported by the oracles gate
    cfg = project.cfg["brevity"]
    out = []
    for commit in _git(project.root, "rev-list", "--no-merges", f"{base.strip()}..HEAD")[1].split():
        subject, _, rest = _git(project.root, "log", "-1", "--format=%B", commit)[1].strip().partition("\n")
        paragraphs = rest.strip().split("\n\n")
        if paragraphs and all(_TRAILER.match(x) for x in paragraphs[-1].splitlines()):
            paragraphs = paragraphs[:-1]
        body = "\n\n".join(paragraphs).strip()
        if len(subject) > cfg["commit_subject"]:
            out.append(Finding("§7.7", f"commit {commit[:10]}", f"a subject ≤ {cfg['commit_subject']} characters", str(len(subject)),
                               "reword it on the branch before merging"))
        if len(body) > cfg["commit_body"]:
            out.append(Finding("§7.7", f"commit {commit[:10]}", f"a body ≤ {cfg['commit_body']} characters without trailers",
                               str(len(body)), "reword it on the branch before merging"))
    return out


# [fn:e65ab2] brevity.verify: comments, docstrings and branch commit messages stay within their length ceilings (§7.7)
#   type: governance · importance: high · effects: external · distinct_from: f8ebb3 · verification: tests/test_base120.py · requirement: 317b2a
def check_brevity(project: Project) -> list[Finding]:
    paths = project.cfg["brevity"]["paths"]
    files = project.glob(paths) if paths is not None else sorted(set(project.sources()) | set(project.test_files()))
    listed = {e.key for e in project.debt() if e.kind == "brevity" and e.count is not None}
    out, counts = [], {}
    for rel in files:
        found = _comment_findings(project, rel) + _docstring_findings(project, rel)
        counts[rel] = len(found)
        out += [] if rel in listed else found
    out += verify_ratchet(project, "brevity", "§7.7", {k: counts.get(k, 0) for k in listed}, 0, "brevity findings")
    return out + _commit_findings(project)


# [fn:f8ebb3] text-brevity.verify: a PR description or an agent report read on stdin stays within its ceiling outside fenced blocks (§7.7)
#   type: governance · importance: medium · effects: none · distinct_from: e65ab2 · verification: tests/test_base120.py · requirement: 37a45a
def verify_text_brevity(project: Project, channel: str, text: str) -> int:
    limit = project.cfg["brevity"][channel]
    size = len(_FENCED.sub("", text).strip())
    findings = [] if size <= limit else [Finding("§7.7", channel, f"≤ {limit} characters outside fenced blocks", str(size),
                                                 "shorten it and link the detail")]
    return emit_summary(f"brevity-{channel}", findings)
