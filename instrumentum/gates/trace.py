"""G-TRACE: capability tags, honest effects, granularity and test bindings (rules 1, 2, 4, 5a, 7, 8, 9)."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from instrumentum.adapters.python import compute_python_effects
from instrumentum.adapters.shell import compute_shell_effects
from instrumentum.graph import compute_project_derived
from instrumentum.model import EFFECTS, RE_TAG, Project, Tag
from instrumentum.report import Finding

IMPORTANCE = ("high", "medium", "low")
LIVE = ("active", "planned")


def _malformed(project: Project) -> list[Finding]:
    """Comment lines that mention a capability tag but do not match the tag grammar."""
    out = []
    for rel in project.sources():
        for n, line in enumerate(project.text(rel).splitlines(), 1):
            if "[fn:" in line and line.lstrip().startswith(("#", "//")) and not RE_TAG.match(line):
                out.append(Finding("1", f"{rel}:{n}", "a valid tag line (an ID, then object.verb: outcome)", "malformed", "fix the tag"))
    return out


def _tag_problems(tag: Tag, project: Project, ids: set[str]) -> list[Finding]:
    """Rule 1 findings of one tag: fields, verb, summary, vocabularies and distinct_from."""
    g = project.cfg["grammar"]
    loc = f"{tag.file}:{tag.line}"
    out = [Finding("1", loc, f"a valid tag ({p})", "invalid", "fix the tag") for p in tag.problems]
    if not tag.ov:
        out.append(Finding("1", loc, "a summary that starts with object.verb: outcome", tag.summary, "write the summary as object.verb: outcome"))
    elif tag.verb not in project.verbs():
        out.append(Finding("1", f"{loc} {tag.ov}", "a verb of the closed vocabulary", tag.verb, "use a declared verb"))
    if len(tag.summary) > g["summary_max"]:
        out.append(Finding("1", loc, f"a summary of at most {g['summary_max']} characters", str(len(tag.summary)), "shorten the summary"))
    if g["summary_forbid"] and re.search(g["summary_forbid"], tag.summary):
        out.append(Finding("1", loc, f"a summary that does not match {g['summary_forbid']}", tag.summary, "rewrite the summary"))
    if tag.importance and tag.importance not in IMPORTANCE:
        out.append(Finding("1", loc, "an importance of the vocabulary (high, medium, low)", tag.importance, "use a declared importance"))
    if tag.effects and tag.effects not in EFFECTS:
        out.append(Finding("1", loc, f"an effect of the vocabulary ({', '.join(EFFECTS)})", tag.effects, "use a declared effect"))
    for d in tag.distinct:
        if d not in ids or d == tag.id:
            out.append(Finding("1", loc, "a distinct_from ID that is another capability", d, "fix or remove the ID"))
    return out


def _duplicates(tags: list[Tag]) -> list[Finding]:
    """Rule 1/5a: repeated IDs and repeated object.verb."""
    out = []
    for i, n in sorted(Counter(t.id for t in tags).items()):
        if n > 1:
            out.append(Finding("1/5a", i, "unique ID and object.verb", f"{n} tags", "merge or rename", kind="duplicate", key=i))
    by_ov: dict[str, list[str]] = {}
    for t in tags:
        if t.ov:
            by_ov.setdefault(t.ov, []).append(t.id)
    for ov, ids in sorted(by_ov.items()):
        if len(ids) > 1:
            out.append(Finding("1/5a", ov, "unique ID and object.verb", f"{len(ids)} tags", "merge or rename",
                               kind="duplicate", key=",".join(sorted(ids))))
    return out


def _similar(tags: list[Tag], threshold: float) -> list[Finding]:
    """Rule 5a: pairs of summaries whose word sets (Jaccard) reach the threshold without mutual distinct_from."""
    words = [(t, set(re.findall(r"\w+", t.summary.lower()))) for t in tags]
    out = []
    for i, (a, wa) in enumerate(words):
        for b, wb in words[i + 1 :]:
            union = wa | wb
            score = len(wa & wb) / len(union) if union else 0.0
            if score >= threshold and not (b.id in a.distinct and a.id in b.distinct):
                out.append(Finding("5a", f"[{a.id}] and [{b.id}]", f"similarity < {threshold} or mutual distinct_from", f"{score:.2f}",
                                   "declare them distinct in both tags or merge them", kind="duplicate", key=",".join(sorted((a.id, b.id)))))
    return out


def _chain(project: Project, tags: list[Tag]) -> list[Finding]:
    """Rules 4, 8 and 9: overview listing, requirements cited by tags, requirements with tags and tests."""
    out = []
    overview = project.cfg["documents"]["overview"]
    listed = "\n".join(project.text(d) for d in overview)
    reqs = project.requirements()
    for t in tags:
        if t.importance == "high" and f"[fn:{t.id}]" not in listed:
            out.append(Finding("4", f"[fn:{t.id}]", f"listed in {', '.join(overview)}", "missing", "add it to the overview"))
        for r in t.requirements:
            if r not in reqs or reqs[r].status not in LIVE:
                out.append(Finding("8", f"{t.file}:{t.line} [{t.id}]", "an active or planned requirement", r, "fix it"))
    cited = {r for t in tags for r in t.requirements}
    tested = project.citations()
    for rid, req in sorted(reqs.items()):
        if req.status != "active" or req.method != "T":
            continue
        if rid not in cited:
            out.append(Finding("9", f"requirement {rid}", "a capability that cites it", "none", "implement or tag it"))
        if rid not in tested:
            out.append(Finding("9", f"requirement {rid}", "a test that cites it", "none", "write it"))
    return out


# [fn:5b4580] tags.verify: validates tag grammar, vocabularies, duplicates, overview listing and the requirement chain
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_trace.py · requirement: 4138e4
def check_tags(project: Project) -> list[Finding]:
    tags = project.tags()
    ids = {t.id for t in tags}
    out = _malformed(project)
    for t in tags:
        out += _tag_problems(t, project, ids)
    out += _duplicates(tags)
    threshold = project.cfg["rules"]["intent_similarity"]
    if isinstance(threshold, (int, float)) and not isinstance(threshold, bool):
        out += _similar(tags, threshold)
    return out + _chain(project, tags) + project.requirement_problems()


def _observed_effects(project: Project, rel: str, tags: list[Tag]) -> list[tuple[Tag, str]]:
    """(tag, observed effect) for the tags of one file whose language has effects checking enabled."""
    enabled = project.cfg["rules"]["effects"]
    lang = project.language(rel)
    if lang == "python" and enabled["python"]:
        computed = compute_python_effects(project.text(rel), [t.symbol for t in tags if t.symbol])
        return [(t, computed[t.symbol]) for t in tags if t.symbol in computed]
    if lang == "shell" and enabled["shell"]:
        lines = project.text(rel).splitlines()
        return [(t, compute_shell_effects("\n".join(lines[t.start - 1 : t.end]))) for t in tags]
    return []


# [fn:41c54f] effects.verify: verifies that each tag declares at least the effects its body performs
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_trace.py · requirement: 5e12bf
def check_effects(project: Project) -> list[Finding]:
    by_file: dict[str, list[Tag]] = {}
    for t in project.tags():
        by_file.setdefault(t.file, []).append(t)
    out = []
    for rel, tags in by_file.items():
        for t, observed in _observed_effects(project, rel, tags):
            if t.effects in EFFECTS and EFFECTS.index(observed) > EFFECTS.index(t.effects):
                out.append(Finding("1", f"[fn:{t.id}] {t.ov}", f"effects ≥ {observed}", t.effects, "declare the real effect"))
    return out


def _impure_private(project: Project, rel: str) -> set[str]:
    """Top-level private Python functions of `rel` whose observed effects are not none (rule 2, base granularity)."""
    if project.cfg["rules"]["granularity"] != "base" or project.language(rel) != "python":
        return set()
    names = [n for n, _s, _e, top in project.units(rel) if top and n.startswith("_")]
    return {n for n, eff in compute_python_effects(project.text(rel), names).items() if eff != "none"}


# [fn:24c9b9] granularity.verify: verifies that every unit of the declared granularity (public, or base: public and impure private) carries a capability tag
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_trace.py · requirement: 67771c,1673f5
def check_granularity(project: Project) -> list[Finding]:
    tagged = {(t.file, t.symbol) for t in project.tags() if t.symbol}
    out = []
    for rel in project.sources():
        lang = project.language(rel)
        lines = project.text(rel).splitlines()
        impure = _impure_private(project, rel)
        for name, start, _end, top in project.units(rel):
            private = name.startswith("_") and name not in impure
            if lang == "python" and (not top or private or lines[start - 1].lstrip().startswith("class ")):
                continue
            if (rel, name) not in tagged:
                out.append(Finding("2", f"{rel} {name}", "a capability tag", "none", "tag it or make it private (_name)" if lang == "python" else "tag it",
                                   kind="unit", key=f"{rel}:{name}"))
    return out


class _Reach:
    """Which capabilities each test file reaches: the units it names, closed over the derived `calls` edges."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self.calls: dict[str, list[str]] = {}
        for rec in compute_project_derived(project):
            if rec.get("k") == "edge" and rec.get("rel") == "calls":
                self.calls.setdefault(rec["from"].removeprefix("fn:"), []).append(rec["to"].removeprefix("fn:"))
        surface = set(project.cfg["grammar"]["public_surface"])
        self.by_symbol: dict[str, list[Tag]] = {}
        self.by_path: list[Tag] = []
        for t in project.tags():
            if t.symbol and t.file.endswith(".py"):
                self.by_symbol.setdefault(t.symbol, []).append(t)
            elif t.kind in surface:
                self.by_path.append(t)
        self.memo: dict[str, set[str]] = {}

    def _named(self, text: str) -> set[str]:
        words = set(re.findall(r"\w+", text))
        found = set()
        for sym in words & self.by_symbol.keys():
            s = re.escape(sym)
            for t in self.by_symbol[sym]:
                stem = re.escape(Path(t.file).stem)
                if re.search(rf"\b{stem}\.{s}\b", text) or re.search(rf"from\s+(?:[\w.]+\.)?{stem}\s+import\s+(?:\([^)]*|[^\n]*)\b{s}\b", text):
                    found.add(t.id)
        return found | {t.id for t in self.by_path if t.file in text}

    def reached(self, test: str) -> set[str]:
        if test not in self.memo:
            seen = self._named(self.project.text(test))
            stack = list(seen)
            while stack:
                for nxt in self.calls.get(stack.pop(), []):
                    if nxt not in seen:
                        seen.add(nxt)
                        stack.append(nxt)
            self.memo[test] = seen
        return self.memo[test]


def _mentions(project: Project, tag: Tag, test: str) -> bool:
    """Mention mode: the test file names the unit, ID, file name, stem or object.verb and cites one of the tag's requirements."""
    text = project.text(test)
    names = [tag.symbol, tag.id, Path(tag.file).name, Path(tag.file).stem, tag.ov]
    named = any(n and n in text for n in names)  # plain substring: a test that runs `tool_cli` names `tool`
    cited = project.citations()
    return named and any(test in cited.get(r, ()) for r in tag.requirements)


# [fn:c9dfbf] bindings.verify: verifies that each capability needing a test is bound to a test file that reaches it
#   type: governance · importance: high · effects: read · distinct_from: - · verification: tests/test_trace.py · requirement: 6a3885
def check_bindings(project: Project) -> list[Finding]:
    mode = project.cfg["rules"]["bindings"]
    needing = [t for t in project.tags() if t.importance in ("high", "medium") or t.effects in ("external", "irreversible")]
    reach = _Reach(project) if mode == "reach" and needing else None
    out = []
    for t in needing:
        obj, ver = f"[fn:{t.id}] {t.ov}", t.verification
        if ver in ("", "-") or not project.exists(ver):
            out.append(Finding("7", obj, "an existing test file in verification", ver or "-", "point verification to an existing test file"))
        elif reach is not None and t.id not in reach.reached(ver):
            out.append(Finding("7", obj, f"a test in {ver} that reaches it through calls", "not reached",
                               "write a test that calls it, or one that calls a unit that reaches it"))
        elif reach is None and not _mentions(project, t, ver):
            out.append(Finding("7", obj, f"a test in {ver} that names it and cites one of its requirements", "not reached",
                               "name the capability and cite its requirement in that test"))
    return out
