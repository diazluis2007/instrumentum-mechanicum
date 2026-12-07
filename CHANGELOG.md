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

**Current state:** `check` runs the L1 gates (spec, testing with cases without assertions, oracles, hygiene with expired flags O6, releases) and the L2 gates (trace, flows) with the debt ratchet; `run-tests` judges JUnit XML; `evals`, `lint`, `secrets`, `verdict`, `catalog`, `id` and `spec-sync`.
**Latest changes:**
- 2026-12-07 · fixed: `cli.orchestrate` (`e0bd8c`) takes every value after an option, so `run-tests --junit A.xml B.xml` (a glob) works as documented (`1341c2`).
- 2026-12-07 · changed: `evals.orchestrate` (`1967f5`) runs golden scenarios against the project's program with `evals.command` (`ab18fe`).
- 2026-12-07 · changed: `testing-effort.verify` fails test cases without assertions, counted by `ast` in Python and by the `testing.assertion` regex in shell, with the debt kind `no-assert` (`dc5a17`, ADR-7).

### Build, verification and templates (scripts/, tools/, templates/)

**Current state:** `scripts/build` makes a byte-reproducible `instrumentum.pyz`; `scripts/verify` runs every gate offline in rootless containers and ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`; `templates/` holds what an adopting project copies.
**Latest changes:**
- 2026-12-07 · fixed: shellcheck runs with `-P SCRIPTDIR` in `scripts/verify` and its template, so relative `source` lines are followed.
- 2026-12-07 · added: the verification template runs the project's own steps (`CONTAINER_STEPS`, `HOST_STEPS`) and lets it replace built-in gates (`SKIP_GATES`), with its tags (`e471db`, `a18ef5`, `b45e7f`, `a03709`, `4e7c09`).
- 2026-12-07 · added: `templates/test/junit.sh`, JUnit XML for shell test suites (`90c0e5`).

### Tests and evaluations (tests/, evals/)

**Current state:** unit and in-process CLI tests per requirement; four golden scenarios of the graph order; six seeded invariants including two scale budgets; example repositories for the standard and the Spanish grammar.
**Latest changes:**
- 2026-12-07 · added: criterion of v0.1.0, red before producing, written by workers that did not read the implementation; every requirement put to the test with deliberate alterations.

### Documentation (README.md, README.es.md, AGENTS.md, BASE-CONFORMANCE.md, docs/, releases-manifest.json, LICENSE)

**Current state:** adoption of lex-mechanicum v1.1.0 at L2; contract and configuration schema in `docs/ARCHITECTURE.md`; requirements and ADR-1 to ADR-7; generic migration guide from per-project governance; MIT license.
**Latest changes:**
- 2026-12-07 · added: `templates/README.es.md`, the Spanish adoption guide, linked from both overviews; the guide gains the shell JUnit template and the link to the migration guide (ADR-4 amended).
- 2026-12-07 · added: first version of every document.

Retired elements: none.
