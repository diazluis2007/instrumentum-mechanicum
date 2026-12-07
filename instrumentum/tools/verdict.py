"""verdict: VERIFIED (Ln) only when every expected summary is present with zero failures and zero skips (§7.5)."""

from __future__ import annotations

import re
import sys

from instrumentum.model import Project

_SUMMARY = re.compile(r"^== SUMMARY (\S+): (\d+) OK, (\d+) FAIL, (\d+) SKIP ==")
_L1 = ("spec", "testing", "oracles", "hygiene", "releases", "tests", "lint", "secrets")
_L2 = _L1 + ("trace", "flows", "graph", "evals")


# [fn:b5dddf] verdict.emit: emits VERIFIED (Ln) only with every expected summary present and no failures or skips, else UNVERIFIED (Ln)
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_tools.py · requirement: 39dcf0
def emit_verdict(project: Project, text: str, expect: list[str]) -> int:
    level = project.level()
    expected = expect or list(_L2 if level in ("L2", "L3") else _L1) + list(project.cfg["verify"]["extra_summaries"])
    rows = [(m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)))
            for line in text.splitlines() if (m := _SUMMARY.match(line.strip()))]
    present = {r[0] for r in rows}
    rows += [(f"{n} (no summary: the gate did not finish)", 0, 1, 0) for n in expected if n not in present]
    for name, _, failed, skipped in rows:
        if failed or skipped:
            print(f"[FAIL] {name}: {failed} failures, {skipped} skips", file=sys.stderr)
    ok, failures, skips = (sum(r[i] for r in rows) for i in (1, 2, 3))
    print(f"summary: {ok} checks OK · {failures} failures · {skips} skips")
    green = bool(rows) and failures == 0 and skips == 0
    print(f"{'VERIFIED' if green else 'UNVERIFIED'} ({level})")
    return 0 if green else 1
