"""verdict: VERIFIED (Ln) only when every expected summary is present with zero failures and zero skips (§7.5)."""

from __future__ import annotations

import re
import sys

from instrumentum import VERSION
from instrumentum.model import Project

_SUMMARY = re.compile(r"^== SUMMARY (\S+): (\d+) OK, (\d+) FAIL, (\d+) SKIP ==")
_L1 = ("spec", "testing", "oracles", "hygiene", "releases", "tests", "lint", "secrets")
_L2 = _L1 + ("trace", "flows", "graph", "evals")
_L3 = _L2 + ("clones", "runtime")
_NOT_PROVIDED = ("clones", "runtime")


def _expected(project: Project, expect: list[str]) -> list[str]:
    if expect:
        return expect
    by_level = {"L1": _L1, "L2": _L2}.get(project.level(), _L3)
    return list(by_level) + list(project.cfg["verify"]["extra_summaries"])


def _missing(name: str) -> str:
    if name in _NOT_PROVIDED:
        return f"{name} (no summary: not provided by instrumentum {VERSION}; add a project step that prints it, or declare L2)"
    return f"{name} (no summary: the gate did not finish)"


def _transparency(project: Project) -> str:
    """What the verdict leaves out (§7.5): the current debt count and the planned requirements."""
    planned = sorted(r for r, req in project.requirements().items() if req.status == "planned")
    return f"debt: {len(project.debt())} items · planned requirements: {len(planned)}" + (f" ({', '.join(planned)})" if planned else "")


# [fn:b5dddf] verdict.emit: emits VERIFIED (Ln) only with every expected summary of the level present and no failures or skips, else UNVERIFIED (Ln)
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_tools.py · requirement: 39dcf0,bc3870,36391d
def emit_verdict(project: Project, text: str, expect: list[str]) -> int:
    level = project.level()
    expected = _expected(project, expect)
    rows = [(m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)))
            for line in text.splitlines() if (m := _SUMMARY.match(line.strip()))]
    present = {r[0] for r in rows}
    rows += [(_missing(n), 0, 1, 0) for n in expected if n not in present]
    for name, _, failed, skipped in rows:
        if failed or skipped:
            print(f"[FAIL] {name}: {failed} failures, {skipped} skips", file=sys.stderr)
    ok, failures, skips = (sum(r[i] for r in rows) for i in (1, 2, 3))
    print(_transparency(project))
    print(f"summary: {ok} checks OK · {failures} failures · {skips} skips")
    green = bool(rows) and failures == 0 and skips == 0
    print(f"{'VERIFIED' if green else 'UNVERIFIED'} ({level})")
    return 0 if green else 1
