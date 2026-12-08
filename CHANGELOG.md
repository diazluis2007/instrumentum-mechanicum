# Changelog

One section per element: **Current state** (read from the system) and at most the **3 latest current changes**, newest first. An ID is cited only in the change that adds, modifies or retires it; `instrumentum check` verifies that it exists. The full catalog is generated (`instrumentum catalog`), never kept here. The full history lives in the annotated tags.

### Graph order (instrumentum/graph.py)

**Current state:** `instrumentum graph` keeps the stored layer in canonical JSONL (rules 16–20), derives the rest from the grammar of `instrumentum.json` (or its defaults) and prints `graph: N nodes, N edges; N failures`.
**Latest changes:**
- 2026-12-07 · added: the graph order with its capability IDs (`001843`, ADR-3); `graph-config.read` (`1830e1`) reads only `instrumentum.json`; `project-derived.compute` (`e5766f`) derives requirements, capabilities, flows and tests from the configured grammar with the by-name calls algorithm.

### Core (instrumentum/report.py, config.py, model.py, adapters/)

**Current state:** one failure line and one summary line for every gate; `instrumentum.json` over the standard grammar with unknown keys rejected; a per-run project model; Python adapter by `ast` and shell adapter by text.
**Latest changes:**
- 2026-12-08 · changed: `config.read` (`52fef0`) accepts `testing.redundancy`, `brevity`, `files.categories` and `process.sections`; `project.read` (`9a848b`) knows the adopted base version (`982ac5`, ADR-12).
- 2026-12-07 · fixed: `shell-effects.compute` (`ad7c8d`) ignores parameter expansions, so `${s//>/x}` is no write (`5e12bf`).
- 2026-12-07 · added: `summary.emit` (`566a5e`), `config.read` (`52fef0`), `project.read` (`9a848b`), Python adapter (`7aad7d`, `a6c18b`, `a4c1f7`, `1714dc`) and shell adapter (`3ff7fa`, `e8282b`, `ad7c8d`, `234f83`) (`03438d`, `050c63`).

### Gates and tools (instrumentum/gates/, instrumentum/tools/, instrumentum/cli.py)

**Current state:** `check` runs the L1 gates (spec, testing with cases without assertions, oracles, hygiene with expired flags O6, releases) and the L2 gates (trace, flows) with the debt ratchet; `run-tests` judges JUnit XML; `evals`, `lint` (citation lines are not commented-out code), `secrets`, `verdict`, `catalog`, `id`, `clones` (L3, rules 5b–5c), `trace` and `runtime` (L3, rules 13–15) and `spec-sync [--check]` (never offering a withdrawn release); an argument an order does not define is a usage error. With base v1.2.0 or later: `brevity` and, from L2, `process` summaries, loose files and instruction references in `hygiene`, redundant cases in `testing` and `runtime`, and the `brevity --channel` order.
**Latest changes:**
- 2026-12-08 · added: the base v1.2.0 gates (ADR-12): `brevity.verify` (`e65ab2`, `317b2a`), `text-brevity.verify` (`f8ebb3`, flow `6601ab`, `37a45a`), `file-categories.verify` (`f3d4d6`, `cf3c56`), `references.verify` (`5bfb57`, `0bd87b`), `instructions.verify` and `review-only.list` (`b6bdf8`, `0dcd71`, `8204df`), `commit-order.verify` (`053131`, `ba66a1`), `redundant-cases.verify` (`5405d1`, `29572c`), `footprints.verify` (`6246c6`, `4e1734`), `summaries.list` (`1969b6`, `982ac5`); `calls.fetch` (`13468e`) also records the source lines each test case ran (`d7f589`).
- 2026-12-07 · added: the `trace` and `runtime` orders (`13468e`, `9a57ca`, flow `30a44a`): calls recorded per test case by a profiler (subprocesses included), rule 13 with observed callers, rule 14 boundary-only mocks, rule 15 span audit (`d7f589`, `0f8b85`, ADR-11); at L3 `check` leaves rule 13 callers to `runtime`.
- 2026-12-07 · added: the `clones` order (`2916ad`, `7ff8e9`, flow `eab918`): structural clones of Python and shell units and behavioural clones of pure annotated Python functions, with the verifier's allow list (`d2a46b`, `d33e7f`, ADR-10).

### Build, verification and templates (scripts/, tools/, templates/)

**Current state:** `scripts/build` makes a byte-reproducible `instrumentum.pyz`; `scripts/verify` runs every gate offline in rootless containers, verifies the example repository end to end with the real images and ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`; `templates/` holds what an adopting project copies.
**Latest changes:**
- 2026-12-08 · changed: templates and both examples adopt base v1.2.0: gate bindings in `templates/AGENTS.md`, brevity and loose-file instructions, `## Allowed redundant tests (§7.1)` and the new bindings in `templates/BASE-CONFORMANCE.md`, file categories in the examples.
- 2026-12-07 · added: at L3 the template runs the tests again under `trace` and then `runtime`; `scripts/verify` runs both, and `example.verify` (`b76f7e`) verifies `evals/examples/minimal-l2` and the new `minimal-l3` (`33a316`).
- 2026-12-07 · added: `scripts/verify` runs `clones` (summary required); the template runs it at L3; `templates/BASE-CONFORMANCE.md` gains `## Allowed clones (rule 5)`.

### Tests and evaluations (tests/, evals/)

**Current state:** unit and in-process CLI tests per requirement; four golden scenarios of the graph order; seven seeded invariants including three scale budgets; example repositories at L2 and L3 in the standard grammar with their own seeded invariants, and Spanish-grammar fixtures in `tests/test_grammar.py`.
**Latest changes:**
- 2026-12-08 · changed: the 21 redundant pairs of the debt list are gone (§7.1): cases that ran the same code with other data are now one table case each, and a case dominated by another is deleted; 188 → 173 cases, same requirements covered.
- 2026-12-08 · added: criterion of v0.5.0, red before producing (`982ac5`, `317b2a`, `37a45a`, `cf3c56`, `0bd87b`, `8204df`, `ba66a1`, `29572c`, `4e1734`): 23 cases in `tests/test_base120.py` on a fixture that declares base v1.2.0.
- 2026-12-07 · added: criterion of v0.4.0, red before producing (`d7f589`, `0f8b85`, `33a316`); running `runtime` on this repository refined it three times (attribution per test case and inherited by subprocesses, a flow's cases are those that observe all its unconditional spans, self-calls are no span) and added graph add-node and neighbors tests.

### Documentation (README.md, README.es.md, AGENTS.md, BASE-CONFORMANCE.md, docs/, releases-manifest.json, LICENSE)

**Current state:** adoption of lex-mechanicum v1.2.0 at L3; contract and configuration schema in `docs/ARCHITECTURE.md`; requirements and ADR-1 to ADR-12; generic migration guide from per-project governance; MIT license.
**Latest changes:**
- 2026-12-08 · changed: release v0.5.0 (ADR-12); this repository adopts base v1.2.0: gate bindings and brevity and loose-file instructions in `AGENTS.md`, `docs/audits/`, file categories, 8 redundant test pairs as debt, 21 brevity findings fixed.
- 2026-12-07 · changed: release v0.4.0; this repository declares L3 (ADR-11, ADR-6 superseded) and its spans were corrected from the observed calls (`af28e7`, `e9ed6c`, `c6b8b1`); the allowed clone is gone (the scripts no longer match).
- 2026-12-07 · changed: release v0.3.0 (ADR-10); M2 meets; one allowed clone (`scripts/verify` and its template); overviews, adoption guide and migration guide document `clones`.

Retired elements: none.
