"""G-FLOW: flows against the catalog, static callers and declared externals (rules 12, 13, 14, S4)."""

from __future__ import annotations

import json
import re
from collections import Counter

from instrumentum.adapters.python import list_python_names
from instrumentum.adapters.shell import list_shell_names
from instrumentum.model import Project
from instrumentum.report import Finding

LIVE = ("active", "planned")


def _flow_shape(project: Project) -> list[Finding]:
    """Rule 12: fields line and spans, span IDs, repeated flow IDs, flow requirements."""
    tag_ids = {t.id for t in project.tags()}
    reqs = project.requirements()
    counts = Counter(f.id for f in project.flows())
    seen: set[str] = set()
    out = []
    for f in project.flows():
        obj = f"[fl:{f.id}]"
        if not f.valid or not f.spans:
            out.append(Finding("12", obj, "a fields line with spans under the flow", "none", "declare its spans"))
        out += [Finding("12", f"{obj} {s}", "a capability of the catalog", "missing", "fix the span or tag the unit")
                for s in f.spans if s not in tag_ids]
        if f.id in seen and counts[f.id] > 1:
            out.append(Finding("12", obj, "a unique flow ID", f"{counts[f.id]} flows", "rename the flow"))
        if f.id in tag_ids:
            out.append(Finding("12", obj, "a flow ID different from every capability ID", f"equals [fn:{f.id}]", "rename the flow"))
        seen.add(f.id)
        out += [Finding("12", f"{obj} {r}", "an active or planned requirement", "missing or retired", "fix the flow")
                for r in f.requirements if r not in reqs or reqs[r].status not in LIVE]
    return out


def _no_flow(project: Project) -> list[Finding]:
    """Rule 13: capabilities outside public_surface that no flow spans."""
    surface = set(project.cfg["grammar"]["public_surface"])
    spanned = {s for f in project.flows() for s in f.spans}
    arch = project.doc("architecture")
    return [Finding("13", f"[fn:{t.id}] {t.ov}", f"a flow in {arch} that spans it", "none", "add it to the flow that reaches it",
                    kind="no-flow", key=t.id)
            for t in project.tags() if t.kind not in surface and t.id not in spanned]


def _flow_citations(project: Project) -> list[Finding]:
    """Rule 14: the verification file of each flow cites it."""
    kw = project.cfg["grammar"]["flow_citation"]
    if not kw:
        return []
    out = []
    for f in project.flows():
        text = project.text(f.verification) if f.verification and project.exists(f.verification) else None
        cited = text is not None and (
            f"[fl:{f.id}]" in text or re.search(rf"(?m)^\s*(?:#|//)\s*{re.escape(kw)}:\s*.*{f.id}", text)
        )
        if not cited:
            what = "a missing file" if text is None else "no citation"
            out.append(Finding("14", f"[fl:{f.id}]", f"a verification file that cites it ({kw}: {f.id} or [fl:{f.id}])", what,
                               "cite the flow in its verification file"))
    return out


# [fn:7614bf] flows.verify: verifies flows against the capability catalog, the requirements and their verification files
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_flows.py · requirement: 740ad9
def check_flows(project: Project) -> list[Finding]:
    return _flow_shape(project) + _no_flow(project) + _flow_citations(project)


def _name_index(project: Project) -> dict[str, list[tuple[str, int]]]:
    """Name → every (file, line) where a source file references it; each file is read once."""
    index: dict[str, list[tuple[str, int]]] = {}
    for rel in project.sources():
        lang = project.language(rel)
        if lang not in ("python", "shell"):
            continue
        names = list_python_names(project.text(rel)) if lang == "python" else list_shell_names(project.text(rel))
        for name, line in names:
            index.setdefault(name, []).append((rel, line))
    return index


# [fn:5e0a77] callers.verify: verifies that each function of the sources is referenced by production code outside its own definition
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_flows.py · requirement: 755ab7,afd573
def check_callers(project: Project) -> list[Finding]:
    index = _name_index(project)
    skip = set(project.cfg["hooks"])
    tagged_only = project.cfg["rules"]["callers"] == "tagged"
    tag_at = {(t.file, t.start): t.id for t in project.tags() if t.symbol}
    out = []
    for rel in project.sources():
        lang = project.language(rel)
        lines = project.text(rel).splitlines()
        for name, start, end, top in project.units(rel):
            if lang == "python" and (not top or lines[start - 1].lstrip().startswith("class ")):
                continue
            tag_id = tag_at.get((rel, start))
            if name in skip or (name.startswith("__") and name.endswith("__")) or (tagged_only and tag_id is None):
                continue
            if not any(f != rel or not start <= ln <= end for f, ln in index.get(name, ())):
                out.append(Finding("13", f"{rel} {name}", "a caller in the production sources", "none",
                                   "call it from production code or delete it", kind="no-caller", key=tag_id or f"{rel}:{name}"))
    return out


def _declared_externals(project: Project, heading: str) -> set[str]:
    """First backticked cell of each table row under the requirements heading."""
    out: set[str] = set()
    inside = False
    for line in project.text(project.doc("requirements")).splitlines():
        if line.startswith("#"):
            inside = line.strip() == heading.strip()
        elif inside and (m := re.match(r"^\|\s*`([^`]+)`", line)):
            out.add(m.group(1))
    return out


def _stored_externals(project: Project, stored: str) -> set[str]:
    """IDs (without the `ext:` prefix) of the external nodes of the stored graph; unreadable lines are skipped."""
    out: set[str] = set()
    for line in project.text(stored).splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict) and rec.get("type") == "external" and str(rec.get("id", "")).startswith("ext:"):
            out.add(rec["id"].removeprefix("ext:"))
    return out


# [fn:fd6108] externals.verify: verifies that the externals table and the external nodes of the stored graph match one to one
#   type: governance · importance: medium · effects: read · distinct_from: - · verification: tests/test_flows.py · requirement: 740ad9
def check_externals(project: Project) -> list[Finding]:
    cfg = project.cfg["rules"]["externals"]
    if not cfg:
        return []
    stored = project.cfg["graph"]["stored"]
    declared = _declared_externals(project, cfg["section"])
    nodes = _stored_externals(project, stored)
    out = [Finding("S4", f"dependency {i}", f"an ext:{i} node in {stored}", "missing", f"instrumentum graph add-node --id ext:{i} --type external")
           for i in sorted(declared - nodes)]
    out += [Finding("S4", f"ext:{i}", f"a row {i} in the externals table", "extra", "declare it or remove the node")
            for i in sorted(nodes - declared)]
    return out
