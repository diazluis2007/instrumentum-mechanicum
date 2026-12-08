"""The project as the gates see it: documents, tags, requirements, flows, tests and debt, parsed with the configured
grammar (docs/ARCHITECTURE.md, «Configuration», «Tags», «Debt»). Files are read once per run; nothing is cached between runs.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from instrumentum.adapters.python import list_python_cases, list_python_units
from instrumentum.adapters.shell import list_shell_cases, list_shell_units
from instrumentum.config import read_config
from instrumentum.report import Finding

ID = r"[0-9a-f]{6}"
RE_ID = re.compile(ID)
RE_HEADER = re.compile(
    r"^Mandatory-Base: v(?P<ver>\d+\.\d+\.\d+) \| Repo: (?P<repo>\S+) \| Profile: (?P<profile>[^|]+?) \| "
    r"Modules: (?P<mod>[A-Z, ]+?)(?: \| Level: (?P<level>L[123]))? \| SHA256: (?P<sha>[0-9a-f]{12})$"
)
RE_TAG = re.compile(rf"^\s*(?:#|//)\s*\[fn:({ID})\]\s+(\S.*?)\s*$")
RE_OV = re.compile(r"^(?P<ov>[a-z][a-z0-9_-]*\.(?P<verb>[a-z][a-z0-9_-]*(?::[a-z][a-z0-9_-]*)?)):\s*\S")
RE_DEF = re.compile(
    r"^\s*(?:async\s+)?def\s+(\w+)|^\s*class\s+(\w+)|^([A-Za-z_][\w-]*)\s*\(\)\s*\{|^\s*function\s+([A-Za-z_][\w-]*)"
    r"|^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)|^func\s+(?:\([^)]*\)\s*)?(\w+)"
)
RE_FLOW = re.compile(rf"^\[fl:({ID})\]\s+(\S.*?)\s*$")
RE_SPLIT_SPANS = re.compile(r"\s*(?:->\?|->|→|,)\s*")
EFFECTS = ("none", "read", "write", "external", "irreversible")
CANONICAL_FIELDS = ("type", "importance", "effects", "distinct_from", "verification", "requirement")


@dataclass
class Tag:
    id: str
    summary: str
    ov: str
    verb: str
    kind: str
    importance: str  # canonical (high|medium|low) or the raw word when unknown
    effects: str  # canonical or raw
    distinct: list[str]
    verification: str
    requirements: list[str]
    file: str
    line: int  # 1-based line of the tag
    symbol: str  # "" for a block tag
    start: int  # 1-based line of the definition (block: the first code line)
    end: int  # 1-based last line of the unit
    problems: list[str] = field(default_factory=list)  # rule 1 problems found while parsing


@dataclass
class Requirement:
    id: str
    title: str
    method: str  # T, I, A, D or ""
    status: str  # canonical: active, planned, retired (or the raw word)
    file: str
    line: int


@dataclass
class Flow:
    id: str
    name: str
    spans: list[str]
    fields: dict[str, str]
    requirements: list[str]
    verification: str
    file: str
    line: int
    valid: bool


@dataclass
class Case:
    file: str
    name: str
    requirements: list[str]
    ccn: int
    line: int
    asserts: int


@dataclass
class DebtEntry:
    kind: str  # canonical kind (failure, unit, duplicate, …)
    key: str
    count: int | None
    reason: str


def _ids(text: str) -> list[str]:
    return RE_ID.findall(text)


def _language(rel: str, text: str) -> str:
    first = text.split("\n", 1)[0]
    if rel.endswith(".py") or (first.startswith("#!") and "python" in first):
        return "python"
    if rel.endswith((".sh", ".bash")) or (first.startswith("#!") and re.search(r"\b(?:ba)?sh\b", first)):
        return "shell"
    return "other"


def _split_fields(line: str) -> dict[str, str]:
    body = re.sub(r"^\s*(?:#|//)\s*", "", line)
    out = {}
    for part in body.split(" · "):
        name, sep, value = part.partition(":")
        if sep:
            out[name.strip()] = value.strip()
    return out


# [fn:9a848b] project.read: reads a repository once per run and parses tags, requirements, flows, tests and debt with the configured grammar
#   type: domain · importance: high · effects: read · distinct_from: - · verification: tests/test_grammar.py · requirement: 050c63
class Project:
    """One run's view of a repository. Construct it once per order; every method reads through `text`."""

    def __init__(self, root: Path, cfg: dict | None = None) -> None:
        self.root = root
        self.cfg = cfg if cfg is not None else read_config(root)
        self._texts: dict[str, str] = {}
        self._memo: dict[str, object] = {}

    # ---- files -------------------------------------------------------------------------------------------------
    def text(self, rel: str) -> str:
        if rel not in self._texts:
            p = self.root / rel
            self._texts[rel] = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
        return self._texts[rel]

    def exists(self, rel: str) -> bool:
        return (self.root / rel).is_file()

    def glob(self, patterns: list[str]) -> list[str]:
        found: set[str] = set()
        for pat in patterns:
            found |= {p.relative_to(self.root).as_posix() for p in self.root.glob(pat) if p.is_file() and ".git" not in p.parts}
        return sorted(found)

    def doc(self, name: str) -> str:
        return self.cfg["documents"][name]

    def sha12(self, rel: str) -> str:
        p = self.root / rel
        return hashlib.sha256(p.read_bytes()).hexdigest()[:12] if p.is_file() else ""

    def language(self, rel: str) -> str:
        return _language(rel, self.text(rel))

    # ---- header and level ----------------------------------------------------------------------------------------
    def header(self) -> dict[str, str]:
        first = (self.text(self.doc("agents")).splitlines() or [""])[0]
        m = RE_HEADER.match(first)
        return m.groupdict() if m else {}

    def level(self) -> str:
        return self.header().get("level") or "L3"

    def base_at_least(self, version: tuple[int, int, int]) -> bool:
        """Whether the adopted base version (line 1 of the agents document) is `version` or later."""
        ver = self.header().get("ver")
        return bool(ver) and tuple(int(x) for x in ver.split(".")) >= version

    def v120(self) -> bool:
        """The gates of base v1.2.0 apply (ADR-12)."""
        return self.base_at_least((1, 2, 0))

    # ---- vocabulary --------------------------------------------------------------------------------------------
    def verbs(self) -> list[str]:
        src = self.cfg["grammar"]["verbs_from"]
        if src:
            rx = re.compile(src["pattern"])
            for line in self.text(src["file"]).splitlines():
                if (m := rx.search(line)):
                    return [v.strip().strip("`") for v in m.group(1).split(",") if v.strip()]
            return []
        return list(self.cfg["grammar"]["verbs"])

    def _inverse(self, key: str) -> dict[str, str]:
        return {v: k for k, v in self.cfg["grammar"][key].items()}

    def citation(self, keyword: str | None = None) -> re.Pattern[str]:
        kw = re.escape(keyword or self.cfg["grammar"]["test_citation"])
        return re.compile(rf"^\s*(?:#|//)\s*{kw}:\s*({ID}(?:\s*,\s*{ID})*)")

    # ---- requirements --------------------------------------------------------------------------------------------
    def requirements(self) -> dict[str, Requirement]:
        if "reqs" not in self._memo:
            self._memo["reqs"] = self._parse_requirements()
        return self._memo["reqs"]  # type: ignore[return-value]

    def requirement_problems(self) -> list[Finding]:
        self.requirements()
        return self._memo.get("req_problems", [])  # type: ignore[return-value]

    def _parse_requirements(self) -> dict[str, Requirement]:
        g = self.cfg["grammar"]["requirements"]
        rel = self.doc("requirements")
        lines = self.text(rel).splitlines()
        status_of = {v: k for k, v in g["status"].items()}
        problems: list[Finding] = []
        out: dict[str, Requirement] = {}
        if g["format"] == "table":
            cols = g["columns"] or {"count": 5, "id": 0, "title": 1, "method": 3, "status": None}
            inside = False
            for n, line in enumerate(lines, 1):
                if line.startswith("#"):
                    inside = line.strip() == (g["section"] or "").strip()
                    continue
                if not inside or not re.match(r"^\|\s*`[^`]*`\s*\|", line):
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                rid = cells[cols["id"]].strip("`") if len(cells) > cols["id"] else ""
                if len(cells) != cols["count"] or not re.fullmatch(ID, rid):
                    problems.append(Finding("8", f"{rel}:{n}", f"a row with a 6-hex ID and {cols['count']} columns",
                                            f"{len(cells)} columns", "fix the row"))
                    continue
                st = cells[cols["status"]] if cols.get("status") is not None else g["status"]["active"]
                if rid in out:
                    problems.append(Finding("8", f"{rel} [{rid}]", "a unique requirement ID", "repeated", "keep one requirement"))
                out[rid] = Requirement(rid, cells[cols["title"]], cells[cols["method"]][:1].upper(), status_of.get(st, st), rel, n)
        else:
            f_method, f_status = g["fields"]["method"], g["fields"]["status"]
            for n, line in enumerate(lines, 1):
                m = re.match(rf"^\[req:({ID})\]\s+(.+)$", line)
                if not m:
                    continue
                parts = [p.strip() for p in m.group(2).split(" · ")]
                fields = dict(p.split(":", 1) for p in parts[1:] if ":" in p)
                fields = {k.strip(): v.strip() for k, v in fields.items()}
                st = fields.get(f_status, g["status"]["active"])
                if m.group(1) in out:
                    problems.append(Finding("8", f"{rel} [{m.group(1)}]", "a unique requirement ID", "repeated", "keep one requirement"))
                out[m.group(1)] = Requirement(m.group(1), parts[0], fields.get(f_method, "")[:1].upper(), status_of.get(st, st), rel, n)
        self._memo["req_problems"] = problems
        return out

    # ---- tags ----------------------------------------------------------------------------------------------------
    def sources(self) -> list[str]:
        return self.glob(self.cfg["sources"])

    def units(self, rel: str) -> list[tuple[str, int, int, bool]]:
        """(name, first line, last line, top level) of every function/class of a source file, by its language."""
        lang = self.language(rel)
        if lang == "python":
            return list_python_units(self.text(rel))
        if lang == "shell":
            return list_shell_units(self.text(rel))
        return []

    def tags(self) -> list[Tag]:
        if "tags" not in self._memo:
            self._memo["tags"] = [t for rel in self.sources() for t in self._parse_tags(rel)]
        return self._memo["tags"]  # type: ignore[return-value]

    def _parse_tags(self, rel: str) -> list[Tag]:
        g = self.cfg["grammar"]
        names = {v: k for k, v in g["fields"].items()}
        imp_of, eff_of = self._inverse("importance"), self._inverse("effects")
        lines = self.text(rel).splitlines()
        spans = {start: end for _, start, end, _ in self.units(rel)}
        out = []
        for i, line in enumerate(lines):
            m = RE_TAG.match(line)
            if not m:
                continue
            problems = []
            raw = _split_fields(lines[i + 1]) if i + 1 < len(lines) else {}
            fields = {names[k]: v for k, v in raw.items() if k in names}
            missing = [g["fields"][c] for c in CANONICAL_FIELDS if c not in fields]
            if missing:
                problems.append(f"fields line without {', '.join(missing)}")
            j = i + 1 + (1 if fields else 0)
            while j < len(lines) and lines[j].lstrip().startswith(("#", "//")):
                j += 1
            symbol, start, end = "", j + 1, len(lines)
            if j >= len(lines) or not lines[j].strip():
                problems.append("a definition right after the tag")
            elif (d := RE_DEF.match(lines[j])):
                symbol = next(x for x in d.groups() if x)
                end = spans.get(j + 1, j + 1)
                if j + 1 not in spans:  # a language without an adapter: until the next definition or tag
                    end = next((k for k in range(j + 1, len(lines)) if RE_DEF.match(lines[k]) or RE_TAG.match(lines[k])), len(lines))
            ov = RE_OV.match(m.group(2))
            imp, eff = fields.get("importance", ""), fields.get("effects", "")
            req = fields.get("requirement", "")
            out.append(Tag(
                id=m.group(1), summary=m.group(2), ov=ov.group("ov") if ov else "", verb=ov.group("verb") if ov else "",
                kind=fields.get("type", ""), importance=imp_of.get(imp, f"invalid:{imp}") if imp else "", effects=eff_of.get(eff, f"invalid:{eff}") if eff else "",
                distinct=[] if fields.get("distinct_from", "-") in ("-", "") else [x.strip() for x in fields["distinct_from"].split(",")],
                verification=fields.get("verification", "-"), requirements=[x.strip() for x in req.split(",") if x.strip()],
                file=rel, line=i + 1, symbol=symbol, start=start, end=end, problems=problems))
        return out

    # ---- flows ---------------------------------------------------------------------------------------------------
    def flows(self) -> list[Flow]:
        if "flows" not in self._memo:
            self._memo["flows"] = self._parse_flows()
        return self._memo["flows"]  # type: ignore[return-value]

    def _parse_flows(self) -> list[Flow]:
        names = {v: k for k, v in self.cfg["grammar"]["flows"]["fields"].items()}
        rel = self.doc("architecture")
        lines = self.text(rel).splitlines()
        out = []
        for i, line in enumerate(lines):
            m = RE_FLOW.match(line)
            if not m:
                continue
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            raw = _split_fields(nxt) if nxt[:1] in (" ", "\t") else {}
            f = {names[k]: v for k, v in raw.items() if k in names}
            spans = [x for x in RE_SPLIT_SPANS.split(f.get("spans", "")) if x]
            out.append(Flow(m.group(1), m.group(2), spans, f, _ids(f.get("requirement", "")), f.get("verification", ""),
                            rel, i + 1, bool(f) and "spans" in f))
        return out

    # ---- tests ---------------------------------------------------------------------------------------------------
    def test_files(self) -> list[str]:
        return self.glob(self.cfg["tests"])

    def cases(self) -> tuple[dict[str, list[Case]], dict[str, list[int]]]:
        """Test cases per test file and the row counts of the data tables of each file."""
        if "cases" not in self._memo:
            cite = self.citation()
            pat = self.cfg["testing"]["case_pattern"]
            case_rx = re.compile(pat) if pat else None
            assertion = re.compile(self.cfg["testing"]["assertion"])
            cases: dict[str, list[Case]] = {}
            tables: dict[str, list[int]] = {}
            for rel in self.test_files():
                text = self.text(rel)
                if rel.endswith(".py"):
                    found, rows = list_python_cases(text, cite), []
                else:
                    found, rows = list_shell_cases(text, case_rx, cite, assertion)
                cases[rel] = [Case(rel, n, r, c, ln, a) for n, r, c, ln, a in found]
                tables[rel] = rows
            self._memo["cases"] = (cases, tables)
        return self._memo["cases"]  # type: ignore[return-value]

    def citations(self) -> dict[str, set[str]]:
        """Requirement → test files (and configured evals invariant files) citing it at the start of a line."""
        if "citations" in self._memo:
            return self._memo["citations"]  # type: ignore[return-value]
        cite = self.citation()
        out: dict[str, set[str]] = {}
        for rel in self.test_files() + [x for x in self.cfg["evals"]["invariants"] if self.exists(x)]:
            for line in self.text(rel).splitlines():
                if (m := cite.match(line)):
                    for r in _ids(m.group(1)):
                        out.setdefault(r, set()).add(rel)
        self._memo["citations"] = out
        return out

    # ---- debt ----------------------------------------------------------------------------------------------------
    def debt(self) -> list[DebtEntry]:
        if "debt" not in self._memo:
            self._memo["debt"] = self._parse_debt()
        return self._memo["debt"]  # type: ignore[return-value]

    def _parse_debt(self) -> list[DebtEntry]:
        d = self.cfg["debt"]
        kinds = d["kinds"]
        out = []
        if d["format"] == "tsv":
            for line in self.text(d["file"] or "").splitlines():
                if not line.strip() or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 2:
                    out.append(_entry(kinds.get(parts[0], parts[0]), parts[1], parts[2] if len(parts) > 2 else ""))
            return out
        section = self.text(self.doc("conformance")).partition(d["section"])[2]
        section = re.split(r"(?m)^#{1,6} ", section, maxsplit=1)[0] if d["section"] in self.text(self.doc("conformance")) else ""
        for m in re.finditer(r"(?m)^- `([^`]+)`:?\s*(.*)$", section):
            text = m.group(1)
            if text.startswith("["):
                out.append(DebtEntry("failure", text, None, m.group(2)))
                continue
            kind, _, key = text.partition(" ")
            out.append(_entry(kinds.get(kind, kind), key, m.group(2)))
        return out


def _entry(kind: str, key: str, reason: str) -> DebtEntry:
    k, sep, n = key.rpartition("=")
    if sep and n.isdigit():
        return DebtEntry(kind, k, int(n), reason)
    return DebtEntry(kind, key, None, reason)
