# Migrating to instrumentum

> Audience: owners of a repository that adopted lex-mechanicum and enforces it today with governance code of its own (traceability checker, graph script, verification script, verdict). The contract is `docs/ARCHITECTURE.md`; requirements and ADRs are `docs/REQUIREMENTS.md`. This guide is documentation only: it changes no behaviour.

## 1. What changes

| Before | After |
|---|---|
| a graph script pinned by sha256 | `tools/instrumentum.pyz`, pinned by sha256 (`tool` key, rule S5); its `graph` order |
| a configuration file of that graph script | the top-level `sources`, `docs`, `tests` and `graph` keys of `instrumentum.json` (no other file is read) |
| a governance script with constants (file lists, vocabularies, caps, field names) | nothing: each constant is a key of `instrumentum.json` (ADR-2) |
| an own verification script | `scripts/verify` from `templates/scripts/verify`, with the variables at its top edited |
| a derive command computing the graph | usually not needed: the grammar derives the graph. `graph.derive_command` still works and its output is validated |
| committed generated documents (catalog, flow map, generated blocks) | none: `instrumentum catalog` prints them on demand (M12) |

What does not change: the base (§0–§16), the format of your tags, requirements, flows and debt (your grammar is kept through configuration), the stored graph file and its JSONL format, and an offline, containerized `scripts/verify` ending in a two-state verdict.

What is stricter: unknown keys in `instrumentum.json` are an error (rc 2), so a typo never disables a gate. Run `instrumentum check` once after writing the file.

Output to adapt in your own filters: failure lines are `[FAIL] [rule N] OBJECT: expected E; observed O; action: A` (stderr), summaries `== SUMMARY NAME: N OK, N FAIL, N SKIP ==` (stdout), the graph line `graph: N nodes, N edges; N failures`, errors `instrumentum: MESSAGE`, and the verdict `VERIFIED (Ln)` / `UNVERIFIED (Ln)`.

## 2. Steps

1. **Branch** from `main`; no push or merge to `main` without the owner.
2. **Pin the tool:** copy `instrumentum.pyz` to `tools/instrumentum.pyz` and add the `tool` key (§4).
3. **Write `instrumentum.json`** (§3). Run `python3 tools/instrumentum.pyz check` next to your own checker on the clean tree and under a few deliberate alterations (an untagged function, a wrong effect, an unknown requirement, a stale debt entry): both must find the same defects. Write each difference down and resolve it (configuration, debt with a reason, or a real defect your checker missed).
4. **Verification:** copy `templates/scripts/verify` over your script and edit only its variables (`INSTRUMENTUM`, `IMG`, image digests, `RUFF_PATHS`, `SHELL_FILES`, `TEST_CMD`). Steps that are specific to your project go in `CONTAINER_STEPS` (offline, read-only tree) or, when they need the host (a test against real infrastructure, for example), in `HOST_STEPS`; each prints `== SUMMARY NAME: …` lines that reach `verdict`. A new NAME is listed in `verify.extra_summaries`; a step that replaces a built-in gate (for example your own golden scenarios as `evals`) prints that gate's name and the gate goes in `SKIP_GATES`. Golden scenarios that only need your program run by instrumentum itself with `evals.command`.
5. **Tests in shell:** `run-tests` judges JUnit XML for any language. Have your test helper write one JUnit file per suite with `templates/test/junit.sh` (§3.3) and set `TEST_CMD` to run the suites and pass the files with `--junit`.
6. **Delete** your governance scripts and their tests (a commit with your oracle-authorization trailer, because the tests are protected), the graph script and its configuration file, and committed generated documents.
7. **Templates:** compare `templates/AGENTS.md`, `templates/BASE-CONFORMANCE.md`, `templates/Containerfile.verify` and `templates/README.md` with your files and adopt what you lack. Line 1 of the governed documents stays the `Mandatory-Base` header.
8. **Verify:** `scripts/verify` must end in `VERIFIED (Ln)` (check the verdict line and the exit code, never a piped tail). Update the conformance document (pinned tool, version, sha256, gaps) in the same change.

## 3. Mapping your conventions to keys

### 3.1 Files and documents

| Convention | Key |
|---|---|
| list of tagged source files (any mix of Python and shell; other files may carry block tags) | `sources` (globs) |
| documents with flows and requirements | `docs` |
| test files | `tests`, and `testing.dir` for the built-in runner |
| governed documents (agents, conformance, spec copy, requirements, architecture, changelog) | `documents.*` |
| documents that must list `high` capabilities (rule 4) | `documents.overview` |
| documents that must exist | `documents.required` |
| protected oracle paths and the authorization trailer | `oracles.protected`, `oracles.requirements`, `oracles.trailer` |

### 3.2 Grammar

| Convention | Key |
|---|---|
| field names of the second tag line in another language | `grammar.fields` (canonical name → your word) |
| importance and effects words | `grammar.importance`, `grammar.effects` |
| the `type` values exempt from flows | `grammar.public_surface` |
| a verb list kept in a document line | `grammar.verbs_from` (`file` and `pattern` with the comma list in group 1) |
| summaries must not name files or paths | `grammar.summary_forbid` (a regex) |
| requirements as a Markdown table | `grammar.requirements` with `format: "table"`, `section` and `columns` |
| flow field names and step separators | `grammar.flows.fields` (spans split on `,`, `->`, `->?`, `→`) |
| tests or flow files citing `# fl: ID` | `grammar.flow_citation` |
| shell effects inference | `rules.effects.shell: true` |
| tests that name what they test instead of reaching it through calls (shell suites) | `rules.bindings: "mention"` |
| callers required only for tagged units | `rules.callers: "tagged"` |
| near-identical summaries (rule 5a) | `rules.intent_similarity` |
| external dependencies table matched to `ext:` graph nodes | `rules.externals` |

### 3.3 Tests, debt and conformance

| Convention | Key |
|---|---|
| shell test files with case blocks | `testing.dialect: "shell-cases"`, `testing.case_pattern` (for example `^caso\s`), `testing.runner: "junit"` |
| the word your shell suites use to check | `testing.assertion` (a regex; default `check`, `assert*`, `fail`) |
| caps per requirement, complexity, table rows, time | `testing.max_cases`, `max_ccn`, `max_rows`, `unit_ms` |
| a debt file `kind<TAB>key<TAB>reason` | `debt.format: "tsv"`, `debt.file`, and `debt.kinds` (your word → canonical kind) |
| conformance rows and states in another language | `conformance.rows`, `conformance.states` |
| changelog labels | `changelog.state`, `.changes`, `.retired`, `.forbidden` |

`templates/test/junit.sh` gives shell suites two functions: `junit_case NAME MS [fail|skip MESSAGE]` records one case (passing when only NAME and MS are given), `junit_write FILE SUITE` writes the JUnit XML. Call `junit_case` where your helper closes a case and `junit_write` at the end of the suite.

## 4. Pinning and updating instrumentum

Pin (first time):

1. Choose a published release listed in `releases-manifest.json` of the instrumentum repository (`sha256_12`, `breaking`, `migration_notes`). Only trust a tag that is in the manifest with the same hash and whose annotated message is `vX.Y.Z sha256:<12 hex>`.
2. Copy the artifact from that tag to `tools/instrumentum.pyz` (for example `git -C <clone> show vX.Y.Z:instrumentum.pyz > tools/instrumentum.pyz`).
3. Compute the hash: the first 12 hex of `sha256sum tools/instrumentum.pyz`; it must equal the manifest's `sha256_12`.
4. Declare it:

```json
"tool": {"path": "tools/instrumentum.pyz", "sha256_12": "<12 hex>", "version": "X.Y.Z",
         "repo": "https://github.com/diazluis2007/instrumentum-mechanicum.git"}
```

5. `check` fails with `[rule S5]` if the file is missing or its hash differs. Never edit the artifact; update it.
6. Name the tool, its version and hash in the conformance document (the «Pinned tool (S5)» line of `templates/BASE-CONFORMANCE.md`).

Update:

1. Run `python3 tools/instrumentum.pyz spec-sync` (with network, outside `scripts/verify`). It reports new releases of the base and, with `tool.repo`/`tool.version`, of instrumentum: a version counts only if it is greater, has a published tag, is in the remote manifest and its file at the tag has the manifest's `sha256_12`. Exit code 1 means new releases, 0 up to date, 2 unreadable remote. It writes nothing.
2. Read the new entry's `migration_notes` and `breaking` flag.
3. Copy the new artifact, update `tool.sha256_12` and `tool.version`, run `scripts/verify`, and log the evaluation (adopted or rejected, with reasoning) in the base release log of the conformance document (rule 23, §16.2).

## 5. What has no equivalent yet

| Check | Status | What to do |
|---|---|---|
| behavioural clones (5c) of non-Python code | L3, later (`cabfdf`) | `clones` covers Python (5b, 5c) and shell (5b); for other languages keep your own check as a project step and put `clones` in `SKIP_GATES` |
| runtime flow audit (rules 13–15) for non-Python code | L3 for Python since v0.4.0 (`trace`, `runtime`); other languages later (`cabfdf`) | keep your own audit as a project step printing `== SUMMARY runtime: …` and put `runtime` in `SKIP_GATES` |
| committed generated documents | not produced by design (M12) | `instrumentum catalog` on demand |

## From grafo.py

`grafo-mechanicum` is retired (its ADR-7): `grafo.py` became the `graph` order of instrumentum. Run side by side on the same repository, `summary`, `derive`, `neighbors`, `fmt --check` and `check` give the same output, except the line of `check`.

| grafo.py | instrumentum |
|---|---|
| `python3 tools/grafo.py [--repo DIR] SUB …` | `python3 tools/instrumentum.pyz [--repo DIR] graph SUB …` (same subcommands and options) |
| `grafo.json`: `stored`, `derive_command`, `timeout` | `instrumentum.json`: `graph.stored`, `graph.derive_command`, `graph.timeout` |
| `grafo.json`: `sources`, `docs`, `tests` | the top-level `sources`, `docs`, `tests` of `instrumentum.json` (also used by the other gates) |
| `check` prints `grafo X.Y.Z: N nodes, N edges; N failures` | `graph: N nodes, N edges; N failures` |
| the pinned `grafo.py` (version, sha256 and repository in the conformance document) | the `tool` key of `instrumentum.json` (§4) |

Steps: pin instrumentum (§4); move the keys of `grafo.json` into `instrumentum.json` and delete `grafo.json`; replace `grafo.py` calls in scripts, hooks and documents (`AGENTS.md`, the conformance document); compare `graph summary` and `graph check` with the old output on the same commit; delete `grafo.py`. `docs/project-graph.jsonl` and `.gitattributes` stay as they are: the format is the same.
