# Changelog

Each element has one section. The section shows the **Current state** (read from the system) and a maximum of the **3 latest current changes**, newest first. Cite an ID only in the change that adds, modifies or retires it. `instrumentum check` makes sure that the ID exists. `instrumentum catalog` generates the full catalog, so this file does not keep it. The annotated tags keep the full history.

### Graph order (instrumentum/graph.py)

**Current state:** `instrumentum graph` keeps the stored layer in canonical JSONL (rules 16–20). It derives the other relations from the grammar of `instrumentum.json` or from its defaults. It writes `graph: N nodes, N edges; N failures`. `graph impact` writes the dependents of a change and its `Impact:` digest. With `--tests`, it also writes the tests for the iteration.
**Latest changes:**
- 2026-12-08 · added: `graph impact [--tests] [--commit REV]` (flow `9971fd`). `impact.compute` (`6c6853`), `changes.list` (`6cbc24`), `change-impact.fetch` (`7de27b`) and `tests.list` (`b0e6e8`) use the graph of the parent commit. They give the dependents of a change, its digest and the tests for the iteration (`09c928`, `f0eb04`, ADR-14).
- 2026-12-07 · added: The graph order with its capability IDs (`001843`, ADR-3). `graph-config.read` (`1830e1`) reads only `instrumentum.json`. `project-derived.compute` (`e5766f`) derives requirements, capabilities, flows and tests from the configured grammar, with the by-name calls algorithm.

### Core (instrumentum/report.py, config.py, model.py, adapters/)

**Current state:** Each gate writes one failure line format and one summary line. `instrumentum.json` changes the standard grammar, and the tool rejects unknown keys. Each run has its own project model. The Python adapter uses `ast` and the shell adapter uses the text.
**Latest changes:**
- 2026-12-08 · changed: `config.read` (`52fef0`) accepts `process.impact_commits` (`1c6b0d`).
- 2026-12-08 · changed: `config.read` (`52fef0`) accepts `testing.redundancy`, `brevity`, `files.categories` and `process.sections`. `project.read` (`9a848b`) knows the adopted base version (`982ac5`, ADR-12).
- 2026-12-07 · fixed: `shell-effects.compute` (`ad7c8d`) ignores parameter expansions. Because of this, `${s//>/x}` is not a write (`5e12bf`).

### Gates and tools (instrumentum/gates/, instrumentum/tools/, instrumentum/cli.py)

**Current state:** `check` runs the L1 gates and the L2 gates with the debt ratchet. The L1 gates are spec, testing (also cases without assertions), oracles, hygiene (also expired flags O6) and releases. The L2 gates are trace and flows. `run-tests` judges JUnit XML. The other orders are `evals`, `lint`, `secrets`, `verdict`, `catalog`, `id`, `clones` (L3, rules 5b–5c), `trace` and `runtime` (L3, rules 13–15) and `spec-sync [--check]`. For `lint`, a citation line is not commented-out code. `spec-sync` never shows a withdrawn release. An argument that an order does not define is a usage error. With base v1.2.0 or later, there are more checks:
- The `brevity` summary, and from L2 the `process` summary.
- Loose files and instruction references in `hygiene`.
- Redundant cases in `testing` and `runtime`.
- The `brevity --channel` order.

The `dominance` order uses limited mutation to decide disputed test pairs.
**Latest changes:**
- 2026-12-08 · added: `impact.verify` (`acd201`). With base v1.4.0, `process` fails a branch commit that edits an existing capability or contract without its `Impact:` trailer (`1c6b0d`, rule 27).
- 2026-12-08 · added: `pair-dominance.compute` (`253fed`) and `mutants.list` (`b495b8`), flow `645d0a`. The `dominance` order mutates only the footprint lines of a disputed pair, in a temporary copy. It has a mutant limit and a time budget (`359533`, ADR-13).
- 2026-12-08 · added: The base v1.2.0 gates (ADR-12): `brevity.verify` (`e65ab2`, `317b2a`), `text-brevity.verify` (`f8ebb3`, flow `6601ab`, `37a45a`), `file-categories.verify` (`f3d4d6`, `cf3c56`), `references.verify` (`5bfb57`, `0bd87b`), `instructions.verify` and `review-only.list` (`b6bdf8`, `0dcd71`, `8204df`), `commit-order.verify` (`053131`, `ba66a1`), `redundant-cases.verify` (`5405d1`, `29572c`), `footprints.verify` (`6246c6`, `4e1734`), `summaries.list` (`1969b6`, `982ac5`). `calls.fetch` (`13468e`) also records the source lines that each test case ran (`d7f589`).

### Build, verification and templates (scripts/, tools/, templates/)

**Current state:** `scripts/build` makes a byte-reproducible `instrumentum.pyz`. `scripts/verify` runs each gate offline in rootless containers. It also does a full verification of the example repository with the real images. Its last line is `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. `templates/` contains the files that an adopting project copies.
**Latest changes:**
- 2026-12-10 · changed: The text of `templates/` uses ASD-STE100 Simplified Technical English. `templates/README.es.md` is removed. `templates/README.md` is the only adoption guide (ADR-4).
- 2026-12-08 · changed: Templates and examples adopt base v1.4.0. `templates/AGENTS.md` binds the impact trailer to `process` and makes the iteration on part of the suite review-only.
- 2026-12-08 · changed: Templates and examples adopt base v1.3.0. `templates/AGENTS.md` gets the redundant-tests instruction (`dominance` on a disputed pair only).

### Tests and evaluations (tests/, evals/)

**Current state:** Unit tests and in-process CLI tests for each requirement. Four golden scenarios of the graph order. Seven seeded invariants, with three scale budgets. Example repositories at L2 and L3 in the standard grammar, with their own seeded invariants. Fixtures in Spanish grammar in `tests/test_grammar.py`.
**Latest changes:**
- 2026-12-08 · added: Criterion of v0.7.0, red before the code (`09c928`, `1c6b0d`, `f0eb04`). 13 cases in `tests/test_impact.py`, from workers that did not see the code. 12 deliberate alterations, 12 red.
- 2026-12-08 · changed: A deliberate alteration of the code made each requirement of v0.5.0 and v0.6.0 red (10 of 10). The rule-13 helper case gets back the `flows` summary check that the merge removed. The undecided `dominance` case also covers an exhausted budget.
- 2026-12-08 · added: Criterion of v0.6.0, red before the code (`359533`): 5 integration cases in `tests/test_dominance.py`.

### Documentation (README.md, README.es.md, AGENTS.md, BASE-CONFORMANCE.md, docs/, releases-manifest.json, LICENSE)

**Current state:** Adoption of lex-mechanicum v1.4.0 at L3. The contract and the configuration schema are in `docs/ARCHITECTURE.md`. Requirements and ADR-1 to ADR-14. A general guide for the migration from governance code of each project. MIT license. All text uses ASD-STE100 Simplified Technical English, except `README.es.md`.
**Latest changes:**
- 2026-12-10 · changed: Release v0.7.1 (ADR-4 amended). All documents use ASD-STE100 Simplified Technical English. `README.es.md` is the only Spanish file (ADR-4). `AGENTS.md` gets the language instruction.
- 2026-12-08 · changed: Release v0.7.0 (ADR-14). This repository adopts base v1.4.0. The impact trailer is bound to `process`, and the iteration on part of the suite is review-only.
- 2026-12-08 · changed: Release v0.6.0 (ADR-13). This repository adopts base v1.3.0. `d52240` is retired. The overviews and the contract describe `dominance`.

Retired elements:

- `d52240` (requirement, 2026-12-08): It read mutmut or Stryker reports. Limited mutation dominance `359533` replaces it (ADR-13).
