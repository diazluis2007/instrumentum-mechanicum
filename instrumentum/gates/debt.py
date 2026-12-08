"""Rule 11: the debt list hides the violations it names, fails on entries that no longer match, and only goes down."""

from __future__ import annotations

from instrumentum.model import Project
from instrumentum.report import Finding

PLAIN_OWNERS = {"unit": "trace", "duplicate": "trace", "no-flow": "flows", "no-caller": "flows", "failure": "hygiene",
                "no-assert": "testing", "loose": "hygiene", "reference": "hygiene", "redundant": "testing"}


def _stale(entry: str, observed: str) -> Finding:
    return Finding("11", entry, "a current violation for a debt item", observed, "remove it from the debt list or fix its count")


# [fn:a04471] debt.verify: hides the findings named by the debt list and reports the entries that match nothing (rule 11)
#   type: governance · importance: high · effects: none · distinct_from: 776bf2 · verification: tests/test_trace.py · requirement: 6f21a9
def apply_debt(project: Project, by_gate: dict[str, list[Finding]], skip: tuple[str, ...] = ()) -> dict[str, list[Finding]]:
    """Filters each gate's findings; stale plain entries are reported in the gate that owns their kind, when it ran.
    Kinds in `skip` belong to another order (at L3, `no-caller` is judged by `runtime`)."""
    entries = [e for e in project.debt() if e.kind in PLAIN_OWNERS and e.kind not in skip]
    used: set[int] = set()
    out: dict[str, list[Finding]] = {}
    for gate, findings in by_gate.items():
        kept = []
        for f in findings:
            hit = next((i for i, e in enumerate(entries) if _matches(e.kind, e.key, f)), None)
            if hit is None:
                kept.append(f)
            else:
                used.add(hit)
        out[gate] = kept
    for i, e in enumerate(entries):
        owner = PLAIN_OWNERS[e.kind]
        if i in used or (owner not in out and e.kind != "failure"):
            continue
        name = e.key if e.kind == "failure" else f"{e.kind} {e.key}"
        out.setdefault(owner if owner in out else next(iter(out), owner), []).append(_stale(name, "none (fixed or gone)"))
    return out


def _matches(kind: str, key: str, f: Finding) -> bool:
    if kind == "failure":
        return f.text().startswith(f"{key}:")
    return f.kind == kind and f.key == key


# [fn:776bf2] debt-ratchet.verify: compares counted observations with their ceiling and with the exact counts listed as debt (rule 11)
#   type: governance · importance: high · effects: none · distinct_from: a04471 · verification: tests/test_trace.py · requirement: 6f21a9,0ca988
def verify_ratchet(project: Project, kind: str, rule: str, observed: dict[str, int], ceiling: int, what: str) -> list[Finding]:
    """Above the ceiling without an entry fails with `rule`; with an entry, above its count fails with `rule`, and any
    other mismatch (or an observation back within the ceiling) fails with rule 11: the debt only goes down."""
    listed = {e.key: e.count for e in project.debt() if e.kind == kind and e.count is not None}
    out = []
    for key, n in sorted(observed.items()):
        if n > ceiling and key not in listed:
            out.append(Finding(rule, key, f"{what} ≤ {ceiling}", str(n), f"reduce it or, with the verifier's reason, list «{kind} {key}={n}» as debt"))
    for key, n in sorted(listed.items()):
        seen = observed.get(key, 0)
        if seen > n:
            out.append(Finding(rule, key, f"{what} ≤ {n} (the listed debt)", str(seen), "go back to the listed count: debt never grows"))
        elif seen != n or seen <= ceiling:
            out.append(_stale(f"{kind} {key}={n}", str(seen)))
    return out
