"""Failure lines and gate summaries shared by every order (docs/ARCHITECTURE.md, «Command-line contract»)."""

from __future__ import annotations

import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    """One failure of a gate. `kind`/`key` let the debt list (rule 11) hide it; `failure` entries match by text prefix."""

    rule: str
    obj: str
    expected: str
    observed: str
    action: str
    kind: str = "failure"
    key: str = ""

    def text(self) -> str:
        return f"[rule {self.rule}] {self.obj}: expected {self.expected}; observed {self.observed}; action: {self.action}"


# [fn:566a5e] summary.emit: prints a gate's failures on stderr and its summary line on stdout, and returns its exit code
#   type: report · importance: medium · effects: none · distinct_from: - · verification: tests/test_tools.py · requirement: 39dcf0
def emit_summary(name: str, findings: list[Finding], ok: int | None = None, skips: int = 0) -> int:
    for f in findings:
        print(f"[FAIL] {f.text()}", file=sys.stderr)
    passed = (0 if findings else 1) if ok is None else ok
    print(f"== SUMMARY {name}: {passed} OK, {len(findings)} FAIL, {skips} SKIP ==")
    return 1 if findings or skips else 0
