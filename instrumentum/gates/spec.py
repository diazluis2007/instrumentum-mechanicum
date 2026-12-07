"""G-SPEC (rule 22): the adopted base is intact, checked offline against the copy kept in the repository."""

from __future__ import annotations

import re

from instrumentum.model import Project
from instrumentum.report import Finding

MODULES = ("S", "I", "A", "O", "D", "T")
RE_VERSION = re.compile(r"(?m)^> \*\*Version (\d+\.\d+\.\d+)\b")


def _first_line(project: Project, rel: str) -> str:
    return (project.text(rel).splitlines() or [""])[0]


# [fn:47d792] spec-copy.verify: header, conformance line, sha256, version, profile and modules of the adopted base match its copy (rule 22)
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_l1.py · requirement: 05f2c7
def check_spec(project: Project) -> list[Finding]:
    agents, conformance, spec = project.doc("agents"), project.doc("conformance"), project.doc("spec")
    header = project.header()
    if not header:
        return [Finding("22", f"{agents}:1", "a complete Mandatory-Base line", "missing or malformed", "write it on line 1")]
    out: list[Finding] = []
    if _first_line(project, conformance) != _first_line(project, agents):
        out.append(Finding("22", f"{conformance}:1", f"the same line 1 as {agents}", "a different line",
                           f"copy line 1 of {agents}"))
    actual = project.sha12(spec)
    if actual != header["sha"]:
        out.append(Finding("22", spec, f"sha256 {header['sha']} (first 12 hex)", actual or "missing file",
                           "restore the copy of the base or update the header"))
    text = project.text(spec)
    found = RE_VERSION.search(text)
    if not found or found.group(1) != header["ver"]:
        out.append(Finding("22", spec, f"version {header['ver']} in the text of the copy", found.group(1) if found else "none",
                           "restore the copy of the base or update the header"))
    profile = header["profile"].strip()
    if f"| **{profile}** |" not in text:
        out.append(Finding("22", agents, f"a profile of the §13 table of the copy, not «{profile}»", "unknown profile",
                           "write the profile name as the table gives it"))
    for module in (m.strip() for m in header["mod"].split(",")):
        if module not in MODULES:
            out.append(Finding("22", agents, f"modules among {', '.join(MODULES)}", module or "empty", "fix the Modules field"))
    return out
