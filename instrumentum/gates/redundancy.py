"""Redundant test cases (§7.1, base v1.2.0): by normalized structure (L2) and by observed footprint (L3)."""

from __future__ import annotations

import ast
import re
from itertools import combinations

from instrumentum.model import Case, Project
from instrumentum.report import Finding
from instrumentum.tools.clones import _body, _jaccard, _python_tokens, _shingles

ALLOWED = "## Allowed redundant tests (§7.1)"
_QUOTED = re.compile(r"\"(?:[^\"\\$]|\\.)*\"|'[^']*'")
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
_SHELL_VAR = re.compile(r"\$\{[^}]*\}|\$[A-Za-z_]\w*|\$[0-9@*#?$!-]")
_TOKEN = re.compile(r"\w+|[^\w\s]")


def _python_bodies(text: str) -> dict[int, list[str]]:
    """Normalized tokens of every `test*` function, by its first line."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    return {n.lineno: _python_tokens(_body(n)) for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")}


def _shell_bodies(text: str, starts: list[int]) -> dict[int, list[str]]:
    """Tokens of each shell case without comments, with literals and variables replaced, by its first line."""
    lines = text.splitlines()
    out = {}
    for start, end in zip(starts, [*starts[1:], len(lines) + 1]):
        body = "\n".join(x for x in lines[start:end - 1] if not x.lstrip().startswith("#"))
        body = _SHELL_VAR.sub("V", _NUMBER.sub("0", _QUOTED.sub("S", body)))
        out[start] = _TOKEN.findall(body)
    return out


def _tokens(project: Project, rel: str, found: list[Case]) -> dict[int, list[str]]:
    if rel.endswith(".py"):
        return _python_bodies(project.text(rel))
    return _shell_bodies(project.text(rel), sorted(c.line for c in found))


def _groups(project: Project) -> list[list[str]]:
    """Case keys (`FILE:CASE`) that share a requirement and a layer."""
    cases, _ = project.cases()
    integration = set(project.glob(project.cfg["testing"]["integration"]))
    groups: dict[str, list[str]] = {}
    for rel, found in cases.items():
        layer = "integration:" if rel in integration else ""
        for case in found:
            for rid in dict.fromkeys(case.requirements):
                groups.setdefault(layer + rid, []).append(f"{rel}:{case.name}")
    return list(groups.values())


def _pairs(groups: list[list[str]]) -> set[tuple[str, str]]:
    return {tuple(sorted(p)) for g in groups for p in combinations(dict.fromkeys(g), 2)}  # type: ignore[misc]


def _allowed(project: Project) -> set[tuple[str, str]]:
    text = project.text(project.doc("conformance"))
    section = re.split(r"(?m)^#{1,6} ", text.partition(ALLOWED)[2], maxsplit=1)[0] if ALLOWED in text else ""
    out = set()
    for m in re.finditer(r"(?m)^- `([^`,]+),\s*([^`]+)`", section):
        out.add(tuple(sorted((m.group(1).strip(), m.group(2).strip()))))
    return out  # type: ignore[return-value]


def _findings(project: Project, redundant: dict[tuple[str, str], str], stale: bool, kind: str = "redundant") -> list[Finding]:
    """Redundant pairs the verifier did not allow and, with `stale`, allowed pairs that are no longer redundant."""
    allowed = _allowed(project)
    out = []
    for (a, b), observed in sorted(redundant.items()):
        if (a, b) not in allowed:
            out.append(Finding("§7.1", f"{a} ~ {b}", "test cases that verify different things", observed,
                               "merge them into one table case, delete one, or have the verifier allow the pair",
                               kind=kind, key=f"{a}~{b}"))
    for a, b in sorted(allowed - set(redundant) if stale else ()):
        out.append(Finding("§7.1", f"{a}, {b}", "a redundant pair for an allowed entry", "no longer redundant",
                           "remove the entry from the allowed redundant tests"))
    return out


# [fn:5405d1] redundant-cases.verify: test cases of one requirement and layer whose normalized bodies match are redundant (§7.1, L2)
#   type: governance · importance: high · effects: read · distinct_from: 2b94ae,6246c6 · verification: tests/test_base120.py · requirement: 29572c
def check_redundancy(project: Project) -> list[Finding]:
    cases, _ = project.cases()
    tokens = {f"{rel}:{c.name}": toks for rel, found in cases.items()
              for lines in [_tokens(project, rel, found)] for c in found if (toks := lines.get(c.line))}
    k, threshold = project.cfg["clones"]["shingle"], project.cfg["testing"]["redundancy"]
    redundant = {}
    for a, b in _pairs(_groups(project)):
        if a in tokens and b in tokens:
            s = _jaccard(_shingles(tokens[a], min(k, len(tokens[a]))), _shingles(tokens[b], min(k, len(tokens[b]))))
            if s >= threshold:
                redundant[(a, b)] = f"similarity {s:.2f}"
    return _findings(project, redundant, stale=True)


# [fn:6246c6] footprints.verify: test cases of one requirement and layer that ran the same source lines are redundant (§7.1, L3)
#   type: governance · importance: high · effects: read · distinct_from: 5405d1 · verification: tests/test_base120.py · requirement: 4e1734
def check_footprints(project: Project, seen: dict[str, set[str]]) -> list[Finding]:
    """`seen`: executed source lines per `TESTFILE:CASE`, as `trace` recorded them; owns its debt kind (rule 11)."""
    redundant = {(a, b): f"the same footprint of {len(seen[a])} source lines"
                 for a, b in _pairs(_groups(project)) if seen.get(a) and seen.get(a) == seen.get(b)}
    found = _findings(project, redundant, stale=False, kind="redundant-footprint")
    held = {e.key for e in project.debt() if e.kind == "redundant-footprint"}
    stale = [Finding("11", f"redundant-footprint {k}", "a current violation for a debt item", "none (fixed or gone)",
                     "remove it from the debt list") for k in sorted(held - {f.key for f in found})]
    return [f for f in found if f.key not in held] + stale
