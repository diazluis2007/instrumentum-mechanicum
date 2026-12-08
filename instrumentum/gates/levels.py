"""The summaries each declared level expects (§0.8), shared by `verdict` and rule 25."""

from __future__ import annotations

from instrumentum.model import Project

L1 = ("spec", "testing", "oracles", "hygiene", "releases", "tests", "lint", "secrets")
L2 = L1 + ("trace", "flows", "graph", "evals")
L3 = L2 + ("clones", "runtime")


# [fn:1969b6] summaries.list: lists the summaries the verdict expects at the declared level and base version
#   type: governance · importance: medium · effects: read · distinct_from: - · verification: tests/test_base120.py · requirement: 982ac5,39dcf0
def expected_summaries(project: Project) -> list[str]:
    level = project.level()
    names = list({"L1": L1, "L2": L2}.get(level, L3))
    if project.v120():
        names += ["brevity"] + (["process"] if level in ("L2", "L3") else [])
    return names + list(project.cfg["verify"]["extra_summaries"])
