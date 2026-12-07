# Changelog

One section per element: **Current state** (read from the system) and at most the **3 latest current changes**, newest first. An ID is cited only in the change that adds, modifies or retires it; `instrumentum check` verifies that it exists. The full catalog is generated (`instrumentum catalog`), never kept here. The full history lives in the annotated tags.

### Graph order (instrumentum/graph.py)

**Current state:** `instrumentum graph` keeps the stored layer in canonical JSONL (rules 16–20), derives the rest from the grammar of `instrumentum.json` (or its defaults) and prints `graph: N nodes, N edges; N failures`.
**Latest changes:**
- 2026-12-07 · added: the graph order with its capability IDs (`001843`, ADR-3); `graph-config.read` (`1830e1`) reads only `instrumentum.json`; `project-derived.compute` (`e5766f`) derives requirements, capabilities, flows and tests from the configured grammar with the by-name calls algorithm.

### Core (instrumentum/report.py, config.py, model.py, adapters/)

**Current state:** one failure line and one summary line for every gate; `instrumentum.json` over the standard grammar with unknown keys rejected; a per-run project model; Python adapter by `ast` and shell adapter by text.
**Latest changes:**
- 2026-12-07 · fixed: `shell-effects.compute` (`ad7c8d`) ignores parameter expansions, so `${s//>/x}` is no write (`5e12bf`).
- 2026-12-07 · added: `summary.emit` (`566a5e`), `config.read` (`52fef0`), `project.read` (`9a848b`), Python adapter (`7aad7d`, `a6c18b`, `a4c1f7`, `1714dc`) and shell adapter (`3ff7fa`, `e8282b`, `ad7c8d`, `234f83`) (`03438d`, `050c63`).

### Gates and tools (instrumentum/gates/, instrumentum/tools/, instrumentum/cli.py)

**Current state:** `check` runs the L1 gates (spec, testing with cases without assertions, oracles, hygiene with expired flags O6, releases) and the L2 gates (trace, flows) with the debt ratchet; `run-tests` judges JUnit XML; `evals`, `lint` (citation lines are not commented-out code), `secrets`, `verdict`, `catalog`, `id`, `clones` (L3, rules 5b–5c) and `spec-sync [--check]` (never offering a withdrawn release); an argument an order does not define is a usage error.
**Latest changes:**
- 2026-12-07 · added: the `clones` order (`2916ad`, `7ff8e9`, flow `eab918`): structural clones of Python and shell units and behavioural clones of pure annotated Python functions, with the verifier's allow list (`d2a46b`, `d33e7f`, ADR-10).
- 2026-12-07 · added: test layers in `testing-effort.verify` (`2b94ae`) and `tests.orchestrate` (`e12f20`) (`331777`); base granularity in `granularity.verify` (`24c9b9`) (`1673f5`); `verdict.emit` (`b5dddf`) prints debt and planned requirements and never certifies L3 without `clones` and `runtime` (`bc3870`, `36391d`, ADR-9).
- 2026-12-07 · added: `upstream.fetch` (`d82b68`) skips manifest entries marked `"withdrawn": true` and `releases.verify` (`9680c5`) rejects a non-boolean `withdrawn` and a withdrawn current version (`0a68e3`).

### Build, verification and templates (scripts/, tools/, templates/)

**Current state:** `scripts/build` makes a byte-reproducible `instrumentum.pyz`; `scripts/verify` runs every gate offline in rootless containers, verifies the example repository end to end with the real images and ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`; `templates/` holds what an adopting project copies.
**Latest changes:**
- 2026-12-07 · added: `scripts/verify` runs `clones` (summary required); the template runs it at L3; `templates/BASE-CONFORMANCE.md` gains `## Allowed clones (rule 5)`.
- 2026-12-07 · added: `templates/hooks/pre-commit` with `staged-secrets.verify` (`027adb`, `b45324`); `scripts/verify` and its template show the `[SKIP]` lines (`bc3870`).
- 2026-12-07 · fixed: `example.verify` (`b76f7e`) verifies a fresh copy of `evals/examples/minimal-l2` with the built artifact and the real pinned images (`be7b3e`); `templates/BASE-CONFORMANCE.md` starts with the `Mandatory-Base` line that rule 22 compares, carries the base's M1–M16 titles and a tag-granularity line (§16.1); the adoption guide gives the download commands, the `main` branch, `hooks` for functions only outside code calls and the `evals/` needed from L2.

### Tests and evaluations (tests/, evals/)

**Current state:** unit and in-process CLI tests per requirement; four golden scenarios of the graph order; seven seeded invariants including three scale budgets; an example repository in the standard grammar with its own seeded invariants, and Spanish-grammar fixtures in `tests/test_grammar.py`.
**Latest changes:**
- 2026-12-07 · added: criterion of v0.3.0, red before producing (`d2a46b`, `d33e7f`): 9 cases and a scale invariant (1000 functions under 5 s); running `clones` here found a false behavioural clone (a constant answer to every generated input), now excluded by the criterion.
- 2026-12-07 · added: criterion of v0.2.0, red before producing (`331777`, `1673f5`, `bc3870`, `36391d`, `b45324`): 12 cases; the hook was also run by hand against the real gitleaks image, which blocked a staged token.

### Documentation (README.md, README.es.md, AGENTS.md, BASE-CONFORMANCE.md, docs/, releases-manifest.json, LICENSE)

**Current state:** adoption of lex-mechanicum v1.1.0 at L2; contract and configuration schema in `docs/ARCHITECTURE.md`; requirements and ADR-1 to ADR-10; generic migration guide from per-project governance; MIT license.
**Latest changes:**
- 2026-12-07 · changed: release v0.3.0 (ADR-10); M2 meets; one allowed clone (`scripts/verify` and its template); overviews, adoption guide and migration guide document `clones`.
- 2026-12-07 · changed: release v0.2.0 (ADR-9); `docs/MIGRATION.md` gains «From grafo.py» (grafo-mechanicum is retired in favour of `instrumentum graph`); configuration schema, contract and adoption guide document layers, granularity, `[SKIP]` lines, L3 and the pre-commit hook.
- 2026-12-07 · changed: release v0.1.3; `v0.1.1`, published by mistake on the commit of 0.1.0, is withdrawn in `releases-manifest.json`; the publishing steps tag the merged commit of `main`.

Retired elements: none.
