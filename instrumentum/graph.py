"""graph order of instrumentum: the two-layer project graph of lex-mechanicum (§4.4, rules 16–20, ADR-3).

Subcommands, layers and failure lines: docs/ARCHITECTURE.md, «Command-line contract».
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter, deque
from pathlib import Path

from instrumentum.config import read_config, read_graph_config
from instrumentum.model import Project

STORED_TYPES = ("module", "external", "contract", "event")
STORED_RELS = ("depends_on", "consumes_contract", "publishes_event", "consumes_event", "supersedes")
DERIVED_TYPES = ("requirement", "capability", "flow", "test", "adr")
DERIVED_RELS = ("implements", "verifies", "calls")
DERIVED_PREFIXES = ("req:", "fn:", "fl:", "test:", "adr:")
MODULE_RELS = ("depends_on", "calls")
NODE_KEYS = {"k", "id", "type", "title", "ref", "uuid"}
EDGE_KEYS = {"k", "from", "rel", "to"}
TITLE_MAX = 160

RE_PY_STRING = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')
RE_ADR = re.compile(r"^#{1,4}\s+(ADR-\d+)\b[:\s]*(.*)$")
RE_ID = re.compile(r"[0-9a-f]{6}")
RE_NAME = re.compile(r"[\w-]+")
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"(?i)\b(?:password|passwd|secret|token|api[_-]?key)\b\s*[=:]\s*\S{8,}"),
)


class Usage(Exception):
    """Invalid command-line usage (rc 2)."""


def _fail(rule: str, obj: str, expected: str, observed: str, action: str) -> str:
    return f"[rule {rule}] {obj}: expected {expected}; observed {observed}; action: {action}"


# [fn:4418ec] record.format: serializes a record in its canonical form (sorted keys, no spaces)
#   type: domain · importance: high · effects: none · distinct_from: b45b46 · verification: tests/test_graph.py · requirement: 001843
def canonical(rec: dict) -> str:
    return json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sort_key(rec: dict) -> tuple[str, str, str, str]:
    if rec.get("k") == "edge":
        return ("edge", str(rec.get("from", "")), str(rec.get("rel", "")), str(rec.get("to", "")))
    return ("node", str(rec.get("id", "")), "", "")


# [fn:b45b46] layer.format: serializes a list of records as canonical JSONL, sorted and without duplicates
#   type: domain · importance: medium · effects: none · distinct_from: 4418ec · verification: tests/test_graph.py · requirement: 001843
def canonical_text(records: list[dict]) -> str:
    lines = sorted({canonical(r) for r in records}, key=lambda x: _sort_key(json.loads(x)))
    return "".join(f"{x}\n" for x in lines)


# [fn:3b8201] stored.read: reads the stored layer line by line and reports the lines that are not JSON
#   type: storage · importance: high · effects: read · distinct_from: - · verification: tests/test_graph.py · requirement: 001843
def read_stored(path: Path, errors: list[str]) -> list[dict]:
    records: list[dict] = []
    if not path.is_file():
        return records
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            errors.append(_fail("17", f"{path.name}:{n}", "one JSON object per line", "non-JSON text", "fix or remove the line"))
            continue
        if not isinstance(rec, dict):
            errors.append(_fail("17", f"{path.name}:{n}", "a JSON object", type(rec).__name__, "fix the line"))
            continue
        records.append(rec)
    return records


# [fn:4c9864] stored.persist: writes the stored layer in canonical form with a temporary file and an atomic rename
#   type: storage · importance: high · effects: write · distinct_from: - · verification: tests/test_graph.py · requirement: 001843
def persist_stored(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".instrumentum-graph-", dir=path.parent)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(canonical_text(records))
    os.replace(tmp, path)


def _rel(repo: Path, p: Path) -> str:
    return p.relative_to(repo).as_posix()


def _node(id_: str, type_: str, title: str, ref: str = "") -> dict:
    rec = {"k": "node", "id": id_, "type": type_, "title": title.strip()[:TITLE_MAX]}
    if ref:
        rec["ref"] = ref
    return rec


def _edge(a: str, rel: str, b: str) -> dict:
    return {"k": "edge", "from": a, "rel": rel, "to": b}


def _loads(caller: Path, callee: Path, repo: Path) -> bool:
    """A file only calls another one if it loads it: source/. in shell, import in Python, require/import in JavaScript."""
    if caller == callee:
        return True
    text = caller.read_text(encoding="utf-8", errors="replace")
    name, stem = re.escape(callee.name), re.escape(callee.stem)
    rel = re.escape(_rel(repo, callee))
    return bool(re.search(
        rf"(?m)^\s*(?:source|\.)\s+\S*(?:{name}|{rel})\b|^\s*(?:from\s+\S*{stem}\s+import|import\s+{stem})\b"
        rf"|require\(\s*['\"]\S*{stem}(?:\.\w+)?['\"]\s*\)|^\s*import\s.*\sfrom\s+['\"]\S*{stem}(?:\.\w+)?['\"]", text))


def _code_only(lines: list[str], python: bool) -> str:
    code = "\n".join(x for x in lines if not x.lstrip().startswith(("#", "//")))
    return RE_PY_STRING.sub('""', code) if python else code


def _names(code: str) -> set[str]:
    """Names a body uses: maximal runs of [\\w-] not preceded by «.» (an attribute is not a call to a symbol)."""
    return {m.group() for m in RE_NAME.finditer(code) if m.start() == 0 or code[m.start() - 1] != "."}


def _expand(body: str, helpers: dict[str, str]) -> set[str]:
    """Names used by the body and by the untagged helpers of the same file that it names, transitively (ADR-3)."""
    used = _names(body)
    pending = [h for h in helpers if h in used]
    seen = set(pending)
    while pending:
        more = _names(helpers[pending.pop()])
        used |= more
        for h in more & helpers.keys() - seen:
            seen.add(h)
            pending.append(h)
    return used


def _add_calls(repo: Path, bodies: list[tuple[str, Path, set[str]]], symbols: dict[str, tuple[str, Path]],
               records: list[dict]) -> None:
    """The `calls` edges  (ADR-3), indexed by symbol."""
    files_of = Counter(s for s, _ in set(symbols.values()))
    by_symbol: dict[str, list[tuple[str, Path]]] = {}
    for callee, (symbol, there) in symbols.items():
        by_symbol.setdefault(symbol, []).append((callee, there))
    links: dict[tuple[Path, Path], bool] = {}  # memory of this derivation only: files may change between runs
    for caller, where, used in bodies:
        for callee, there in (c for s in sorted(used & by_symbol.keys()) for c in by_symbol[s]):
            if callee == caller or not (there == where or files_of[symbols[callee][0]] == 1):
                continue
            if (where, there) not in links:
                links[(where, there)] = _loads(where, there, repo)
            if links[(where, there)]:
                records.append(_edge(caller, "calls", callee))


def _helper_lines(project: Project, rel: str, tagged: set[int]) -> dict[str, list[str]]:
    """Lines of the untagged functions of a file, by name (first definition wins)."""
    lines = project.text(rel).splitlines()
    spans: dict[str, tuple[int, int]] = {}
    for name, first, last, _top in project.units(rel):
        if first not in tagged:
            spans.setdefault(name, (first, last))
    return {s: lines[a:b] for s, (a, b) in spans.items()}


def _project_sources(project: Project, records: list[dict], tests: set[str]) -> None:
    """Capability nodes, their edges and the `calls` edges from the tags the model parsed."""
    repo = project.root
    by_file: dict[str, list] = {}
    for tag in project.tags():
        by_file.setdefault(tag.file, []).append(tag)
    bodies: list[tuple[str, Path, set[str]]] = []
    symbols: dict[str, tuple[str, Path]] = {}
    for rel in project.sources():
        path = repo / rel
        lines = project.text(rel).splitlines()
        python = path.suffix == ".py"
        file_tags = by_file.get(rel, [])
        helper_lines = _helper_lines(project, rel, {t.start for t in file_tags})
        helpers = {s: _code_only(x, python) for s, x in helper_lines.items()}
        for tag in file_tags:
            fid = f"fn:{tag.id}"
            records.append(_node(fid, "capability", tag.ov or tag.summary.split(":")[0], rel))
            records += [_edge(fid, "implements", f"req:{r}") for r in tag.requirements if RE_ID.fullmatch(r)]
            ver = tag.verification.split("::")[0]
            if ver and ver != "-" and project.exists(ver):
                tests.add(ver)
                records.append(_edge(f"test:{ver}", "verifies", fid))
            bodies.append((fid, path, _expand(_code_only(lines[tag.start : tag.end], python), helpers)))
            if tag.symbol:
                symbols[fid] = (tag.symbol, path)
    _add_calls(repo, bodies, symbols, records)


# [fn:e5766f] project-derived.compute: derives requirements, capabilities, flows, tests and ADRs of a project from its parsed model
#   type: domain · importance: high · effects: read · distinct_from: 58634a · verification: tests/test_graph.py · requirement: 001843,afd573
def compute_project_derived(project: Project) -> list[dict]:
    records: list[dict] = []
    tests: set[str] = set()
    for req in project.requirements().values():
        records.append(_node(f"req:{req.id}", "requirement", req.title, req.file))
    for rel in project.glob(project.cfg["docs"]):
        for line in project.text(rel).splitlines():
            if (a := RE_ADR.match(line)):
                records.append(_node(f"adr:{a.group(1)}", "adr", a.group(2) or a.group(1), rel))
    for flow in project.flows():
        records.append(_node(f"fl:{flow.id}", "flow", flow.name.split(":")[0].strip(), flow.file))
        records += [_edge(f"fl:{flow.id}", "implements", f"req:{r}") for r in flow.requirements if RE_ID.fullmatch(r)]
    _project_sources(project, records, tests)
    for req_id, files in project.citations().items():
        for rel in files:
            tests.add(rel)
            records.append(_edge(f"test:{rel}", "verifies", f"req:{req_id}"))
    records += [_node(f"test:{t}", "test", t, t) for t in tests]
    return records


# [fn:58634a] derived.fetch: gets the derived layer from the project's command, with a timeout, and validates it as JSONL
#   type: adapter · importance: high · effects: external · distinct_from: - · verification: tests/test_graph.py · requirement: 001843
def fetch_derived(repo: Path, cfg: dict, errors: list[str]) -> list[dict]:
    try:
        r = subprocess.run(cfg["derive_command"], cwd=repo, capture_output=True, text=True, timeout=cfg["timeout"], check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        errors.append(_fail("20", "derive_command", "a derivation that ends", str(e)[:120], "review graph.derive_command in instrumentum.json"))
        return []
    if r.returncode != 0:
        errors.append(_fail("20", "derive_command", "rc 0", f"rc {r.returncode}: {r.stderr.strip()[:120]}", "review graph.derive_command in instrumentum.json"))
        return []
    records = []
    for n, line in enumerate(r.stdout.splitlines(), 1):
        try:
            rec = json.loads(line) if line.strip() else None
        except json.JSONDecodeError:
            rec = "unreadable"
        if rec is None:
            continue
        if not isinstance(rec, dict):
            errors.append(_fail("20", f"derive_command line {n}", "a JSON object", "unreadable", "fix the command's output"))
            continue
        records.append(rec)
    return records


def _derived_layer(repo: Path, cfg: dict, errors: list[str]) -> list[dict]:
    if cfg.get("derive_command"):
        return fetch_derived(repo, cfg, errors)
    return compute_project_derived(Project(repo, cfg["project"]))


def _schema(rec: dict, layer: str) -> str:
    types, rels = (STORED_TYPES, STORED_RELS) if layer == "stored" else (DERIVED_TYPES, DERIVED_RELS)
    if rec.get("k") == "node":
        if set(rec) - NODE_KEYS or not {"id", "type", "title"} <= set(rec):
            return f"node keys {sorted(NODE_KEYS)}: {sorted(rec)}"
        return "" if rec["type"] in types else f"type {rec['type']} outside {list(types)}"
    if rec.get("k") == "edge":
        if set(rec) != EDGE_KEYS:
            return f"edge keys {sorted(EDGE_KEYS)}: {sorted(rec)}"
        if layer == "stored" and rec["rel"] in DERIVED_RELS:
            return f"derivable edge {rec['rel']} stored (it is generated, not stored)"
        return "" if rec["rel"] in rels else f"relation {rec['rel']} outside {list(rels)}"
    return f"k = node or edge: {rec.get('k')!r}"


# [fn:68eef7] secrets.search: looks for secret patterns in a text and reports only their kind, never the value
#   type: governance · importance: high · effects: none · distinct_from: - · verification: tests/test_graph.py · requirement: 001843
def search_secrets(text: str) -> list[str]:
    return [f"pattern {i + 1}" for i, p in enumerate(SECRET_PATTERNS) if p.search(text)]


def _module_of(ref: str, modules: dict[str, list[str]]) -> str:
    best, size = "", -1
    for mid, prefixes in modules.items():
        for p in prefixes:
            if ref and ref.startswith(p) and len(p) > size:
                best, size = mid, len(p)
    return best


# [fn:611cda] modules.verify: fails on a dependency cycle between modules, through depends_on or through calls between their members
#   type: domain · importance: high · effects: none · distinct_from: 5f655f · verification: tests/test_graph.py · requirement: 001843
def verify_modules(nodes: dict[str, dict], edges: list[dict]) -> list[str]:
    modules = {i: [p.strip() for p in n.get("ref", "").split(",") if p.strip()] for i, n in nodes.items() if n["type"] == "module"}
    owner = {i: (i if i in modules else _module_of(n.get("ref", ""), modules)) for i, n in nodes.items()}
    adj: dict[str, set[str]] = {m: set() for m in modules}
    for e in edges:
        a, b = owner.get(e["from"], ""), owner.get(e["to"], "")
        if e["rel"] in MODULE_RELS and a and b and a != b:
            adj[a].add(b)
    state: dict[str, int] = {}
    path: list[str] = []

    def visit(m: str) -> list[str]:
        state[m] = 1
        path.append(m)
        for nxt in sorted(adj[m]):
            if state.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt]
            if nxt not in state and (cyc := visit(nxt)):
                return cyc
        state[m] = 2
        path.pop()
        return []

    for m in sorted(modules):
        if m not in state and (cyc := visit(m)):
            return [_fail("17", " → ".join(cyc), "modules without cycles (§6)", "cycle", "invert or remove one dependency of the cycle")]
    return []


# [fn:5f655f] graph.validate: validates schema, per-layer vocabulary, uniqueness, self-loops, secrets and endpoints of the merged view
#   type: domain · importance: high · effects: none · distinct_from: 611cda · verification: tests/test_graph.py · requirement: 001843
def validate_graph(stored: list[dict], derived: list[dict]) -> list[str]:
    errors: list[str] = []
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    for layer, recs in (("stored", stored), ("derived", derived)):
        rule = "17" if layer == "stored" else "20"
        for rec in recs:
            if (msg := _schema(rec, layer)):
                errors.append(_fail(rule, f"{layer} {canonical(rec)[:80]}", "a record of its layer's vocabulary", msg, "fix it"))
                continue
            if rec["k"] == "edge":
                edges.append(rec)
                continue
            if layer == "stored" and rec["id"].startswith(DERIVED_PREFIXES):
                errors.append(_fail("17", rec["id"], "a stored id without a derived prefix", rec["id"], "use module:, ext:, contract: or event:"))
            if rec["id"] in nodes and nodes[rec["id"]] != rec:
                errors.append(_fail("17", rec["id"], "a unique id", "repeated with other content", "keep a single node"))
            nodes[rec["id"]] = rec
    for rec in stored:
        if search_secrets(canonical(rec)):
            errors.append(_fail("17", f"stored layer {rec.get('id') or rec.get('from', '?')}", "no secrets (M8)",
                                f"secret ({', '.join(search_secrets(canonical(rec)))}; value omitted)", "remove and rotate it"))
    for e in edges:
        if e["from"] == e["to"]:
            errors.append(_fail("17", e["from"], "no self-loops", f"self-loop {e['rel']}", "remove the edge"))
        for end in (e["from"], e["to"]):
            if end not in nodes:
                errors.append(_fail("20", end, "an existing node in the merged view", f"edge {e['from']} -{e['rel']}-> {e['to']}",
                                    "remove the stale edge or restore the node"))
    return errors + verify_modules(nodes, [e for e in edges if e["from"] in nodes and e["to"] in nodes])


def _load(repo: Path, errors: list[str]) -> tuple[dict, Path, list[dict], list[dict]]:
    cfg = read_graph_config(repo)
    path = repo / cfg["stored"]
    stored = read_stored(path, errors)
    return cfg, path, stored, _derived_layer(repo, cfg, errors)


def _merged(stored: list[dict], derived: list[dict]) -> tuple[dict[str, dict], list[dict]]:
    nodes = {r["id"]: r for r in stored + derived if r.get("k") == "node" and "id" in r}
    edges = [r for r in stored + derived if r.get("k") == "edge" and {"from", "rel", "to"} <= set(r)]
    uniq = {canonical(e): e for e in edges}
    return nodes, list(uniq.values())


# [fn:7496b9] neighbors.search: walks the merged view from a node by direction and depth, with a limit and a truncation notice
#   type: domain · importance: high · effects: none · distinct_from: 84305b · verification: tests/test_graph.py · requirement: 001843
def search_neighbors(nodes: dict[str, dict], edges: list[dict], start: str, direction: str, depth: int, limit: int) -> list[str]:
    near: dict[str, list[tuple[str, str, str]]] = {}
    for e in edges:
        if direction in ("out", "both"):
            near.setdefault(e["from"], []).append(("out", e["rel"], e["to"]))
        if direction in ("in", "both"):
            near.setdefault(e["to"], []).append(("in", e["rel"], e["from"]))
    seen = {start: 0}
    found: list[tuple[int, str, str, str]] = []
    queue = deque([start])
    while queue:
        cur = queue.popleft()
        if seen[cur] >= depth:
            continue
        for d, rel, other in near.get(cur, []):
            found.append((seen[cur] + 1, d, rel, other))
            if other not in seen:
                seen[other] = seen[cur] + 1
                queue.append(other)
    found = sorted(set(found))
    out = [f"{start} [{nodes[start]['type']}] {nodes[start]['title']}"]
    for dist, d, rel, other in found[:limit]:
        n = nodes.get(other, {"type": "?", "title": "?"})
        out.append(f"  d={dist} {'←' if d == 'in' else '→'} {rel} {other} [{n['type']}] {n['title']}")
    if len(found) > limit:
        out.append(f"truncated: showing {limit} of {len(found)} neighbors (--limit)")
    out.append(f"neighbors: {min(limit, len(found))} of {len(found)} (direction {direction}, depth {depth})")
    return out


# [fn:84305b] summary.compute: summarizes the merged view with counts by type and relation and the most connected nodes
#   type: domain · importance: medium · effects: none · distinct_from: 7496b9 · verification: tests/test_graph.py · requirement: 001843
def compute_summary(nodes: dict[str, dict], edges: list[dict]) -> list[str]:
    types = Counter(n["type"] for n in nodes.values())
    rels = Counter(e["rel"] for e in edges)
    degree = Counter([e["from"] for e in edges] + [e["to"] for e in edges])
    return [
        f"nodes: {len(nodes)} ({', '.join(f'{k} {v}' for k, v in sorted(types.items()))})",
        f"edges: {len(edges)} ({', '.join(f'{k} {v}' for k, v in sorted(rels.items()))})",
        "most connected: " + ", ".join(f"{i} ({g})" for i, g in sorted(degree.items(), key=lambda x: (-x[1], x[0]))[:5]),
    ]


def _count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _report(errors: list[str]) -> int:
    for e in errors:
        print(f"[FAIL] {e}", file=sys.stderr)
    return 1 if errors else 0


# [fn:940a3f] stored.format: rewrites the stored layer in canonical form or, with --check, fails if it is not (rule 16)
#   type: cli · importance: high · effects: write · distinct_from: - · verification: tests/test_graph.py · requirement: 001843
def format_stored(path: Path, stored: list[dict], only_check: bool) -> list[str]:
    current = path.read_text(encoding="utf-8") if path.is_file() else ""
    if canonical_text(stored) == current:
        return []
    if only_check:
        return [_fail("16", str(path.name), "canonical form (sorted, no duplicates, sorted keys)", "differs", "run «instrumentum graph fmt»")]
    persist_stored(path, stored)
    return []


# [fn:8c665b] node.create: adds or updates a non-derivable node of the stored layer, validating type and id
#   type: cli · importance: high · effects: write · distinct_from: 8dcbcc · verification: tests/test_graph.py · requirement: 001843
def create_node(path: Path, stored: list[dict], rec: dict) -> list[str]:
    if (msg := _schema(rec, "stored")) or rec["id"].startswith(DERIVED_PREFIXES):
        return [_fail("17", rec["id"], "a non-derivable node (module, external, contract, event)", msg or "derived prefix", "fix it")]
    persist_stored(path, [r for r in stored if not (r.get("k") == "node" and r.get("id") == rec["id"])] + [rec])
    return []


# [fn:8dcbcc] edge.create: adds a non-derivable edge to the stored layer, without self-loops
#   type: cli · importance: high · effects: write · distinct_from: 8c665b · verification: tests/test_graph.py · requirement: 001843
def create_edge(path: Path, stored: list[dict], rec: dict) -> list[str]:
    if (msg := _schema(rec, "stored")) or rec["from"] == rec["to"]:
        return [_fail("17", f"{rec['from']} -{rec['rel']}-> {rec['to']}", "a non-derivable edge between different nodes", msg or "self-loop", "fix it")]
    persist_stored(path, [*stored, rec])
    return []


# [fn:93b755] record.delete: removes from the stored layer a node with all its edges, or an edge
#   type: cli · importance: medium · effects: write · distinct_from: - · verification: tests/test_graph.py · requirement: 001843
def delete_record(path: Path, stored: list[dict], node: str, edge: list[str]) -> list[str]:
    def keep(r: dict) -> bool:
        if node:
            return r.get("id") != node and node not in (r.get("from"), r.get("to"))
        return [r.get("from"), r.get("rel"), r.get("to")] != edge

    rest = [r for r in stored if keep(r)]
    if len(rest) == len(stored):
        return [_fail("19", node or " ".join(edge), "an existing record", "missing", "check the id")]
    persist_stored(path, rest)
    return []


def _git(repo: Path, *args: str) -> tuple[int, bytes]:
    """Runs git in `repo` without optional locks; returns (rc, stdout)."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    try:
        p = subprocess.run(["git", "-c", "safe.directory=*", "-c", "core.quotepath=off", *args], cwd=repo, env=env,
                           capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e).encode()
    return p.returncode, p.stdout


def _git_text(repo: Path, *args: str) -> tuple[int, str]:
    rc, out = _git(repo, *args)
    return rc, out.decode("utf-8", errors="replace")


def _extract(repo: Path, rev: str | None, dest: Path) -> None:
    """Writes the tree of `rev` (None: the index) into `dest`, never into the repository."""
    dest.mkdir()
    if rev is None:
        rc, _ = _git(repo, "checkout-index", "-a", f"--prefix={dest}/")
    else:
        rc, data = _git(repo, "archive", "--format=tar", rev)
        if rc == 0:
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                tar.extractall(dest, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    if rc != 0:
        raise Usage(f"cannot read the tree of {rev or 'the index'}")


def _glob_re(pattern: str) -> re.Pattern[str]:
    """Regex of a source glob (`**`, `*`, `?`); a class like `[ab]` is treated as matching anything."""
    if "[" in pattern:
        return re.compile(".*")
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] in "*?":
            out, i = out + ("[^/]*" if pattern[i] == "*" else "[^/]"), i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out)


def _ref_hits(ref: str, path: str) -> bool:
    return any(path == r or (r.endswith("/") and path.startswith(r)) for r in (x.strip() for x in ref.split(",")) if r)


def _unit_text(project: Project, tag) -> list[str]:
    return [x.rstrip() for x in project.text(tag.file).splitlines()[tag.start - 1 : tag.end]]


# [fn:6c6853] impact.compute: renders the dependents of the changed IDs and the 12-hex digest of their incoming edges
#   type: domain · importance: high · effects: none · distinct_from: - · verification: tests/test_impact.py · requirement: 09c928
def compute_impact(nodes: dict[str, dict], edges: list[dict], ids: list[str]) -> tuple[list[str], str]:
    lines: list[str] = []
    digest = ""
    for id_ in sorted(ids):
        n = nodes.get(id_, {"type": "?", "title": "?"})
        incoming = sorted((e["rel"], e["from"]) for e in edges if e["to"] == id_)
        lines.append(f"{id_} [{n['type']}] {n['title']}")
        digest += f"{id_}\n"
        for rel, src in incoming:
            m = nodes.get(src, {"type": "?", "title": "?"})
            lines.append(f"  ← {rel} {src} [{m['type']}] {m['title']}")
            digest += f"{id_} <- {rel} {src}\n"
        if not incoming:
            lines.append("  (no incoming edges)")
    return lines, hashlib.sha256(digest.encode("utf-8")).hexdigest()[:12]


def _helpers_differ(old: Project, o, new: Project, n) -> bool:
    """True when an untagged helper that the old unit names, transitively, changed or disappeared."""
    def helpers(project: Project, tag) -> dict[str, list[str]]:
        tagged = {t.start for t in project.tags() if t.file == tag.file}
        return _helper_lines(project, tag.file, tagged)
    before, after = helpers(old, o), helpers(new, n)
    python = o.file.endswith(".py")
    code = {k: _code_only(v, python) for k, v in before.items()}
    body = _code_only(old.text(o.file).splitlines()[o.start : o.end], python)
    used = _expand(body, code) & before.keys()
    return any(h not in after or [x.rstrip() for x in before[h]] != [x.rstrip() for x in after[h]] for h in used)


# [fn:6cbc24] changes.list: lists the capabilities whose unit changed and the contracts whose ref names a changed file
#   type: domain · importance: high · effects: read · distinct_from: - · verification: tests/test_impact.py · requirement: 09c928
def list_changes(before: Path, after: Path, changed_files: list[str]) -> list[str]:
    old, new = Project(before, read_config(before)), Project(after, read_config(after))
    now = {}
    for tag in new.tags():
        now.setdefault(tag.id, tag)
    ids = {f"fn:{t.id}" for t in old.tags() if t.id not in now or _unit_text(old, t) != _unit_text(new, now[t.id])
           or _helpers_differ(old, t, new, now[t.id])}
    stored = read_stored(before / old.cfg["graph"]["stored"], [])
    ids |= {r["id"] for r in stored if r.get("type") == "contract" and r.get("k") == "node" and isinstance(r.get("id"), str)
            and any(_ref_hits(str(r.get("ref", "")), f) for f in changed_files)}
    return sorted(ids)


# [fn:b0e6e8] tests.list: selects the tests to iterate on for the changed IDs: verifiers of them and their callers
#   type: domain · importance: high · effects: none · distinct_from: - · verification: tests/test_impact.py · requirement: f0eb04
def list_impact_tests(nodes: dict[str, dict], edges: list[dict], ids: list[str], all_tests: list[str]) -> list[str]:
    if any(nodes.get(i, {}).get("type") == "contract" for i in ids):
        return sorted(all_tests)
    caps = {i for i in ids if i.startswith("fn:")}
    reach = set(caps)
    for _ in range(3):
        reach |= {e["from"] for e in edges if e["rel"] == "calls" and e["to"] in reach}
    targets = reach | {e["to"] for e in edges if e["rel"] == "implements" and e["from"] in reach}
    found = {e["from"][5:] for e in edges if e["rel"] == "verifies" and e["to"] in targets and e["from"].startswith("test:")}
    return sorted(found)


def _file_level_ids(old: Project, nodes: dict[str, dict], files: list[str]) -> set[str]:
    """Capabilities of the before view whose file has no parsed tag, when the change touches that file."""
    tagged = {t.file for t in old.tags()}
    changed = set(files) - tagged
    return {i for i, n in nodes.items() if n.get("type") == "capability" and str(n.get("ref", "")).split(":")[0] in changed}


# [fn:7de27b] change-impact.fetch: gets the changed IDs, their dependents and digest from the parent's graph, read from Git
#   type: adapter · importance: high · effects: external · distinct_from: - · verification: tests/test_impact.py · requirement: 09c928
def fetch_change_impact(repo: Path, rev: str | None, tests: bool = False) -> tuple[list[str], list[str], str]:
    if _git(repo, "rev-parse", "--git-dir")[0] != 0:
        raise Usage(f"{repo} is not a git repository")
    diff = ["diff", "--name-only", "--no-renames", "-z"]
    if rev is None:
        if _git(repo, "rev-parse", "--verify", "--quiet", "HEAD")[0] != 0:
            return [], [], ""
        before, staged = "HEAD", _git(repo, "diff", "--cached", "--quiet")[0] != 0
        diff += ["--cached", "HEAD"] if staged else ["HEAD"]
    else:
        rc, full = _git_text(repo, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
        if rev.startswith("-") or rc != 0:
            raise Usage(f"unknown revision {rev!r}")
        before, full = f"{full.strip()}^", full.strip()
        if _git(repo, "rev-parse", "--verify", "--quiet", before)[0] != 0:
            return [], [], ""
        diff += [before, full]
    files = [f for f in _git_text(repo, *diff)[1].split("\0") if f]
    with tempfile.TemporaryDirectory(prefix="instrumentum-impact-") as tmp:
        cfg_dir = Path(tmp) / "cfg"
        cfg_dir.mkdir()
        if (c := _git_text(repo, "show", f"{before}:instrumentum.json"))[0] == 0:
            (cfg_dir / "instrumentum.json").write_text(c[1], encoding="utf-8")
        cfg = read_config(cfg_dir)
        globs = [_glob_re(g) for g in cfg["sources"]]
        refs = [str(r.get("ref", "")) for r in _stored_text(repo, before, cfg)
                if r.get("k") == "node" and r.get("type") == "contract"]
        hit = any(any(g.fullmatch(f) for g in globs) or any(_ref_hits(r, f) for r in refs) for f in files)
        if not hit and not cfg["graph"]["derive_command"]:
            return [], [], ""
        old, new = Path(tmp) / "before", repo
        _extract(repo, before, old)
        if rev is not None or staged:
            new = Path(tmp) / "after"
            _extract(repo, full if rev is not None else None, new)
        ids = list_changes(old, new, files) if hit else []
        errors: list[str] = []
        _, _, stored, derived = _load(old, errors)
        if errors:
            raise Usage(f"graph of {before}: {errors[0]}")
        nodes, edges = _merged(stored, derived)
        ids = sorted(set(ids) | _file_level_ids(Project(old, read_config(old)), nodes, files))
        if not ids:
            return [], [], ""
        if tests:
            every = Project(old, read_config(old)).test_files()
            return ids, list_impact_tests(nodes, edges, ids, every), ""
        lines, digest = compute_impact(nodes, edges, ids)
        return ids, lines, digest


def _stored_text(repo: Path, rev: str, cfg: dict) -> list[dict]:
    rc, text = _git_text(repo, "show", f"{rev}:{cfg['graph']['stored']}")
    recs = []
    for line in text.splitlines() if rc == 0 else []:
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            recs.append(rec)
    return recs


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="instrumentum graph", description="project graph of lex-mechanicum (§4.4)")
    p.add_argument("--repo", default=".")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fmt").add_argument("--check", action="store_true")
    n = sub.add_parser("add-node")
    for a in ("--id", "--type", "--title"):
        n.add_argument(a, required=True)
    n.add_argument("--ref", default="")
    n.add_argument("--uuid", default="")
    e = sub.add_parser("add-edge")
    for a in ("--from", "--rel", "--to"):
        e.add_argument(a, required=True, dest=a.strip("-") + "_")
    r = sub.add_parser("remove")
    r.add_argument("--id", default="")
    r.add_argument("--edge", nargs=3, default=[])
    sub.add_parser("derive").add_argument("--out", default="")
    sub.add_parser("check")
    imp = sub.add_parser("impact")
    imp.add_argument("--commit", default=None)
    imp.add_argument("--tests", action="store_true")
    sub.add_parser("summary")
    q = sub.add_parser("neighbors")
    q.add_argument("--id", required=True)
    q.add_argument("--dir", choices=("in", "out", "both"), default="both")
    q.add_argument("--depth", type=int, default=1)
    q.add_argument("--limit", type=int, default=40)
    return p


def _run(a: argparse.Namespace, repo: Path) -> int:
    if a.cmd == "impact":
        ids, lines, digest = fetch_change_impact(repo, a.commit, a.tests)
        if a.tests:
            print("\n".join(lines) if lines else "", end="\n" if lines else "")
            return 0
        print("\n".join([*lines, f"Impact: {digest}"]) if ids else "impact: no existing capability or contract changed")
        return 0
    errors: list[str] = []
    _, path, stored, derived = _load(repo, errors)
    if a.cmd == "fmt":
        return _report(errors + format_stored(path, stored, a.check))
    if a.cmd == "add-node":
        rec = {"k": "node", "id": a.id, "type": a.type, "title": a.title, **({"ref": a.ref} if a.ref else {}), **({"uuid": a.uuid} if a.uuid else {})}
        return _report(errors or create_node(path, stored, rec))
    if a.cmd == "add-edge":
        return _report(errors or create_edge(path, stored, _edge(a.from_, a.rel_, a.to_)))
    if a.cmd == "remove":
        if not a.id and not a.edge:
            raise Usage("remove needs --id or --edge")
        return _report(errors or delete_record(path, stored, a.id, a.edge))
    if a.cmd == "derive":
        if a.out:
            persist_stored(repo / a.out, derived)
        else:
            sys.stdout.write(canonical_text(derived))
        return _report(errors)
    if a.cmd == "check":
        errors += format_stored(path, stored, True) + validate_graph(stored, derived)
        nodes, edges = _merged(stored, derived)
        print(f"graph: {_count(len(nodes), 'node')}, {_count(len(edges), 'edge')}; {_count(len(errors), 'failure')}")
        return _report(errors)
    nodes, edges = _merged(stored, derived)
    if a.cmd == "summary":
        print("\n".join(compute_summary(nodes, edges)))
        return _report(errors)
    if not 1 <= a.depth <= 3 or a.limit < 1:
        raise Usage("--depth goes from 1 to 3 and --limit is positive")
    if a.id not in nodes:
        print(f"[FAIL] {_fail('18', a.id, 'a node of the merged view', 'missing', 'check the id with summary')}", file=sys.stderr)
        return 1
    print("\n".join(search_neighbors(nodes, edges, a.id, a.dir, a.depth, a.limit)))
    return _report(errors)


# [fn:8a98f8] graph.orchestrate: dispatches the command-line commands and returns their exit code
#   type: public_surface · importance: high · effects: external · distinct_from: - · verification: tests/test_graph.py · requirement: 001843
def graph_main(argv: list[str]) -> int:
    try:
        a = _parser().parse_args(argv)
        return _run(a, Path(a.repo).resolve())
    except SystemExit as e:
        return int(e.code or 0) if isinstance(e.code, int) else 2
    except Usage as e:
        print(f"instrumentum: {e}", file=sys.stderr)
        return 2
