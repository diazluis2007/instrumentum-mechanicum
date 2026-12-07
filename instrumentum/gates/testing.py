"""G-TEST (§7.1): static bounds on the testing effort: cases per requirement, per file, complexity and data tables."""

from __future__ import annotations

from instrumentum.gates.debt import verify_ratchet
from instrumentum.model import Project
from instrumentum.report import Finding


# [fn:2b94ae] testing-effort.verify: test cases per requirement and layer, per file, case complexity and table rows stay within their ceilings (§7.1)
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_l1.py · requirement: 0ca988,dc5a17,331777
def check_testing(project: Project) -> list[Finding]:
    limits = project.cfg["testing"]
    cases, tables = project.cases()
    integration = set(project.glob(limits["integration"]))
    out: list[Finding] = []
    per_requirement: dict[str, int] = {}
    per_file: dict[str, int] = {}
    complexity: dict[str, int] = {}
    for rel, found in cases.items():
        if not found:
            out.append(Finding("§7", rel, "at least one test case", "0", "add test cases or delete the file"))
            continue
        if not any(c.requirements for c in found):
            per_file[rel] = len(found)
        layer = "integration:" if rel in integration else ""
        for case in found:
            for rid in set(case.requirements):
                per_requirement[layer + rid] = per_requirement.get(layer + rid, 0) + 1
            complexity[f"{rel}:{case.name}"] = case.ccn
            if case.asserts == 0:
                out.append(Finding("§7", f"{rel}:{case.name}", "> 0 assertions", "0", "assert the behaviour it tests",
                                   kind="no-assert", key=f"{rel}:{case.name}"))
    rows = {f"{rel}:{k}": n for rel, counts in tables.items() for k, n in enumerate(counts, 1)}
    out += verify_ratchet(project, "cases-requirement", "§7", per_requirement, limits["max_cases"], "test cases per requirement")
    out += verify_ratchet(project, "cases-file", "§7", per_file, limits["max_cases"], "test cases in a file without citations")
    out += verify_ratchet(project, "ccn", "§7-ccn", complexity, limits["max_ccn"], "complexity of a test case")
    out += verify_ratchet(project, "table", "§7-table", rows, limits["max_rows"], "rows of a data table")
    return out
