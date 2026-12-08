# instrumentum-mechanicum architecture

> Base: the one declared on line 1 of `AGENTS.md`. This document is the contract that code, tests and templates are written against. Requirements live in `docs/REQUIREMENTS.md`.

## Purpose

`instrumentum` is the single toolset of lex-mechanicum. A project that adopts the base copies **one file** (`instrumentum.pyz`, from a published tag, pinned by sha256), writes `instrumentum.json` and copies the templates of `templates/`. It then has every gate of its declared level (L1, L2, later L3) without writing governance code. Project-specific needs are expressed as **configuration**; the last escape hatch is a command whose output instrumentum validates (`graph.derive_command`), never governance code of the project.

## Boundaries and trust

- Untrusted input (M7): every file of the adopting repository, `instrumentum.json`, the stored JSONL, the output of `derive_command`, JUnit XML, linter output, the gitleaks report and remote manifests. Everything is validated before use; invalid input is a failure or a usage error, never an instruction.
- Network: only `spec-sync`. Every other order works offline and is part of `scripts/verify`.
- Writes: only `graph fmt|add-node|add-edge|remove|derive --out` (stored layer or the given file), `run-tests --junit-out FILE`, and temporary directories (evals, spec-sync, releases build). `check`, `catalog`, `lint`, `secrets`, `verdict`, `id` never write.
- Third-party tools (ruff, shellcheck, gitleaks, lizard, eslint, golangci-lint, test runners) are never installed or run by instrumentum: `scripts/verify` runs them in containers pinned by digest and pipes their output to instrumentum.

## Package layout and single writer per file (M9)

| Path | Contents |
|---|---|
| `instrumentum/__init__.py` | `VERSION = "X.Y.Z"` only |
| `instrumentum/__main__.py` | `sys.exit(cli.main(sys.argv[1:]))` |
| `instrumentum/cli.py` | argument parsing and dispatch of every order |
| `instrumentum/report.py` | failure line, summary line, `Finding` |
| `instrumentum/config.py` | defaults, loading and validation of `instrumentum.json` |
| `instrumentum/model.py` | `Project`: reads files once per run and parses tags, requirements, flows, tests, debt with the configured grammar |
| `instrumentum/adapters/python.py`, `adapters/shell.py` | language units, references, effects, test cases, complexity |
| `instrumentum/graph.py` | the `graph` order (§4.4, rules 16–20) |
| `instrumentum/gates/*.py` | one module per gate group (spec, testing, oracles, hygiene, releases, trace, flows, debt; from base v1.2.0 brevity, process, redundancy) and the summaries each level expects (`levels.py`) |
| `instrumentum/tools/*.py` | run-tests (JUnit), lint, secrets, verdict, catalog, ids, spec-sync, evals, clones, trace/runtime, dominance |
| `scripts/build` | reproducible `instrumentum.pyz` (zipapp) |
| `scripts/verify` | this repository's verification, generated from `templates/scripts/verify` |
| `templates/` | files an adopting project copies |
| `evals/` | golden scenarios, example repositories and invariants (protected oracle) |
| `tests/` | unit and CLI tests (protected oracle) |

Dependencies between modules (acyclic; seeded in `docs/project-graph.jsonl`): `module:core` (`report`, `config`, `model`, `adapters/`) ← `module:graph` (`graph.py`) ← `module:gates` (`gates/`, `tools/`) ← `module:cli` (`cli.py`, `__main__.py`) ← `module:build` (`scripts/`) ← `module:tests` (`tests/`, `evals/`).

## Command-line contract

```
instrumentum [--repo DIR] ORDER [ARGS]        # DIR defaults to the working directory
python3 instrumentum.pyz [--repo DIR] ORDER    # same thing, from the published artifact
python3 -m instrumentum [--repo DIR] ORDER     # same thing, from the source tree
```

Exit codes: `0` success, `1` failures found (or, for `spec-sync`, new releases), `2` invalid usage (an order given an argument it does not define, `e62a42`), invalid configuration or unreadable input.

Failure line (stderr): `[FAIL] [rule R] OBJECT: expected E; observed O; action: A`. Skip line (stderr, `run-tests`): `[SKIP] KEY: blast radius fl:ID, …` or `… blast radius none` (§7.5). Summary line (stdout), one per gate: `== SUMMARY NAME: N OK, N FAIL, N SKIP ==`. Usage and configuration errors (stderr): `instrumentum: MESSAGE`.

| Order | Behaviour |
|---|---|
| `graph SUB …` | the project graph (ADR-3): `fmt [--check]`, `add-node`, `add-edge`, `remove`, `derive [--out F]`, `check`, `summary`, `neighbors`, `impact [--tests] [--commit REV]` (ADR-14: the changed IDs of the staged change, or of REV against its first parent, with their incoming edges in the parent's merged view rebuilt from Git and the `Impact: HEX` trailer, `09c928`; with `--tests` only the test files to iterate on, `f0eb04`); canonical JSONL stored layer; `check` prints `graph: N nodes, N edges; N failures` and the failures, rc 1 when there are any. `--repo` is accepted before `graph` and after it. |
| `check` | every static gate of the declared level (below); prints `debt: N items (rule 11)` and one summary per gate |
| `run-tests [--junit F …] [--junit-out F]` | test outcome from JUnit XML; with no `--junit`, runs the configured built-in runner (`python-unittest`) and reads the JUnit XML it produces; summary `tests` |
| `evals` | golden scenarios and invariants; summary `evals` |
| `lint` | linter output on stdin (ruff concise, shellcheck gcc; eslint and golangci-lint from v0.2); a ruff `ERA001` whose line in the repository is exactly a test or flow citation is not counted (ADR-8); summary `lint` |
| `secrets` | gitleaks JSON report on stdin; summary `secrets` |
| `verdict [--expect A,B,…]` | summaries on stdin → `debt: N items · planned requirements: N (IDs)`, then `VERIFIED (Ln)` or `UNVERIFIED (Ln)` |
| `catalog` | generated catalog and traceability matrix (Markdown, stdout) |
| `id` | a new random 6-hex ID not present in the repository |
| `spec-sync [--check]` | with network: newer releases of the base and of instrumentum; rc 1 new, 0 up to date, 2 unreadable; `--check` (the base's name, rule 23) changes nothing; a withdrawn release is reported as ignored |
| `clones` | L3 clone gates (ADR-10): structural clones of Python and shell units (rule 5b) and behavioural clones of pure annotated Python functions run on seeded inputs (rule 5c), minus the verifier's `## Allowed clones (rule 5)` and `clone A~B` debt; prints `clones: N pure functions not probed (no annotations)` when N > 0; summary `clones`. It imports the probed modules in a subprocess: run it offline in the verification container |
| `trace --out F -- CMD…` | L3 (ADR-11): runs CMD with a temporary `sitecustomize` that installs a profiler in every Python process of the run; appends to F one JSON line `{"caller", "callee", "test", "case"}` per distinct call into a function of the Python `sources`, and one line `{"lines": ["FILE:N", …], "test", "case"}` per test case and process with the source lines it ran (§7.1 footprints); returns CMD's exit code |
| `runtime --trace F` | L3: rule 13 (static callers plus observed production callers), rule 14 (`patch`, `patch.object`, `patch.dict` of a project module in a flow's test file), rule 15 (each unconditional declared span observed in the flow's test file; in the test cases that observed all its unconditional spans, no undeclared call from the flow to a capability with effects write, external or irreversible); summary `runtime` |
| `brevity --channel pr\|report` | a PR description or an agent's final report on stdin, bounded by `brevity.pr` or `brevity.report` outside fenced code blocks (§7.7, ADR-12); summary `brevity-pr` or `brevity-report`; not part of the verdict: CI or the agent harness runs it before publishing |
| `dominance --trace F [--pair A~B …]` | on demand, never inside `scripts/verify` (§10.2, base v1.3.0): for each given pair, or each redundant pair `check` and `runtime` report outside the allow list, mutates only the Python source lines the two cases ran (from the `lines` records of F), at most `dominance.mutants`, in a temporary copy, and runs only those two cases against each mutant within `dominance.call_s` per run and `dominance.timeout` per pair; prints `A ~ B: same kills …`, `keep A, delete B …`, `not redundant …` or `undecided …` per pair and `dominance: N pairs`; rc 0, or 2 without `--trace` or with a malformed pair. It never writes the repository and never mutates the whole package |
| `version` | prints `instrumentum X.Y.Z` |

### Gates, summaries and levels

The level is read from line 1 of the agents document (`Level: Ln`; absent means L3, §0.1). `check` runs only the gates of the declared level; higher gates are not run and not reported.

| Summary | Printed by | Level | Rules |
|---|---|---|---|
| `spec` | `check` | L1 | R22: header, sha256 of the copy, version in the text, §13 profile, modules |
| `testing` | `check` | L1 | §7: cases per requirement, per-file fallback, complexity, table rows, zero-case files, cases without assertions; from L2 with base v1.2.0, redundant cases by structure (§7.1) |
| `oracles` | `check` | L1 | §7.3: oracle protection against `main` and in the working tree |
| `hygiene` | `check` | L1 | M11/R3 changelog, §10.3 clutter, required documents, §16 conformance rows, O6 expired flags, S5 pinned tool; with base v1.2.0, M13 loose files and M12 instruction references |
| `brevity` | `check` | L1, base v1.2.0 | §7.7: comments, docstrings, branch commit messages |
| `releases` | `check` | L1 | R23 applied to the project's own artifact (only if `releases` is configured; otherwise `1 OK`) |
| `tests` | `run-tests` | L1 | §7: failures, errors, skips, time, zero tests |
| `lint` | `lint` | L1 | §7.6 |
| `secrets` | `secrets` | L1 | §8 |
| `trace` | `check` | L2 | R1 (grammar, verb, summary, enums, honest effects), R2 granularity, R4, R5a, R7, R8, R9 |
| `flows` | `check` | L2 | R12, R13 (flows and static callers), R14 citation (optional), S4 externals (optional) |
| `process` | `check` | L2, base v1.2.0 | R25 (instruction bindings), R26 (criterion before code); with base v1.4.0 also R27 (`Impact:` trailer of each branch commit that edits an existing capability or contract, ADR-14) |
| `graph` | `scripts/verify` around `graph check` | L2 | R16–R20 |
| `evals` | `evals` | L2 | R21 |
| `clones` | `clones` | L3 | R5b–5c |
| `runtime` | `runtime --trace F` | L3 | R13 (static and observed callers), R14 (mocks only at external boundaries), R15 (span audit); with base v1.2.0, redundant cases by footprint (§7.1) |

Rule 11 (debt) is applied to the findings of every gate of `check` before printing; stale debt items are reported in the summary of the gate that owns their kind (`hygiene` for `[rule N] object` entries).

`verdict` with no `--expect` expects, for L1: `spec, testing, oracles, hygiene, releases, tests, lint, secrets`; for L2 also `trace, flows, graph, evals`; with base v1.2.0 or later also `brevity` (L1) and `process` (L2); plus every name of `verify.extra_summaries` in the configuration. With base v1.2.0 at L2 and L3 its transparency line ends with ` · review-only instructions: N` (rule 25). A missing expected summary counts as one failure (`NAME (no summary: the gate did not finish)`). Output: one `[FAIL] NAME: F failures, S skips` line per non-green summary on stderr, then `summary: N checks OK · F failures · S skips` and `VERIFIED (Ln)` or `UNVERIFIED (Ln)`; rc 0 only when verified. At L3 (declared, or a header without `Level`) it also expects `clones` and `runtime`; a missing one reads `NAME (no summary: an L3 gate; run it as templates/scripts/verify does at L3, or declare L2)` (ADR-9, `36391d`). At L3 `check` leaves the static part of rule 13 (callers) to `runtime`, which reports the union of static and observed callers (ADR-11).

## Configuration (`instrumentum.json`, at the root)

Every key is optional; the defaults below are the standard grammar of the base (§4.1). Unknown keys at any level are a configuration error (rc 2), so a typo never silently disables a gate. Without `instrumentum.json` every order, `graph` included, uses these defaults.

```json
{
  "sources": [],
  "docs": ["*.md", "docs/**/*.md"],
  "tests": ["tests/**/test_*.py", "test/**/test-*.sh"],
  "graph": {"stored": "docs/project-graph.jsonl", "derive_command": [], "timeout": 60},
  "documents": {
    "agents": "AGENTS.md",
    "conformance": "BASE-CONFORMANCE.md",
    "spec": "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md",
    "requirements": "docs/REQUIREMENTS.md",
    "architecture": "docs/ARCHITECTURE.md",
    "changelog": "CHANGELOG.md",
    "overview": ["README.md"],
    "required": []
  },
  "grammar": {
    "fields": {"type": "type", "importance": "importance", "effects": "effects",
               "distinct_from": "distinct_from", "verification": "verification", "requirement": "requirement"},
    "importance": {"high": "high", "medium": "medium", "low": "low"},
    "effects": {"none": "none", "read": "read", "write": "write", "external": "external", "irreversible": "irreversible"},
    "public_surface": ["public_surface"],
    "verbs": ["parse", "validate", "compute", "transform", "format", "create", "read", "list", "search",
              "update", "delete", "persist", "emit", "fetch", "orchestrate", "verify"],
    "verbs_from": null,
    "summary_max": 160,
    "summary_forbid": null,
    "requirements": {"format": "line", "fields": {"method": "method", "status": "status"},
                     "status": {"active": "active", "planned": "planned", "retired": "retired"},
                     "section": null, "columns": null},
    "flows": {"fields": {"trigger": "trigger", "spans": "spans", "output": "output",
                         "verification": "verification", "requirement": "requirement"}},
    "test_citation": "req",
    "flow_citation": null
  },
  "testing": {"dialect": "python", "runner": "python-unittest", "dir": "tests", "case_pattern": null,
              "assertion": "(?<![\\w-])(assert\\w*|check|fail)(?![\\w-])",
              "max_cases": 5, "max_ccn": 3, "max_rows": 8, "unit_ms": 500, "integration": [], "integration_ms": 5000,
              "redundancy": 0.85},
  "oracles": {"protected": ["tests/", "evals/"], "requirements": true, "trailer": "Oracle-authorized-by", "main": "main"},
  "changelog": {"state": "**Current state:**", "changes": "**Latest changes:**", "retired": "Retired elements", "forbidden": []},
  "debt": {"format": "section", "section": "## Shrinking debt (rule 11)", "file": null, "kinds": {}},
  "conformance": {"rows": ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9", "M10", "M11", "M12", "M13", "M14", "M15", "M16"],
                  "states": ["meets", "partial", "pending", "n/a"]},
  "hooks": [],
  "flags": null,
  "releases": null,
  "tool": null,
  "rules": {"effects": {"python": true, "shell": false}, "bindings": "reach", "granularity": "public", "intent_similarity": null,
            "callers": "all", "externals": null},
  "evals": {"scenarios": "evals/scenarios", "invariants": ["evals/invariants.py"], "command": null, "display": "instrumentum", "timeout": 30},
  "verify": {"extra_summaries": []},
  "clones": {"threshold": 0.85, "min_tokens": 30, "shingle": 5, "min_statements": 3, "probes": 100, "seed": 20261207,
             "call_ms": 200, "timeout": 60},
  "brevity": {"comment_line": 100, "comment_block": 3, "docstring": 200, "commit_subject": 72, "commit_body": 400,
              "pr": 1500, "report": 800, "paths": null},
  "files": {"categories": {}},
  "process": {"sections": null, "impact_commits": 100},
  "dominance": {"mutants": 30, "timeout": 120, "call_s": 30, "seed": 20261207, "command": null}
}
```

Meaning of the keys:

- `sources`, `docs`, `tests`: globs relative to the root (`**` recursive). `sources` are the tagged production files; the language of each file is chosen by suffix (`.py` → Python; `.sh`, `.bash` or a file whose first line is a `bash`/`sh` shebang → shell). Other files may carry block tags (below) but have no units.
- `documents`: paths of the governed documents. `overview` are the documents where `high` capabilities must appear (rule 4). `required` must exist (§10).
- `grammar.fields`: canonical field → the word the project uses in the second line of a tag. `grammar.importance` and `grammar.effects`: canonical value → project word. `public_surface`: the `type` values exempt from rule 13 flows.
- `grammar.verbs`: the closed verb vocabulary. `verbs_from` (optional) `{"file": PATH, "pattern": REGEX}`: the first line of FILE that matches REGEX gives, in group 1, a comma-separated verb list that replaces `verbs`.
- `grammar.summary_forbid` (optional): a regex the summary must not match (for example, file names).
- `grammar.requirements.format`: `line` → `[req:ID] title · criterion: … · method: M · priority: P · status: S` on its own line (lines starting with `#`, `//`, `-`, `>` or a backtick are ignored); `table` → rows `| \`ID\` | … |` inside the Markdown section whose heading equals `section`, with `columns` = `{"count": 5, "id": 0, "title": 1, "method": 3, "status": null}` (zero-based cell indexes; `status: null` means every row is `active`). Method letters are `T`, `I`, `A`, `D`; a method cell is matched by its first letter.
- `grammar.flows.fields`: field names of the second line of a flow. The spans value is split on `,` and on `->`, `->?`, `→`; each element is a 6-hex ID; `->?` marks a conditional edge. A flow is `[fl:ID] name: …` at the start of a line of the architecture document, followed by its fields line.
- `grammar.test_citation`: the keyword of test citations (`# req: ID` or `// req: ID` at the start of a line). Citations are read from the `tests` files and from the `evals.invariants` files (an invariant is a test of the purpose, rule 21); only the `tests` files count for the test budget. `flow_citation` (optional, rule 14): the keyword a flow's verification file must contain as `# fl: ID` or the literal `[fl:ID]`.
- `testing.dialect`: `python` (test cases are functions `test*` found by `ast`; complexity by `ast`) or `shell-cases` (a case starts at each line matching `case_pattern`, for example `^caso\s`; its body runs until the next case; requirement citations inside the case, or the file header before the first case when the case cites none; complexity = 1 + `if|elif|for|while|until|&&|\|\|` outside comments and quoted strings; a table is a heredoc that feeds a loop: `done <<WORD … WORD`, its non-empty lines are rows). `runner`: `python-unittest` (built-in; discovers `test*.py` in `dir`) or `junit` (only `--junit` files). `unit_ms`: time cap per test case. Assertions (ADR-7): a Python case asserts when it, or a function or method of the same file it calls by name (transitively), contains an `assert` statement or a call whose name starts with `assert` or is `fail` or `raises`; a shell case asserts when a line of its body outside comment lines matches the regex `assertion` (searched, not anchored; used only by `shell-cases`).
- `oracles`: protected path prefixes; `requirements: true` also protects the requirements document (a change of its text, ignoring blocks between `<!-- BEGIN GENERADO -->`/`<!-- END GENERADO -->` or `<!-- BEGIN GENERATED -->`/`<!-- END GENERATED -->`); `trailer`: the authorization line `TRAILER: name` required in each commit of the branch since `merge-base main HEAD` that touches them; `main`: the base branch.
- `changelog`: the labels of each `### element` section (state line, changes list, the text that starts the retired part) and `forbidden`: regexes that must not appear in the current part (for example a hand-kept function list).
- `debt.format`: `section` → lines `` - `ENTRY`: reason `` inside the section of the conformance document whose heading is `section`; `tsv` → `file` with `KIND<TAB>KEY<TAB>reason` lines (`#` comments). ENTRY/KEY grammar is in «Debt» below. `kinds`: project word → canonical kind.
- `conformance.rows`: row keys (first cell of a Markdown table row of the conformance document) that must appear exactly once; the last cell must start with one of `states` (case-insensitive, `*` removed).
- `testing.integration`: globs of the integration-layer test files (§7.1): their cases have their own budget per requirement (debt key `integration:ID`) and the time cap `testing.integration_ms` instead of `unit_ms` (JUnit cases are matched by their `file` attribute) (`331777`).
- `rules.granularity` (rule 2): `public` (every top-level public function of the sources; private `_helpers` are covered by their caller's tag) or `base` (the base's default: also every top-level private Python function whose observed effects are not `none`) (`1673f5`).
- `hooks`: function names that rule 13 treats as called by a framework (a library's public API, entry points, framework callbacks).
- `flags` (O6, optional): `{"registry": PATH, "usage": REGEX|null}`. Each flag is a line `[flag:NAME] owner: X · requirement: ID · removal: TEXT · expires: YYYY-MM-DD`. Today is the UTC date, or `INSTRUMENTUM_TODAY` (YYYY-MM-DD) when set.
- `releases` (optional, rule 23 applied to the project's own artifact): `{"manifest": "releases-manifest.json", "artifact": PATH}` (a file of the tree, read at each tag with `git show`) or `{"manifest": …, "build": [ARGV…]}` (a command run with the root as working directory, with `{src}` replaced by a directory holding `git archive` of the tag and `{out}` by the output file); `"version_file": PATH, "version_pattern": REGEX` give the current version. Each manifest entry: `version`, `tag`, `sha256_12`, `breaking`, `migration_notes` and optionally `"withdrawn": true` for a published release that must not be adopted; its tag stays and is still checked, `spec-sync` never offers it, and the current version may not be withdrawn (`0a68e3`).
- `tool` (optional): `{"path": PATH, "sha256_12": HEX12, "version": "X.Y.Z", "repo": URL}`, the pinned copy of `instrumentum.pyz` in the adopting project (S5) and where `spec-sync` looks for newer releases.
- `rules.effects`: which adapters check honest effects. `rules.bindings`: `reach` (the cited test file reaches the capability through the derived `calls` graph from the units it names) or `mention` (the cited test file contains, as plain text, the unit, its ID, its file name or stem, or its `object.verb`, and cites one of the tag's requirements; weaker than `reach`, for languages without a call graph). `rules.intent_similarity`: null or a threshold for rule 5a word similarity of summaries (Jaccard on lower-case words) between capabilities that do not name each other in `distinct_from`. `rules.callers`: `all` (every function of the sources) or `tagged` (only tagged function units). `rules.externals`: null or `{"section": HEADING}`: the IDs of the first column of that table in the requirements document and the `ext:` nodes of the stored graph match one to one.
- `evals`: scenario directory, invariant files, `command` (optional: the argv of the project's program that each scenario step is appended to, relative paths resolved from the root, for example `["bash", "bin/tool"]`; null runs instrumentum itself), the display name of the program in transcripts, step timeout.
- `verify.extra_summaries`: additional summaries the verdict requires.
- `testing.redundancy` (base v1.2.0, §7.1): the shingle Jaccard similarity (shingles of `clones.shingle` tokens, or the whole body when shorter) at which two test cases of one layer citing a common requirement are redundant. The verifier lists accepted pairs as `` - `FILE:CASE, FILE:CASE`: reason `` under `## Allowed redundant tests (§7.1)` in the conformance document.
- `brevity` (base v1.2.0, §7.7): ceilings in characters (`comment_block` in lines); `paths`: globs of the files whose comments and docstrings are measured (null: the sources and the tests). A comment is measured from its marker; tag lines with their fields line, citation lines and the comment block that opens a file are not counted, and tag and citation lines break a run. Commit messages are measured for the non-merge commits of `merge-base(main, HEAD)..HEAD`, the body without a last paragraph made only of `Name: value` trailer lines.
- `files.categories` (base v1.2.0, M13): category name → globs; every tracked file must match one of them or an implicit category (the `sources`, `tests` and `docs` globs, the documents, the evals scenarios and invariants, the stored graph, `instrumentum.json`, the paths of `tool`, `flags`, `releases` and `debt.file`, `.gitignore`, `.gitattributes`, `LICENSE*`).
- `dominance` (§10.2): `mutants` caps the mutants of one pair (a seeded sample when there are more), `timeout` is the wall-clock budget of one pair in seconds and `call_s` of one case run; `command` (optional) is the argv that runs one case, with `{module}` (the test file relative to `testing.dir`, dotted), `{case}` (its qualified name) and `{file}` replaced; null runs `python3 -m unittest {module}.{case}` with `testing.dir` and the root on `PYTHONPATH`. Mutations: a single comparison operator swapped, `and`/`or` swapped, `not` removed, `+`/`-` swapped, an integer plus one, a boolean negated, a returned value replaced by `None`.
- `process.impact_commits` (base v1.4.0, rule 27): the most non-merge commits since the merge-base that rule 27 checks; a longer branch fails once with `[rule 27] branch` (M4). Default 100.
- `process.sections` (base v1.2.0, rule 25): the headings (text after the `#` marks) of the agents document whose top-level list items are instructions; null means every section. A binding is `` `gate: NAME, NAME` `` or `` `gate: review-only` `` on the item's first line; a name is a summary the verdict expects at the declared level or a gate of Appendix A (`G-SPEC`, `G-TEST`, `G-LINT`, `G-HYGIENE`, `G-TRACE`, `G-GRAPH`, `G-EVAL`, `G-CLONE`, `G-FLOW`, `G-PROCESS`) with at least one of its summaries expected.
- `clones` (L3, ADR-10): rule 5b compares units of at least `min_tokens` normalized tokens by the Jaccard similarity of their `shingle`-token shingles (MinHash bands give candidates, the exact similarity decides) and fails at `threshold` or above; rule 5c probes tagged top-level Python functions with `effects: none`, more than `min_statements` statements and supported annotations (int, float, str, bool, None, `list[...]`, `dict[str, ...]`, `Optional`/`X | None`), grouped by signature, on boundary inputs plus `probes` inputs from `seed`, with `call_ms` per call and `timeout` for the whole probe. A pair is a behavioural clone when every output (value, floats to 12 significant digits, or exception type) agrees and the generated inputs returned at least two different values. The verifier lists accepted pairs as `` - `FILE:QUALNAME, FILE:QUALNAME`: reason `` under `## Allowed clones (rule 5)` in the conformance document; a listed pair that is no longer a clone fails.

### Tags

```
# [fn:ID] object.verb: outcome, ≤ summary_max characters
#   type: K · importance: I · effects: E · distinct_from: -|ID,… · verification: PATH|- · requirement: ID,…
```

The comment marker may be `#` or `//`. The fields line is split on ` · ` into `name: value`; all six canonical fields (by their configured names) must be present. The tag belongs to the definition on the first non-comment line after it (Python `def`/`async def`/`class`, shell `name() {` or `function name`, JS `function`, Go `func`); when that line is not a definition the tag is a **block tag** (the file itself, no symbol). `ov` is the text before the first `:` of the summary.

### Debt (rule 11)

Canonical kinds and keys:

| Kind | Key | Count | Owner gate |
|---|---|---|---|
| `failure` | `[rule N] object` (prefix of a failure line) | — | any |
| `unit` | `FILE:NAME` untagged unit | — | trace (rule 2) |
| `duplicate` | `ID,ID` (sorted) | — | trace (rule 5) |
| `no-flow` | `ID` | — | flows (rule 13) |
| `no-caller` | `ID` or `FILE:NAME` | — | flows (rule 13) |
| `no-assert` | `FILE:CASE` | — | testing (§7) |
| `cases-requirement` | requirement ID | `=N` | testing |
| `cases-file` | test file | `=N` | testing |
| `ccn` | `FILE:CASE` | `=N` | testing |
| `table` | `FILE:K` | `=N` | testing |
| `time` | `FILE:CASE` | `=MS` | run-tests |
| `lint` | `TOOL:FILE:CODE` | `=N` | lint |
| `lint-disabled` | `TOOL:PREFIX:CODE` | — | lint |
| `brevity` | file | `=N` | brevity |
| `loose` | tracked file | — | hygiene (M13) |
| `reference` | `DOC:TARGET` | — | hygiene (M12) |
| `redundant` | `FILE:CASE~FILE:CASE` (sorted) | — | testing (§7.1, structure) |
| `redundant-footprint` | `FILE:CASE~FILE:CASE` (sorted) | — | runtime (§7.1, footprint) |

In `section` format, an ENTRY is either `[rule N] object` (kind `failure`) or `KIND KEY[=N]`. Plain kinds hide the matching finding; an entry that matches no finding fails (`[rule 11] ENTRY: expected a current violation…`). Counted kinds are a ratchet: an observation above the ceiling without an entry fails with the gate's rule; with an entry, more than N fails with the gate's rule, and anything other than exactly N — or an observation within the ceiling — fails with rule 11 (the debt only goes down).

## Invariants

| Invariant | Test |
|---|---|
| `graph` gives the transcripts of its golden scenarios | `evals/scenarios/graph-*` |
| A typo in `instrumentum.json` never disables a gate | `tests/test_config.py` |
| The standard grammar and its Spanish description give the same model | `tests/test_grammar.py`, `evals/invariants.py` |
| `check` work grows linearly: names of each body are extracted once and crossed with an index | `evals/invariants.py` (scale) |
| Two builds of `instrumentum.pyz` have the same bytes | `tests/test_build.py`, `scripts/verify` |
| `VERIFIED` only with every expected summary, zero failures and zero skips | `tests/test_tools.py` |

## Flows

Each flow lists, in `spans`, the expected call edges (`->?` = conditional); the observed `calls` edges are derived by
`instrumentum graph` and compared by rules 12–13.

[fl:af28e7] repo.check_flow: instrumentum check → one summary per gate of the declared level
  trigger: instrumentum check · spans: e0bd8c -> 52fef0, e0bd8c -> 9a848b, 9a848b -> 7aad7d, 9a848b ->? 3ff7fa, 9a848b -> 1714dc, 9a848b -> 234f83, e0bd8c -> 54fdb3, 54fdb3 -> 47d792, 54fdb3 -> 2b94ae, 2b94ae -> 776bf2, 54fdb3 -> 29bef4, 54fdb3 -> b3774a, 54fdb3 -> 6cce23, 54fdb3 -> 74f970, 54fdb3 -> e737d8, 54fdb3 -> 5360bc, 54fdb3 -> 52581e, 54fdb3 -> 9680c5, 54fdb3 ->? 5b4580, 54fdb3 ->? 41c54f, 41c54f ->? a4c1f7, 41c54f ->? ad7c8d, 54fdb3 ->? 24c9b9, 54fdb3 ->? c9dfbf, c9dfbf -> e5766f, 54fdb3 ->? 7614bf, 54fdb3 ->? 5e0a77, 5e0a77 -> a6c18b, 5e0a77 ->? e8282b, 54fdb3 ->? fd6108, 54fdb3 -> a04471, 54fdb3 -> 566a5e, 54fdb3 ->? e65ab2, 54fdb3 ->? f3d4d6, 54fdb3 ->? 5bfb57, 54fdb3 ->? 5405d1, 54fdb3 ->? b6bdf8, b6bdf8 ->? 1969b6, 54fdb3 ->? 053131, 54fdb3 ->? acd201, acd201 ->? 7de27b · output: debt line and summaries spec, testing, oracles, hygiene, releases (and trace, flows from L2; brevity, and process from L2, with base v1.2.0); rc 1 on any failure · verification: tests/test_l1.py · requirement: b0224f,05f2c7,0ca988,dc5a17,0cda1c,3cb694,3ebf26,c37db9,3ef31f,4138e4,5e12bf,67771c,6a3885,6f21a9,740ad9,755ab7,050c63,03438d,982ac5,317b2a,cf3c56,0bd87b,8204df,ba66a1,29572c,1c6b0d

[fl:e9ed6c] graph.check_flow: instrumentum graph check → failures by rule or rc 0
  trigger: instrumentum graph check · spans: e0bd8c -> 8a98f8, 8a98f8 -> 1830e1, 1830e1 -> 52fef0, 8a98f8 -> 3b8201, 8a98f8 ->? 58634a, 8a98f8 ->? e5766f, e5766f -> 9a848b, 8a98f8 -> 940a3f, 940a3f -> b45b46, 8a98f8 -> 5f655f, 5f655f ->? 4418ec, 5f655f ->? 68eef7, 5f655f -> 611cda · output: «graph: N nodes, N edges; N failures» and failures of rules 16, 17, 20 · verification: tests/test_graph.py · requirement: 001843

[fl:7a79a8] graph.query_flow: instrumentum graph neighbors or summary → bounded neighbors or counts
  trigger: instrumentum graph neighbors --id ID · spans: e0bd8c -> 8a98f8, 8a98f8 -> 3b8201, 8a98f8 ->? e5766f, 8a98f8 -> 7496b9, 8a98f8 ->? 84305b · output: neighbors with a truncation notice, or rc other than 0 on invalid input · verification: tests/test_graph.py · requirement: 001843

[fl:9971fd] graph.impact_flow: instrumentum graph impact → dependents of a change and its Impact trailer, or its tests
  trigger: instrumentum graph impact · spans: e0bd8c -> 8a98f8, 8a98f8 -> 7de27b, 7de27b -> 52fef0, 7de27b ->? 3b8201, 7de27b ->? 6cbc24, 6cbc24 -> 9a848b, 6cbc24 -> 52fef0, 6cbc24 -> 3b8201, 7de27b ->? 1830e1, 7de27b ->? 58634a, 7de27b ->? e5766f, 7de27b ->? 9a848b, 7de27b ->? 6c6853, 7de27b ->? b0e6e8, 8a98f8 ->? 58634a, 8a98f8 ->? 940a3f, e0bd8c ->? 54fdb3 · output: one block per changed ID and «Impact: HEX», the selected test files with --tests, or «impact: no existing capability or contract changed»; rc 2 on an unknown revision · verification: tests/test_impact.py · requirement: 09c928,f0eb04

[fl:c6b8b1] graph.mutate_flow: instrumentum graph add-node, add-edge or remove → canonical stored layer written atomically
  trigger: instrumentum graph add-node · spans: e0bd8c -> 8a98f8, 8a98f8 -> 3b8201, 8a98f8 ->? 8c665b, 8a98f8 ->? 8dcbcc, 8a98f8 ->? 93b755, 8c665b -> 4c9864, 8dcbcc ->? 4c9864, 93b755 ->? 4c9864, 4c9864 -> b45b46, b45b46 -> 4418ec · output: canonical file, or rc 1 without writing · verification: tests/test_graph.py · requirement: 001843

[fl:57515f] tests.judge_flow: instrumentum run-tests → test outcome from JUnit XML
  trigger: instrumentum run-tests · spans: e0bd8c -> e12f20, e12f20 -> 566a5e · output: == SUMMARY tests …; rc 1 with failures, slow tests or skips; rc 2 on unreadable XML · verification: tests/test_tools.py · requirement: 1341c2

[fl:8acfbd] findings.judge_flow: instrumentum lint or secrets → third-party findings as failures, without secret values
  trigger: instrumentum lint · spans: e0bd8c ->? d0e49c, d0e49c -> 776bf2, d0e49c -> 566a5e, e0bd8c ->? b9c6a7, b9c6a7 -> 566a5e · output: == SUMMARY lint … or == SUMMARY secrets … · verification: tests/test_tools.py · requirement: 1d41b8,1e0a80,dfd56e

[fl:42911d] verdict.emit_flow: instrumentum verdict → VERIFIED (Ln) or UNVERIFIED (Ln)
  trigger: instrumentum verdict · spans: e0bd8c -> b5dddf, b5dddf ->? 1969b6, b5dddf ->? 0dcd71 · output: two-state verdict qualified by the level · verification: tests/test_tools.py · requirement: 39dcf0,982ac5,8204df

[fl:9fbf38] evals.run_flow: instrumentum evals → golden transcripts and invariants compared
  trigger: instrumentum evals · spans: e0bd8c -> 1967f5, 1967f5 -> 566a5e · output: == SUMMARY evals … with the first differing line · verification: tests/test_evals_sync.py · requirement: ab18fe

[fl:eab918] clones.find_flow: instrumentum clones → structural and behavioural clone pairs the verifier did not allow
  trigger: instrumentum clones · spans: e0bd8c -> 2916ad, 2916ad -> 7ff8e9, 2916ad -> 566a5e · output: == SUMMARY clones … with one failure per clone pair · verification: tests/test_clones.py · requirement: d2a46b,d33e7f

[fl:30a44a] runtime.audit_flow: instrumentum trace, then instrumentum runtime → rules 13–15 judged on the observed calls
  trigger: instrumentum runtime · spans: e0bd8c ->? 13468e, e0bd8c ->? 9a57ca, 9a57ca -> 5e0a77, 9a57ca -> 566a5e, 9a57ca ->? 6246c6 · output: == SUMMARY runtime … with one failure per missing caller, internal mock, unobserved span or detour (at L3 `check` leaves rule 13 callers to it) · verification: tests/test_runtime.py · requirement: d7f589,0f8b85,4e1734

[fl:6601ab] text.judge_flow: instrumentum brevity --channel pr|report → a PR description or an agent report within its ceiling
  trigger: instrumentum brevity --channel pr · spans: e0bd8c -> f8ebb3, f8ebb3 -> 566a5e · output: == SUMMARY brevity-pr … or == SUMMARY brevity-report …; rc 1 over the ceiling, 2 without a valid channel · verification: tests/test_base120.py · requirement: 37a45a

[fl:645d0a] tests.dominance_flow: instrumentum dominance --trace F → one decision per disputed test pair from bounded mutation
  trigger: instrumentum dominance --trace F · spans: e0bd8c -> 253fed, 253fed -> b495b8, 253fed ->? 5405d1, 253fed ->? 6246c6 · output: one line per pair (same kills, keep and delete, not redundant, undecided) and `dominance: N pairs` · verification: tests/test_dominance.py · requirement: 359533

[fl:6419c7] repo.inspect_flow: instrumentum catalog, id or spec-sync → generated catalog, a new ID or newer releases
  trigger: instrumentum catalog · spans: e0bd8c ->? cd41c6, e0bd8c ->? 39b13d, e0bd8c ->? d82b68 · output: Markdown on stdout, one ID, or release lines with rc 1/0/2 · verification: tests/test_tools.py · requirement: 78d687,7a6fa3,9b5d30

[fl:e65412] repo.verify_flow: scripts/verify → VERIFIED (Ln) or UNVERIFIED (Ln) of this repository
  trigger: scripts/verify · spans: fd94c4 -> 5e89f3, 5e89f3 -> 6694e0, 6694e0 -> 6645b5, 5e89f3 -> e0bd8c, fd94c4 -> b76f7e, b76f7e -> a03709 · output: summaries of every gate, build and the example repository included, and the verdict · verification: tests/test_verify.py · requirement: c84c23,a4ca75,be7b3e

[fl:ca76de] junit.report_flow: a shell test suite records its cases and writes them as JUnit XML for run-tests
  trigger: junit_write FILE SUITE · spans: 74867c -> 715fc5 · output: one JUnit XML suite with escaped names and messages · verification: tests/test_junit.py · requirement: 90c0e5

[fl:cf881e] template.verify_flow: an adopting project's scripts/verify → VERIFIED (Ln) or UNVERIFIED (Ln)
  trigger: scripts/verify (copied from templates/) · spans: a03709 -> b45e7f, b45e7f -> a18ef5 · output: summaries of the built-in gates and of the project's steps, and the verdict · verification: tests/test_verify.py · requirement: be7b3e,4e7c09
