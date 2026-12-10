# Migrating to instrumentum

> This guide is for owners of a repository that adopted lex-mechanicum. These repositories enforce the base with their own governance code: a traceability checker, a graph script, a verification script and a verdict. The contract is in `docs/ARCHITECTURE.md`. The requirements and the ADRs are in `docs/REQUIREMENTS.md`. This guide is only documentation. It does not change behaviour.

## 1. What changes

| Before | After |
|---|---|
| A graph script, pinned by sha256 | `tools/instrumentum.pyz`, pinned by sha256 (`tool` key, rule S5), and its `graph` order |
| A configuration file of that graph script | The top-level `sources`, `docs`, `tests` and `graph` keys of `instrumentum.json`. The tool reads no other file |
| A governance script with constants (file lists, vocabularies, limits, field names) | Nothing. Each constant is a key of `instrumentum.json` (ADR-2) |
| Your own verification script | `scripts/verify` from `templates/scripts/verify`. Edit only the variables at its top |
| A derive command that calculates the graph | Usually not necessary, because the grammar derives the graph. `graph.derive_command` continues to work, and the tool validates its output |
| Committed generated documents (catalog, flow map, generated blocks) | None. `instrumentum catalog` writes them on demand (M12) |

These items do not change:

- The base (§0–§16).
- The format of your tags, requirements, flows and debt. The configuration keeps your grammar.
- The stored graph file and its JSONL format.
- An offline `scripts/verify` in containers, with a verdict that has two states.

This item is stricter: An unknown key in `instrumentum.json` is an error (rc 2). Because of this, a typing error never disables a gate. After you write the file, run `instrumentum check` one time.

If your own filters read the output, adapt them to these lines:

- Failure line (stderr): `[FAIL] [rule N] OBJECT: expected E; observed O; action: A`.
- Summary line (stdout): `== SUMMARY NAME: N OK, N FAIL, N SKIP ==`.
- Graph line: `graph: N nodes, N edges; N failures`.
- Error line: `instrumentum: MESSAGE`.
- Verdict: `VERIFIED (Ln)` or `UNVERIFIED (Ln)`.

## 2. Steps

1. **Branch:** Make a branch from `main`. Do not push or merge to `main` without the owner.
2. **Pin the tool:** Copy `instrumentum.pyz` to `tools/instrumentum.pyz`. Add the `tool` key (§4).
3. **Write `instrumentum.json`** (§3).
   - Run `python3 tools/instrumentum.pyz check` and your own checker on the clean tree.
   - Also run the two checkers after some deliberate alterations: an untagged function, an incorrect effect, an unknown requirement and a stale debt entry.
   - The two checkers must find the same defects. Write down each difference.
   - Correct each difference with configuration, with a debt entry and a reason, or as a real defect that your checker did not find.
4. **Verification:** Copy `templates/scripts/verify` over your script.
   - Edit only its variables: `INSTRUMENTUM`, `IMG`, image digests, `RUFF_PATHS`, `SHELL_FILES` and `TEST_CMD`.
   - Put the steps of your project in `CONTAINER_STEPS`. These steps run offline, on a read-only tree.
   - If a step must use the host, put it in `HOST_STEPS`. An example is a test against real infrastructure.
   - Each step writes `== SUMMARY NAME: …` lines. `verdict` reads them. Write each new NAME in `verify.extra_summaries`.
   - A step can replace a built-in gate, for example your own golden scenarios as `evals`. This step writes the name of that gate. Put the gate in `SKIP_GATES`.
   - If golden scenarios only run your program, instrumentum can run them with `evals.command`.
5. **Tests in shell:** `run-tests` judges JUnit XML for all languages. Make your test helper write one JUnit file for each suite with `templates/test/junit.sh` (§3.3). Set `TEST_CMD` to run the suites and to give the files with `--junit`.
6. **Delete** these items:
   - Your governance scripts and their tests. The tests are protected, so this commit must have your oracle-authorization trailer.
   - The graph script and its configuration file.
   - Committed generated documents.
7. **Templates:** Compare `templates/AGENTS.md`, `templates/BASE-CONFORMANCE.md`, `templates/Containerfile.verify` and `templates/README.md` with your files. Adopt the items that you do not have. Line 1 of the governed documents stays the `Mandatory-Base` header.
8. **Verify:** `scripts/verify` must write `VERIFIED (Ln)`. Read the verdict line and the exit code. Do not send the output to `tail`. In the same change, update the conformance document: pinned tool, version, sha256 and gaps.

## 3. Mapping your conventions to keys

### 3.1 Files and documents

| Convention | Key |
|---|---|
| List of tagged source files. Python and shell can be mixed. Other files can have block tags | `sources` (globs) |
| Documents with flows and requirements | `docs` |
| Test files | `tests`, and `testing.dir` for the built-in runner |
| Governed documents (agents, conformance, spec copy, requirements, architecture, changelog) | `documents.*` |
| Documents that must list `high` capabilities (rule 4) | `documents.overview` |
| Documents that must exist | `documents.required` |
| Protected oracle paths and the authorization trailer | `oracles.protected`, `oracles.requirements`, `oracles.trailer` |

### 3.2 Grammar

| Convention | Key |
|---|---|
| Field names of the second tag line in a different language | `grammar.fields` (canonical name → your word) |
| Words for importance and effects | `grammar.importance`, `grammar.effects` |
| The `type` values that are not in flows | `grammar.public_surface` |
| A verb list in a line of a document | `grammar.verbs_from` (`file`, and `pattern` with the comma list in group 1) |
| Summaries must not name files or paths | `grammar.summary_forbid` (a regex) |
| Requirements as a Markdown table | `grammar.requirements` with `format: "table"`, `section` and `columns` |
| Flow field names and step separators | `grammar.flows.fields`. Spans are split on `,`, `->`, `->?` and `→` |
| Tests or flow files that cite `# fl: ID` | `grammar.flow_citation` |
| Effects of shell code | `rules.effects.shell: true` |
| Tests that name the unit that they test, and do not call it (shell suites) | `rules.bindings: "mention"` |
| Callers only for tagged units | `rules.callers: "tagged"` |
| Almost identical summaries (rule 5a) | `rules.intent_similarity` |
| A table of external dependencies, matched to `ext:` graph nodes | `rules.externals` |

### 3.3 Tests, debt and conformance

| Convention | Key |
|---|---|
| Shell test files with case blocks | `testing.dialect: "shell-cases"`, `testing.case_pattern` (for example `^caso\s`), `testing.runner: "junit"` |
| The word that your shell suites use for a check | `testing.assertion` (a regex. The default is `check`, `assert*`, `fail`) |
| Limits for each requirement, complexity, table rows, time | `testing.max_cases`, `max_ccn`, `max_rows`, `unit_ms` |
| A debt file `kind<TAB>key<TAB>reason` | `debt.format: "tsv"`, `debt.file`, and `debt.kinds` (your word → canonical kind) |
| Conformance rows and states in a different language | `conformance.rows`, `conformance.states` |
| Changelog labels | `changelog.state`, `.changes`, `.retired`, `.forbidden` |

`templates/test/junit.sh` gives two functions to shell suites:

- `junit_case NAME MS [fail|skip MESSAGE]` records one case. If you give only NAME and MS, the case passes. Call it where your helper closes a case.
- `junit_write FILE SUITE` writes the JUnit XML. Call it at the end of the suite.

## 4. Pinning and updating instrumentum

Pin (first time):

1. Select a published release in `releases-manifest.json` of the instrumentum repository (`sha256_12`, `breaking`, `migration_notes`). Trust a tag only if the manifest has it with the same hash. Its annotated message must be `vX.Y.Z sha256:<12 hex>`.
2. Copy the artifact from that tag to `tools/instrumentum.pyz`. For example: `git -C <clone> show vX.Y.Z:instrumentum.pyz > tools/instrumentum.pyz`.
3. Calculate the hash: the first 12 hex digits of `sha256sum tools/instrumentum.pyz`. It must be equal to the `sha256_12` of the manifest.
4. Declare it:

```json
"tool": {"path": "tools/instrumentum.pyz", "sha256_12": "<12 hex>", "version": "X.Y.Z",
         "repo": "https://github.com/diazluis2007/instrumentum-mechanicum.git"}
```

5. If the file is missing or its hash is different, `check` fails with `[rule S5]`. Do not edit the artifact. Replace it with a new version.
6. Write the tool, its version and its hash in the conformance document. Use the «Pinned tool (S5)» line of `templates/BASE-CONFORMANCE.md`.

Update:

1. Run `python3 tools/instrumentum.pyz spec-sync`. It uses the network. Do not run it in `scripts/verify`. It does not write.
   - It shows new releases of the base.
   - With `tool.repo` and `tool.version`, it also shows new releases of instrumentum.
   - A version counts only if it is greater, has a published tag and is in the remote manifest. Its file at the tag must have the `sha256_12` of the manifest.
   - Exit code 1: new releases are available. Exit code 0: up to date. Exit code 2: the tool cannot read the remote.
2. Read the `migration_notes` and the `breaking` flag of the new entry.
3. Copy the new artifact. Update `tool.sha256_12` and `tool.version`. Run `scripts/verify`. Then write the evaluation (adopted or rejected, with the reason) in the base release log of the conformance document (rule 23, §16.2).

## 5. Checks that have no equivalent now

| Check | Status | What to do |
|---|---|---|
| Behavioural clones (5c) of code that is not Python | L3, later (`cabfdf`) | `clones` covers Python (5b, 5c) and shell (5b). For other languages, keep your own check as a project step. Put `clones` in `SKIP_GATES` |
| Runtime flow audit (rules 13–15) for code that is not Python | L3 for Python since v0.4.0 (`trace`, `runtime`). Other languages later (`cabfdf`) | Keep your own audit as a project step that writes `== SUMMARY runtime: …`. Put `runtime` in `SKIP_GATES` |
| Committed generated documents | The tool does not make them, by design (M12) | Use `instrumentum catalog` on demand |

## From grafo.py

`grafo-mechanicum` is retired (its ADR-7). `grafo.py` is now the `graph` order of instrumentum. On the same repository, `summary`, `derive`, `neighbors`, `fmt --check` and `check` give the same output. The only difference is the line of `check`.

| grafo.py | instrumentum |
|---|---|
| `python3 tools/grafo.py [--repo DIR] SUB …` | `python3 tools/instrumentum.pyz [--repo DIR] graph SUB …` (same subcommands and options) |
| `grafo.json`: `stored`, `derive_command`, `timeout` | `instrumentum.json`: `graph.stored`, `graph.derive_command`, `graph.timeout` |
| `grafo.json`: `sources`, `docs`, `tests` | The top-level `sources`, `docs`, `tests` of `instrumentum.json`. The other gates also use them |
| `check` writes `grafo X.Y.Z: N nodes, N edges; N failures` | `graph: N nodes, N edges; N failures` |
| The pinned `grafo.py` (version, sha256 and repository in the conformance document) | The `tool` key of `instrumentum.json` (§4) |

Steps:

1. Pin instrumentum (§4).
2. Move the keys of `grafo.json` into `instrumentum.json`. Delete `grafo.json`.
3. Replace the `grafo.py` calls in scripts, hooks and documents (`AGENTS.md`, the conformance document).
4. On the same commit, compare `graph summary` and `graph check` with the old output.
5. Delete `grafo.py`.

Do not change `docs/project-graph.jsonl` and `.gitattributes`. The format is the same.
