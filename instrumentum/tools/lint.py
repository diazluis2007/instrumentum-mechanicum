"""lint: turns pinned ruff (concise) and shellcheck (gcc) output into failures, with the debt ratchet (§7.6)."""

from __future__ import annotations

import re
from collections import Counter

from instrumentum.gates.debt import verify_ratchet
from instrumentum.model import Project
from instrumentum.report import Finding, emit_summary

_RUFF = re.compile(r"^(?P<f>[^:\s]+):\d+:\d+: (?P<c>[A-Z]+\d+) ")
_SHELLCHECK = re.compile(r"^(?P<f>[^:\s]+):\d+:\d+: (?:error|warning|info|style|note): .* \[(?P<c>SC\d+)\]$")
_SUMMARY = re.compile(r"^(?:Found \d+ errors?\.|All checks passed!|\[\*\] .*fix.*|No fixes available.*)$")
_PREFIX = re.compile(r"^(?:\./|/w/)")


# [fn:d0e49c] lint.verify: fails for each ruff or shellcheck finding and each unreadable line, under the lint debt ratchet and disabled rules
#   type: governance · importance: high · effects: read · distinct_from: b9c6a7 · verification: tests/test_tools.py · requirement: 1d41b8
def verify_lint(project: Project, text: str) -> int:
    disabled = [e.key.split(":") for e in project.debt() if e.kind == "lint-disabled"]
    seen: Counter[str] = Counter()
    findings = []
    for line in (x.strip() for x in text.splitlines()):
        if not line or _SUMMARY.match(line):
            continue
        m = _SHELLCHECK.match(line) or _RUFF.match(line)
        if m is None:
            findings.append(Finding("§7.6", line[:120], "a ruff or shellcheck line", "unreadable", "check the lint invocation"))
            continue
        tool = "shellcheck" if m.group("c").startswith("SC") else "ruff"
        rel = _PREFIX.sub("", m.group("f"))
        if any(len(d) == 3 and d[0] == tool and rel.startswith(d[1]) and d[2] == m.group("c") for d in disabled):
            continue
        seen[f"{tool}:{rel}:{m.group('c')}"] += 1
    findings += verify_ratchet(project, "lint", "§7.6", dict(seen), 0, "findings")
    return emit_summary("lint", findings)
