"""secrets: turns a gitleaks JSON report into failures naming rule, file and line, never the secret itself (§8)."""

from __future__ import annotations

import json
import re

from instrumentum.model import Project
from instrumentum.report import Finding, emit_summary

_PREFIX = re.compile(r"^(?:\./|/w/)")


# [fn:b9c6a7] secrets.verify: reports each gitleaks finding with its rule, file and line, never its value
#   type: governance · importance: high · effects: none · distinct_from: d0e49c · verification: tests/test_tools.py · requirement: 1e0a80
def verify_secrets(project: Project, text: str) -> int:
    try:
        hits = json.loads(text)
    except json.JSONDecodeError:
        hits = None
    if not isinstance(hits, list):
        return emit_summary("secrets", [Finding("§8", "gitleaks report", "a JSON list", "unreadable", "check the gitleaks invocation")])
    root = f"{project.root}/"
    findings = []
    for h in hits:
        item = h if isinstance(h, dict) else {}
        path = _PREFIX.sub("", str(item.get("File", "?")))
        path = path[len(root):] if path.startswith(root) else path
        findings.append(Finding("§8", f"secret {item.get('RuleID', '?')} in {path}:{item.get('StartLine', '?')}", "no secrets",
                                "a finding (value omitted)", "remove it from the repository and rotate it"))
    return emit_summary("secrets", findings)
