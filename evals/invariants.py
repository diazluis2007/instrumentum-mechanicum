"""Metamorphic invariants of instrumentum graph (rule 21, protected oracle): properties over generated inputs from a fixed seed.

Each `invariant_*` function returns its first violation (or nothing), to keep the diagnosis short; the gates run
them all.
"""

from __future__ import annotations

import contextlib
import io
import json
import random
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from instrumentum.cli import main  # noqa: E402
from instrumentum.config import read_graph_config  # noqa: E402
from instrumentum.gates.flows import check_callers  # noqa: E402
from instrumentum.gates.trace import check_bindings, check_tags  # noqa: E402
from instrumentum.graph import (  # noqa: E402
    STORED_RELS,
    _merged,
    canonical_text,
    compute_project_derived,
    search_neighbors,
    validate_graph,
)
from instrumentum.model import Project  # noqa: E402

SEED = 20261207
CASES = 200
SCENARIO = Path(__file__).resolve().parent / "scenarios/graph-impact-radar/repo"


def _graph(rng: random.Random, self_loops: bool) -> list[dict]:
    ids = [f"ext:n{i}" for i in range(rng.randint(2, 8))]
    nodes = [{"k": "node", "id": i, "type": rng.choice(("external", "contract", "event")), "title": f"T {i}"} for i in ids]
    edges = []
    for _ in range(rng.randint(0, 12)):
        a, b = rng.sample(ids, 2)
        edges.append({"k": "edge", "from": a, "rel": rng.choice(STORED_RELS), "to": a if self_loops else b})
    return nodes + edges


def _body(lines: list[str]) -> set[str]:
    return {x for x in lines if x.startswith("  d=")}


def _write_thousand(repo: Path) -> None:
    """1000 capabilities in 100 files under src/ that import their neighbor (shared by the scale invariants)."""
    (repo / "src").mkdir()
    for f in range(100):
        head = f"from m{f - 1} import f{f * 10 - 1}\n\n\n" if f else ""
        units = "".join(f"# [fn:{0xa00000 + i:06x}] unit{i}.compute: computes unit {i}\n"
                        f"#   type: domain · importance: low · effects: none · distinct_from: - · verification: - · requirement: b00000\n"
                        f"def f{i}():\n    return {f'f{i - 1}()' if i else '0'}\n\n\n" for i in range(f * 10, f * 10 + 10))
        (repo / f"src/m{f}.py").write_text(head + units, encoding="utf-8")


def invariant_canonical_form_ignores_order_and_duplicates() -> list[str]:
    # req: 001843
    rng = random.Random(SEED)
    for n in range(CASES):
        records = _graph(rng, False)
        noisy = records + rng.sample(records, len(records) // 2)
        rng.shuffle(noisy)
        text = canonical_text(records)
        again = canonical_text([json.loads(x) for x in text.splitlines()])
        if canonical_text(noisy) != text or again != text:
            return [f"case {n}: the canonical text depends on order, duplicates or a second pass"]
    return []


def invariant_deeper_queries_only_add_neighbors() -> list[str]:
    # req: 001843
    rng = random.Random(SEED + 1)
    for n in range(CASES):
        nodes, edges = _merged(_graph(rng, False), [])
        start = rng.choice(sorted(nodes))
        shallow = _body(search_neighbors(nodes, edges, start, "both", 1, 10_000))
        deep = _body(search_neighbors(nodes, edges, start, "both", 3, 10_000))
        sides = {d: _body(search_neighbors(nodes, edges, start, d, 1, 10_000)) for d in ("in", "out")}
        if not shallow <= deep or shallow != sides["in"] | sides["out"]:
            return [f"case {n}: depth 1 is not inside depth 3, or both ≠ in ∪ out from {start}"]
    return []


def invariant_validation_ignores_duplicates_and_flags_every_self_loop() -> list[str]:
    # req: 001843
    rng = random.Random(SEED + 2)
    for n in range(CASES):
        records = _graph(rng, False)
        looped = _graph(rng, True)
        clean = validate_graph(records + records, [])
        loops = sum("self-loop" in e for e in validate_graph(looped, []))
        expected = sum(1 for r in looped if r["k"] == "edge")
        if clean or loops != expected:
            return [f"case {n}: {len(clean)} failures on a valid graph, {loops} of {expected} self-loops flagged"]
    return []


def invariant_derivation_is_deterministic_and_independent_of_glob_order() -> list[str]:
    # req: 001843
    cfg = read_graph_config(SCENARIO)["project"]
    first = canonical_text(compute_project_derived(Project(SCENARIO, cfg)))
    second = canonical_text(compute_project_derived(Project(SCENARIO, cfg)))
    reordered = dict(cfg, sources=["src/store/*.py", "src/api/*.py"], docs=list(reversed(cfg["docs"])))
    third = canonical_text(compute_project_derived(Project(SCENARIO, reordered)))
    return [] if first == second == third and first else ["derive changes between runs or with the order of the globs"]


def invariant_derivation_scales_to_a_thousand_capabilities() -> list[str]:
    # req: afd573
    """1000 capabilities in 100 files that import their neighbor: derived in < 5 s (a quadratic derivation takes over 30 s)."""
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        cfg = dict(read_graph_config(repo)["project"], sources=["src/*.py"])  # empty directory: the defaults
        _write_thousand(repo)
        start = time.perf_counter()
        records = compute_project_derived(Project(repo, cfg))
        seconds = time.perf_counter() - start
    calls = sum(r.get("rel") == "calls" for r in records)
    return [] if seconds < 5 and calls == 999 else [f"{seconds:.1f} s and {calls} calls for 1000 capabilities (expected < 5 s and 999)"]


def invariant_check_scales_to_a_thousand_capabilities() -> list[str]:
    # req: afd573
    """Project + check_tags + check_callers + check_bindings over 1000 capabilities: < 5 s in total."""
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        _write_thousand(repo)
        (repo / "instrumentum.json").write_text(json.dumps({"sources": ["src/*.py"]}), encoding="utf-8")
        (repo / "docs").mkdir()
        (repo / "docs/REQUIREMENTS.md").write_text(
            "[req:b00000] The system must compute units · criterion: x · method: T · priority: low · status: active\n",
            encoding="utf-8")
        start = time.perf_counter()
        project = Project(repo)
        check_tags(project)
        check_callers(project)
        check_bindings(project)
        seconds = time.perf_counter() - start
    return [] if seconds < 5 else [f"{seconds:.1f} s for Project, check_tags, check_callers and check_bindings over 1000 capabilities (expected < 5 s)"]


def _distinct_functions(rng: random.Random, n: int) -> str:
    """n structurally different functions: each body chains attribute calls whose names come from a large pool."""
    out = []
    for i in range(n):
        lines = [f"def unit_{i}(a, b, c):"]
        for _ in range(rng.randint(3, 6)):
            names = [f"m{rng.randrange(100000)}" for _ in range(3)]
            lines.append(f"    a = a.{names[0]}(b).{names[1]} + c.{names[2]}(a)")
        lines.append("    return a")
        out.append("\n".join(lines))
    return "\n\n\n".join(out) + "\n"


def invariant_structural_clones_scale_to_a_thousand_functions() -> list[str]:
    # req: d2a46b
    """`clones` over 1000 distinct functions finds no clone and finishes in under 5 s."""
    rng = random.Random(SEED)
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        (repo / "src").mkdir()
        for k in range(10):
            (repo / f"src/m{k}.py").write_text(_distinct_functions(rng, 100), encoding="utf-8")
        (repo / "instrumentum.json").write_text(json.dumps({"sources": ["src/*.py"]}), encoding="utf-8")
        sink = io.StringIO()
        start = time.perf_counter()
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            rc = main(["--repo", str(repo), "clones"])
        seconds = time.perf_counter() - start
    if rc != 0:
        return [f"clones over 1000 distinct functions ended with rc {rc}: {sink.getvalue()[:160]}"]
    return [] if seconds < 5 else [f"{seconds:.1f} s for clones over 1000 functions (expected < 5 s)"]

