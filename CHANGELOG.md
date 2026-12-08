# Changelog

One section per element: **Current state** (read from the system) and at most the **3 latest current changes**, newest first. An ID is cited only in the change that adds, modifies or retires it; `instrumentum check` verifies that it exists. The full catalog is generated (`instrumentum catalog`), never kept here. The full history lives in the annotated tags.

### Graph order (instrumentum/graph.py)

**Current state:** `instrumentum graph` keeps the stored layer in canonical JSONL (rules 16–20), derives the rest from the grammar of `instrumentum.json` (or its defaults) and prints `graph: N nodes, N edges; N failures`; `graph impact` prints the dependents of a change, its `Impact:` digest and, with `--tests`, the tests to iterate on.
**Latest changes:**
- 2026-12-08 · added: `graph impact [--tests] [--commit REV]` (flow `9971fd`): `impact.compute` (`6c6853`), `changes.list` (`6cbc24`), `change-impact.fetch` (`7de27b`) and `tests.list` (`b0e6e8`) give the dependents of a change from the parent's graph, its digest and the tests to iterate on (`09c928`, `f0eb04`, ADR-14).
- 2026-12-07 · added: the graph order with its capability IDs (`001843`, ADR-3); `graph-config.read` (`1830e1`) reads only `instrumentum.json`; `project-derived.compute` (`e5766f`) derives requirements, capabilities, flows and tests from the configured grammar with the by-name calls algorithm.

### Core (instrumentum/report.py, config.py, model.py, adapters/)

**Current state:** one failure line and one summary line for every gate; `instrumentum.json` over the standard grammar with unknown keys rejected; a per-run project model; Python adapter by `ast` and shell adapter by text.
**Latest changes:**
- 2026-12-08 · changed: `config.read` (`52fef0`) accepts `process.impact_commits` (`1c6b0d`).
- 2026-12-08 · changed: `config.read` (`52fef0`) accepts `testing.redundancy`, `brevity`, `files.categories` and `process.sections`; `project.read` (`9a848b`) knows the adopted base version (`982ac5`, ADR-12).
- 2026-12-07 · fixed: `shell-effects.compute` (`ad7c8d`) ignores parameter expansions, so `${s//>/x}` is no write (`5e12bf`).

### Gates and tools (instrumentum/gates/, instrumentum/tools/, instrumentum/cli.py)

**Current state:** `check` runs the L1 gates (spec, testing with cases without assertions, oracles, hygiene with expired flags O6, releases) and the L2 gates (trace, flows) with the debt ratchet; `run-tests` judges JUnit XML; `evals`, `lint` (citation lines are not commented-out code), `secrets`, `verdict`, `catalog`, `id`, `clones` (L3, rules 5b–5c), `trace` and `runtime` (L3, rules 13–15) and `spec-sync [--check]` (never offering a withdrawn release); an argument an order does not define is a usage error. With base v1.2.0 or later: `brevity` and, from L2, `process` summaries, loose files and instruction references in `hygiene`, redundant cases in `testing` and `runtime`, and the `brevity --channel` order. The `dominance` order decides disputed test pairs by bounded mutation.
**Latest changes:**
- 2026-12-08 · added: `impact.verify` (`acd201`): with base v1.4.0, `process` fails a branch commit that edits an existing capability or contract without its `Impact:` trailer (`1c6b0d`, rule 27).
- 2026-12-08 · added: `pair-dominance.compute` (`253fed`) and `mutants.list` (`b495b8`), flow `645d0a`: the `dominance` order mutates only a disputed pair's footprint lines in a temporary copy, within a mutant cap and a time budget (`359533`, ADR-13).
- 2026-12-08 · added: the base v1.2.0 gates (ADR-12): `brevity.verify` (`e65ab2`, `317b2a`), `text-brevity.verify` (`f8ebb3`, flow `6601ab`, `37a45a`), `file-categories.verify` (`f3d4d6`, `cf3c56`), `references.verify` (`5bfb57`, `0bd87b`), `instructions.verify` and `review-only.list` (`b6bdf8`, `0dcd71`, `8204df`), `commit-order.verify` (`053131`, `ba66a1`), `redundant-cases.verify` (`5405d1`, `29572c`), `footprints.verify` (`6246c6`, `4e1734`), `summaries.list` (`1969b6`, `982ac5`); `calls.fetch` (`13468e`) also records the source lines each test case ran (`d7f589`).

### Build, verification and templates (scripts/, tools/, templates/)

**Current state:** `scripts/build` makes a byte-reproducible `instrumentum.pyz`; `scripts/verify` runs every gate offline in rootless containers, verifies the example repository end to end with the real images and ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`; `templates/` holds what an adopting project copies.
**Latest changes:**
- 2026-12-08 · changed: templates and examples adopt base v1.4.0; `templates/AGENTS.md` binds the impact trailer to `process` and scoped iteration as review-only.
- 2026-12-08 · changed: templates and examples adopt base v1.3.0; `templates/AGENTS.md` gains the redundant-tests instruction (`dominance` on a disputed pair only).
- 2026-12-08 · changed: templates and both examples adopt base v1.2.0: gate bindings in `templates/AGENTS.md`, brevity and loose-file instructions, `## Allowed redundant tests (§7.1)` and the new bindings in `templates/BASE-CONFORMANCE.md`, file categories in the examples.

### Tests and evaluations (tests/, evals/)

**Current state:** unit and in-process CLI tests per requirement; four golden scenarios of the graph order; seven seeded invariants including three scale budgets; example repositories at L2 and L3 in the standard grammar with their own seeded invariants, and Spanish-grammar fixtures in `tests/test_grammar.py`.
**Latest changes:**
- 2026-12-08 · added: criterion of v0.7.0, red before producing (`09c928`, `1c6b0d`, `f0eb04`): 13 cases in `tests/test_impact.py`, written by workers that did not see the code; 12 deliberate alterations, 12 red.
- 2026-12-08 · changed: every requirement of v0.5.0 and v0.6.0 turned red by a deliberate alteration of its code (10 of 10); the rule-13 helper case regains the `flows` summary check lost in the merge; the `dominance` undecided case also covers an exhausted budget.
- 2026-12-08 · added: criterion of v0.6.0, red before producing (`359533`): 5 integration cases in `tests/test_dominance.py`.

### Documentation (README.md, README.es.md, AGENTS.md, BASE-CONFORMANCE.md, docs/, releases-manifest.json, LICENSE)

**Current state:** adoption of lex-mechanicum v1.4.0 at L3; contract and configuration schema in `docs/ARCHITECTURE.md`; requirements and ADR-1 to ADR-14; generic migration guide from per-project governance; MIT license.
**Latest changes:**
- 2026-12-08 · changed: release v0.7.0 (ADR-14); this repository adopts base v1.4.0: impact trailer bound to `process`, scoped iteration review-only.
- 2026-12-08 · changed: release v0.6.0 (ADR-13); this repository adopts base v1.3.0; `d52240` retired; `dominance` documented in the overviews and the contract.
- 2026-12-08 · changed: release v0.5.0 (ADR-12); this repository adopts base v1.2.0: gate bindings and brevity and loose-file instructions in `AGENTS.md`, `docs/audits/`, file categories, 8 redundant test pairs as debt, 21 brevity findings fixed.

Retired elements:

- `d52240` (requirement, 2026-12-08): reading mutmut or Stryker reports; replaced by bounded mutation dominance `359533` (ADR-13).
