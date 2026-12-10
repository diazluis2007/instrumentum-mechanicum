# instrumentum-mechanicum architecture

> Base: line 1 of `AGENTS.md` declares it. This document is the contract for the code, the tests and the templates. The requirements are in `docs/REQUIREMENTS.md`.

## Purpose

`instrumentum` is the single toolset of lex-mechanicum. A project that adopts the base does these steps:

- It copies **one file**: `instrumentum.pyz`, from a published tag, pinned by sha256.
- It writes `instrumentum.json`.
- It copies the templates of `templates/`.

Then the project has each gate of its declared level (L1, L2, L3) without governance code. The project uses **configuration** for its specific requirements. The last alternative is a command whose output instrumentum validates (`graph.derive_command`). The project never writes governance code.

## Boundaries and trust

- Untrusted input (M7): Each file of the adopting repository, `instrumentum.json`, the stored JSONL, the output of `derive_command`, JUnit XML, linter output, the gitleaks report and remote manifests. The tool validates all input before use. Incorrect input causes a failure or a usage error. It is never an instruction.
- Network: Only `spec-sync` uses the network. All other orders work offline and are part of `scripts/verify`.
- Writes: Only these operations write:
  - `graph fmt|add-node|add-edge|remove|derive --out` (the stored layer or the given file).
  - `run-tests --junit-out FILE`.
  - Temporary directories (evals, spec-sync, releases build).
  - `check`, `catalog`, `lint`, `secrets`, `verdict` and `id` never write.
- Third-party tools: instrumentum never installs or runs ruff, shellcheck, gitleaks, lizard, eslint, golangci-lint or test runners. `scripts/verify` runs them in containers pinned by digest and sends their output to instrumentum.

## Package layout and single writer for each file (M9)

| Path | Contents |
|---|---|
| `instrumentum/__init__.py` | Only `VERSION = "X.Y.Z"` |
| `instrumentum/__main__.py` | `sys.exit(cli.main(sys.argv[1:]))` |
| `instrumentum/cli.py` | Argument parsing and dispatch of each order |
| `instrumentum/report.py` | Failure line, summary line, `Finding` |
| `instrumentum/config.py` | Defaults, load and validation of `instrumentum.json` |
| `instrumentum/model.py` | `Project`: reads files one time in each run. Parses tags, requirements, flows, tests and debt with the configured grammar |
| `instrumentum/adapters/python.py`, `adapters/shell.py` | Language units, references, effects, test cases, complexity |
| `instrumentum/graph.py` | The `graph` order (§4.4, rules 16–20) |
| `instrumentum/gates/*.py` | One module for each gate group: spec, testing, oracles, hygiene, releases, trace, flows, debt, and from base v1.2.0 brevity, process, redundancy. `levels.py` gives the summaries that each level expects |
| `instrumentum/tools/*.py` | run-tests (JUnit), lint, secrets, verdict, catalog, ids, spec-sync, evals, clones, trace/runtime, dominance |
| `scripts/build` | Reproducible `instrumentum.pyz` (zipapp) |
| `scripts/verify` | The verification of this repository, made from `templates/scripts/verify` |
| `templates/` | Files that an adopting project copies |
| `evals/` | Golden scenarios, example repositories and invariants (protected oracle) |
| `tests/` | Unit and CLI tests (protected oracle) |

Dependencies between modules (acyclic, seeded in `docs/project-graph.jsonl`): `module:core` (`report`, `config`, `model`, `adapters/`) ← `module:graph` (`graph.py`) ← `module:gates` (`gates/`, `tools/`) ← `module:cli` (`cli.py`, `__main__.py`) ← `module:build` (`scripts/`) ← `module:tests` (`tests/`, `evals/`).

## Command-line contract

```
instrumentum [--repo DIR] ORDER [ARGS]        # the default DIR is the working directory
python3 instrumentum.pyz [--repo DIR] ORDER    # the same, from the published artifact
python3 -m instrumentum [--repo DIR] ORDER     # the same, from the source tree
```

Exit codes:

- `0`: success.
- `1`: the tool found failures. For `spec-sync`, new releases are available.
- `2`: incorrect usage, incorrect configuration or input that the tool cannot read. An argument that the order does not define is incorrect usage (`e62a42`).

Output lines:

- Failure line (stderr): `[FAIL] [rule R] OBJECT: expected E; observed O; action: A`.
- Skip line (stderr, `run-tests`): `[SKIP] KEY: blast radius fl:ID, …` or `… blast radius none` (§7.5).
- Summary line (stdout), one for each gate: `== SUMMARY NAME: N OK, N FAIL, N SKIP ==`.
- Usage and configuration errors (stderr): `instrumentum: MESSAGE`.

| Order | Behaviour |
|---|---|
| `graph SUB …` | The project graph (ADR-3): `fmt [--check]`, `add-node`, `add-edge`, `remove`, `derive [--out F]`, `check`, `summary`, `neighbors`, `impact [--tests] [--commit REV]`. The stored layer is canonical JSONL. `check` writes `graph: N nodes, N edges; N failures` and the failures. If there are failures, rc is 1. `--repo` can be before or after `graph`. `impact` (ADR-14, `09c928`) gives the changed IDs of the staged change, or of REV against its first parent. For each ID, it gives the incoming edges in the merged view of the parent, which it builds again from Git. It also gives the `Impact: HEX` trailer. With `--tests`, it gives only the test files for the iteration (`f0eb04`). |
| `check` | Runs each static gate of the declared level (below). Writes `debt: N items (rule 11)` and one summary for each gate. |
| `run-tests [--junit F …] [--junit-out F]` | Gives the test result from JUnit XML. Without `--junit`, it runs the configured built-in runner (`python-unittest`) and reads the JUnit XML of that runner. Summary `tests`. |
| `evals` | Runs the golden scenarios and the invariants. Summary `evals`. |
| `lint` | Reads linter output on stdin: ruff concise, shellcheck gcc, and from v0.2 eslint and golangci-lint. It does not count a ruff `ERA001` if its line in the repository is only a test citation or a flow citation (ADR-8). Summary `lint`. |
| `secrets` | Reads a gitleaks JSON report on stdin. Summary `secrets`. |
| `verdict [--expect A,B,…]` | Reads summaries on stdin. Writes `debt: N items · planned requirements: N (IDs)`, then `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. |
| `catalog` | Writes the catalog and the traceability matrix (Markdown, stdout). |
| `id` | Writes a new random 6-hex ID. The repository does not contain this ID. |
| `spec-sync [--check]` | Uses the network to find newer releases of the base and of instrumentum. rc 1: new releases. rc 0: up to date. rc 2: the tool cannot read the remote. `--check` is the name that the base uses (rule 23). It changes nothing. The order shows a withdrawn release as ignored. |
| `clones` | The L3 clone gates (ADR-10). Rule 5b finds structural clones of Python and shell units. Rule 5c finds behavioural clones of pure annotated Python functions, which it runs on seeded inputs. The verifier's `## Allowed clones (rule 5)` and the `clone A~B` debt are not findings. If N > 0, the order writes `clones: N pure functions not probed (no annotations)`. Summary `clones`. It imports the probed modules in a subprocess. Because of this, run it offline in the verification container. |
| `trace --out F -- CMD…` | L3 (ADR-11): Runs CMD with a temporary `sitecustomize`, which installs a profiler in each Python process of the run. For each different call into a function of the Python `sources`, it adds to F one JSON line `{"caller", "callee", "test", "case"}`. For each test case and process, it adds one line `{"lines": ["FILE:N", …], "test", "case"}` with the source lines that ran (§7.1 footprints). It gives the exit code of CMD. |
| `runtime --trace F` | L3. Rule 13: static callers and observed production callers. Rule 14: no `patch`, `patch.object` or `patch.dict` of a project module in the test file of a flow. Rule 15: the test file of the flow must observe each unconditional declared span. Some test cases observe all unconditional spans of the flow. In these cases, the flow must make no undeclared call to a capability with the effects write, external or irreversible. Summary `runtime`. |
| `brevity --channel pr\|report` | Reads a PR description or the final report of an agent on stdin. Outside fenced code blocks, the length limit is `brevity.pr` or `brevity.report` (§7.7, ADR-12). Summary `brevity-pr` or `brevity-report`. The verdict does not use it. CI or the agent harness runs it before publication. |
| `dominance --trace F [--pair A~B …]` | On demand only. It never runs in `scripts/verify` (§10.2, base v1.3.0). It examines each given pair, or each redundant pair that `check` and `runtime` show outside the allow list. It mutates only the Python source lines that the two cases ran (from the `lines` records of F). It makes a maximum of `dominance.mutants` mutants, in a temporary copy. It runs only those two cases against each mutant. Each run has the time limit `dominance.call_s`, and each pair has the limit `dominance.timeout`. For each pair, it writes `A ~ B: same kills …`, `keep A, delete B …`, `not redundant …` or `undecided …`. Then it writes `dominance: N pairs`. rc 0. rc 2 without `--trace` or with an incorrect pair. It never writes the repository and never mutates the full package. |
| `version` | Writes `instrumentum X.Y.Z`. |

### Gates, summaries and levels

Line 1 of the agents document gives the level (`Level: Ln`). If there is no level, the level is L3 (§0.1). `check` runs only the gates of the declared level. It does not run or show higher gates.

| Summary | Printed by | Level | Rules |
|---|---|---|---|
| `spec` | `check` | L1 | R22: header, sha256 of the copy, version in the text, §13 profile, modules |
| `testing` | `check` | L1 | §7: cases for each requirement, fallback for each file, complexity, table rows, files with zero cases, cases without assertions. From L2 with base v1.2.0, redundant cases by structure (§7.1) |
| `oracles` | `check` | L1 | §7.3: oracle protection against `main` and in the working tree |
| `hygiene` | `check` | L1 | M11/R3 changelog, §10.3 clutter, required documents, §16 conformance rows, O6 expired flags, S5 pinned tool. With base v1.2.0, M13 loose files and M12 instruction references |
| `brevity` | `check` | L1, base v1.2.0 | §7.7: comments, docstrings, branch commit messages |
| `releases` | `check` | L1 | R23 applied to the artifact of the project. Only if `releases` is configured. If not, `1 OK` |
| `tests` | `run-tests` | L1 | §7: failures, errors, skips, time, zero tests |
| `lint` | `lint` | L1 | §7.6 |
| `secrets` | `secrets` | L1 | §8 |
| `trace` | `check` | L2 | R1 (grammar, verb, summary, enums, correct effects), R2 granularity, R4, R5a, R7, R8, R9 |
| `flows` | `check` | L2 | R12, R13 (flows and static callers), R14 citation (optional), S4 externals (optional) |
| `process` | `check` | L2, base v1.2.0 | R25 (instruction bindings), R26 (criterion before code). With base v1.4.0, also R27: the `Impact:` trailer of each branch commit that edits an existing capability or contract (ADR-14) |
| `graph` | `scripts/verify` around `graph check` | L2 | R16–R20 |
| `evals` | `evals` | L2 | R21 |
| `clones` | `clones` | L3 | R5b–5c |
| `runtime` | `runtime --trace F` | L3 | R13 (static and observed callers), R14 (mocks only at external boundaries), R15 (span audit). With base v1.2.0, redundant cases by footprint (§7.1) |

`check` applies rule 11 (debt) to the findings of each gate before it writes them. The summary of the gate that owns the kind of a stale debt item shows that item. `hygiene` owns the `[rule N] object` entries.

Without `--expect`, `verdict` expects these summaries:

- L1: `spec, testing, oracles, hygiene, releases, tests, lint, secrets`.
- L2: also `trace, flows, graph, evals`.
- With base v1.2.0 or later: also `brevity` (L1) and `process` (L2).
- Each name of `verify.extra_summaries` in the configuration.
- L3 (declared, or a header without `Level`): also `clones` and `runtime`.

With base v1.2.0 at L2 and L3, its transparency line ends with ` · review-only instructions: N` (rule 25). A missing expected summary counts as one failure (`NAME (no summary: the gate did not finish)`). At L3, a missing summary shows `NAME (no summary: an L3 gate; run it as templates/scripts/verify does at L3, or declare L2)` (ADR-9, `36391d`).

The output on stderr has one `[FAIL] NAME: F failures, S skips` line for each summary that is not green. Then it has `summary: N checks OK · F failures · S skips` and `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. rc is 0 only for a verified result. At L3, `check` does not do the static part of rule 13 (callers). `runtime` does it and shows the union of static and observed callers (ADR-11).

## Configuration (`instrumentum.json`, at the root)

All keys are optional. The defaults below are the standard grammar of the base (§4.1). An unknown key at any level is a configuration error (rc 2). Because of this, a typing error never disables a gate silently. Without `instrumentum.json`, each order uses these defaults. This includes `graph`.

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

- `sources`, `docs`, `tests`: Globs relative to the root (`**` is recursive). `sources` are the tagged production files. The suffix of each file sets its language. `.py` is Python. `.sh`, `.bash` or a file with a `bash`/`sh` shebang on its first line is shell. Other files can have block tags (below), but they have no units.
- `documents`: The paths of the governed documents. `overview` gives the documents that must show the `high` capabilities (rule 4). The `required` documents must exist (§10).
- `grammar.fields`: Canonical field → the word that the project uses in the second line of a tag. `grammar.importance` and `grammar.effects`: canonical value → project word. `public_surface`: the `type` values that rule 13 does not put in flows.
- `grammar.verbs`: The closed verb vocabulary. `verbs_from` (optional) is `{"file": PATH, "pattern": REGEX}`. The first line of FILE that matches REGEX gives a verb list in group 1, with commas between the verbs. This list replaces `verbs`.
- `grammar.summary_forbid` (optional): A regex that the summary must not match, for example file names.
- `grammar.requirements.format`: There are two formats.
  - `line`: Each requirement is on its own line: `[req:ID] title · criterion: … · method: M · priority: P · status: S`. The tool ignores lines that start with `#`, `//`, `-`, `>` or a backtick.
  - `table`: Rows `| \`ID\` | … |` in the Markdown section whose heading is equal to `section`. `columns` is `{"count": 5, "id": 0, "title": 1, "method": 3, "status": null}`. The cell indexes start at zero. `status: null` makes each row `active`.
  - The method letters are `T`, `I`, `A` and `D`. The tool matches a method cell by its first letter.
- `grammar.flows.fields`: The field names of the second line of a flow. The tool splits the spans value on `,` and on `->`, `->?` and `→`. Each element is a 6-hex ID. `->?` marks a conditional edge. A flow is `[fl:ID] name: …` at the start of a line of the architecture document. Its fields line comes after it.
- `grammar.test_citation`: The keyword of test citations: `# req: ID` or `// req: ID` at the start of a line. The tool reads citations from the `tests` files and from the `evals.invariants` files. An invariant is a test of the purpose (rule 21). Only the `tests` files count for the test budget. `flow_citation` (optional, rule 14): the verification file of a flow must contain this keyword as `# fl: ID`, or the literal `[fl:ID]`.
- `testing.dialect`: There are two dialects.
  - `python`: Test cases are `test*` functions that `ast` finds. `ast` also calculates the complexity.
  - `shell-cases`: A case starts at each line that matches `case_pattern`, for example `^caso\s`. Its body continues until the next case. The tool reads requirement citations in the case. If the case cites no requirement, it reads the file header before the first case. Complexity = 1 + `if|elif|for|while|until|&&|\|\|` outside comments and quoted strings. A table is a heredoc that supplies a loop: `done <<WORD … WORD`. Its lines that are not empty are rows.
- `testing.runner`: `python-unittest` (built-in, finds `test*.py` in `dir`) or `junit` (only `--junit` files). `unit_ms`: the time limit for each test case.
- Assertions (ADR-7):
  - A Python case asserts if it contains an `assert` statement, or a call whose name starts with `assert` or is `fail` or `raises`. A function or method of the same file that the case calls by name (also through other calls) can also contain it.
  - A shell case asserts if a line of its body outside comment lines matches the regex `assertion`. The tool searches for the regex, which is not anchored. Only `shell-cases` uses it.
- `oracles`: Protected path prefixes. `requirements: true` also protects the requirements document, which is a change of its text. The tool ignores the blocks between `<!-- BEGIN GENERADO -->`/`<!-- END GENERADO -->` or `<!-- BEGIN GENERATED -->`/`<!-- END GENERATED -->`. `trailer`: the authorization line `TRAILER: name`. Each commit of the branch since `merge-base main HEAD` that changes these files must have it. `main`: the base branch.
- `changelog`: The labels of each `### element` section: the state line, the changes list and the text that starts the retired part. `forbidden`: regexes that must not occur in the current part, for example a function list that a person keeps by hand.
- `debt.format`: There are two formats.
  - `section`: Lines `` - `ENTRY`: reason `` in the section of the conformance document whose heading is `section`.
  - `tsv`: The file `file`, with `KIND<TAB>KEY<TAB>reason` lines and `#` comments.
  - The grammar of ENTRY and KEY is in «Debt» below. `kinds`: project word → canonical kind.
- `conformance.rows`: The row keys (the first cell of a Markdown table row of the conformance document). Each key must occur one time only. The last cell must start with one of the `states` (not case-sensitive, `*` removed).
- `testing.integration`: Globs of the test files of the integration layer (§7.1). Their cases have their own budget for each requirement (debt key `integration:ID`). They use the time limit `testing.integration_ms`, not `unit_ms`. The tool matches JUnit cases by their `file` attribute (`331777`).
- `rules.granularity` (rule 2): There are two values (`1673f5`).
  - `public`: Each top-level public function of the sources. The tag of their caller covers private `_helpers`.
  - `base`: The default of the base. Also each top-level private Python function whose observed effects are not `none`.
- `hooks`: Function names that rule 13 uses as called by a framework: the public API of a library, entry points and framework callbacks.
- `flags` (O6, optional): `{"registry": PATH, "usage": REGEX|null}`. Each flag is a line `[flag:NAME] owner: X · requirement: ID · removal: TEXT · expires: YYYY-MM-DD`. Today is the UTC date, or `INSTRUMENTUM_TODAY` (YYYY-MM-DD) if it is set.
- `releases` (optional, rule 23 applied to the artifact of the project): There are two forms (`0a68e3`).
  - `{"manifest": "releases-manifest.json", "artifact": PATH}`: a file of the tree. The tool reads it at each tag with `git show`.
  - `{"manifest": …, "build": [ARGV…]}`: a command that runs with the root as working directory. `{src}` is replaced by a directory with `git archive` of the tag. `{out}` is replaced by the output file.
  - `"version_file": PATH, "version_pattern": REGEX` give the current version.
  - Each manifest entry has `version`, `tag`, `sha256_12`, `breaking` and `migration_notes`. A published release that a project must not adopt has `"withdrawn": true`. Its tag stays, and the tool continues to check it. `spec-sync` never shows it. The current version cannot be withdrawn.
- `tool` (optional): `{"path": PATH, "sha256_12": HEX12, "version": "X.Y.Z", "repo": URL}`. It is the pinned copy of `instrumentum.pyz` in the adopting project (S5). `spec-sync` looks for newer releases at `repo`.
- `rules.effects`: The adapters that check the effects.
- `rules.bindings`: There are two values.
  - `reach`: From the units that it names, the cited test file reaches the capability through the derived `calls` graph.
  - `mention`: The cited test file contains, as plain text, the unit, its ID, its file name or stem, or its `object.verb`. It also cites one of the requirements of the tag. This value is weaker than `reach`. It is for languages without a call graph.
- `rules.intent_similarity`: null, or a threshold for rule 5a. Rule 5a compares the words of the summaries (Jaccard on lower-case words) of capabilities that do not name each other in `distinct_from`.
- `rules.callers`: `all` (each function of the sources) or `tagged` (only tagged function units).
- `rules.externals`: null or `{"section": HEADING}`. The IDs of the first column of that table in the requirements document must match the `ext:` nodes of the stored graph one to one.
- `evals`: The scenario directory, the invariant files, `command`, the display name of the program in transcripts and the step timeout. `command` is optional. It is the argv of the program of the project, and the tool adds each scenario step to it. The tool resolves relative paths from the root, for example `["bash", "bin/tool"]`. If it is null, instrumentum runs itself.
- `verify.extra_summaries`: More summaries that the verdict must get.
- `testing.redundancy` (base v1.2.0, §7.1): A threshold for the shingle Jaccard similarity of two test cases. A shingle has `clones.shingle` tokens, or it is the full body if the body is shorter. Two test cases of one layer that cite a common requirement are redundant at this threshold. The verifier writes accepted pairs as `` - `FILE:CASE, FILE:CASE`: reason `` under `## Allowed redundant tests (§7.1)` in the conformance document.
- `brevity` (base v1.2.0, §7.7): Limits in characters (`comment_block` in lines). `paths`: globs of the files whose comments and docstrings the tool measures. If it is null, the tool measures the sources and the tests.
  - The tool measures a comment from its marker.
  - It does not count tag lines with their fields line, citation lines and the comment block at the start of a file. Tag lines and citation lines stop a run of comment lines.
  - It measures the commit messages of the commits of `merge-base(main, HEAD)..HEAD` that are not merges. It does not count a last paragraph of the body that has only `Name: value` trailer lines.
- `files.categories` (base v1.2.0, M13): Category name → globs. Each tracked file must match one of them or an implicit category. The implicit categories are the `sources`, `tests` and `docs` globs, the documents, the evals scenarios and invariants, the stored graph, `instrumentum.json`, the paths of `tool`, `flags`, `releases` and `debt.file`, `.gitignore`, `.gitattributes` and `LICENSE*`.
- `dominance` (§10.2):
  - `mutants`: The maximum number of mutants for one pair. If there are more, the tool uses a seeded sample.
  - `timeout`: The time budget of one pair in seconds. `call_s`: the time budget of one case run.
  - `command` (optional): The argv that runs one case. The tool replaces `{module}` (the test file relative to `testing.dir`, with dots), `{case}` (its qualified name) and `{file}`. If it is null, the tool runs `python3 -m unittest {module}.{case}` with `testing.dir` and the root on `PYTHONPATH`.
  - Mutations: It swaps one comparison operator. It swaps `and`/`or`. It removes `not`. It swaps `+`/`-`. It adds one to an integer. It negates a boolean. It replaces a returned value with `None`.
- `process.impact_commits` (base v1.4.0, rule 27): The maximum number of commits since the merge-base that rule 27 checks. The tool does not count merge commits. A longer branch fails one time with `[rule 27] branch` (M4). The default is 100.
- `process.sections` (base v1.2.0, rule 25): The headings (the text after the `#` marks) of the agents document whose top-level list items are instructions. If it is null, all sections have instructions.
  - A binding is `` `gate: NAME, NAME` `` or `` `gate: review-only` `` on the first line of the item.
  - A name is a summary that the verdict expects at the declared level. A name can also be a gate of Appendix A (`G-SPEC`, `G-TEST`, `G-LINT`, `G-HYGIENE`, `G-TRACE`, `G-GRAPH`, `G-EVAL`, `G-CLONE`, `G-FLOW`, `G-PROCESS`) if the verdict expects one or more of its summaries.
- `clones` (L3, ADR-10):
  - Rule 5b compares units of `min_tokens` or more normalized tokens. It uses the Jaccard similarity of their shingles of `shingle` tokens. MinHash bands give candidates, and the exact similarity decides. A similarity of `threshold` or more fails.
  - Rule 5c probes tagged top-level Python functions with `effects: none`, more than `min_statements` statements and supported annotations. The supported annotations are int, float, str, bool, None, `list[...]`, `dict[str, ...]` and `Optional`/`X | None`.
  - Rule 5c groups the functions by signature. It probes them on boundary inputs and on `probes` inputs from `seed`. Each call has the limit `call_ms`, and the full probe has the limit `timeout`.
  - A pair is a behavioural clone if each output agrees and the generated inputs gave two or more different values. An output is a value (floats to 12 significant digits) or an exception type.
  - The verifier writes accepted pairs as `` - `FILE:QUALNAME, FILE:QUALNAME`: reason `` under `## Allowed clones (rule 5)` in the conformance document. A listed pair that is not a clone now fails.

### Tags

```
# [fn:ID] object.verb: outcome, ≤ summary_max characters
#   type: K · importance: I · effects: E · distinct_from: -|ID,… · verification: PATH|- · requirement: ID,…
```

The comment marker can be `#` or `//`. The tool splits the fields line on ` · ` into `name: value`. All six canonical fields (by their configured names) must be present. The tag is for the definition on the first line after it that is not a comment. A definition is Python `def`/`async def`/`class`, shell `name() {` or `function name`, JS `function` or Go `func`. If that line is not a definition, the tag is a **block tag**: it is for the file, not for a symbol. `ov` is the text before the first `:` of the summary.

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

In the `section` format, an ENTRY is `[rule N] object` (kind `failure`) or `KIND KEY[=N]`. Plain kinds hide the matching finding. An entry that matches no finding fails (`[rule 11] ENTRY: expected a current violation…`). Counted kinds are a ratchet:

- An observation above the limit without an entry fails with the rule of the gate.
- With an entry, a count more than N fails with the rule of the gate.
- With an entry, a count that is not exactly N fails with rule 11. An observation in the limit also fails with rule 11. The debt can only decrease.

## Invariants

| Invariant | Test |
|---|---|
| `graph` gives the transcripts of its golden scenarios | `evals/scenarios/graph-*` |
| A typing error in `instrumentum.json` never disables a gate | `tests/test_config.py` |
| The standard grammar and its Spanish description give the same model | `tests/test_grammar.py`, `evals/invariants.py` |
| The work of `check` increases linearly: it extracts the names of each body one time and crosses them with an index | `evals/invariants.py` (scale) |
| Two builds of `instrumentum.pyz` have the same bytes | `tests/test_build.py`, `scripts/verify` |
| `VERIFIED` only with each expected summary, zero failures and zero skips | `tests/test_tools.py` |

## Flows

Each flow gives the expected call edges in `spans` (`->?` = conditional). `instrumentum graph` derives the observed `calls`
edges, and rules 12–13 compare them.

[fl:af28e7] repo.check_flow: instrumentum check → one summary for each gate of the declared level
  trigger: instrumentum check · spans: e0bd8c -> 52fef0, e0bd8c -> 9a848b, 9a848b -> 7aad7d, 9a848b ->? 3ff7fa, 9a848b -> 1714dc, 9a848b -> 234f83, e0bd8c -> 54fdb3, 54fdb3 -> 47d792, 54fdb3 -> 2b94ae, 2b94ae -> 776bf2, 54fdb3 -> 29bef4, 54fdb3 -> b3774a, 54fdb3 -> 6cce23, 54fdb3 -> 74f970, 54fdb3 -> e737d8, 54fdb3 -> 5360bc, 54fdb3 -> 52581e, 54fdb3 -> 9680c5, 54fdb3 ->? 5b4580, 54fdb3 ->? 41c54f, 41c54f ->? a4c1f7, 41c54f ->? ad7c8d, 54fdb3 ->? 24c9b9, 54fdb3 ->? c9dfbf, c9dfbf -> e5766f, 54fdb3 ->? 7614bf, 54fdb3 ->? 5e0a77, 5e0a77 -> a6c18b, 5e0a77 ->? e8282b, 54fdb3 ->? fd6108, 54fdb3 -> a04471, 54fdb3 -> 566a5e, 54fdb3 ->? e65ab2, 54fdb3 ->? f3d4d6, 54fdb3 ->? 5bfb57, 54fdb3 ->? 5405d1, 54fdb3 ->? b6bdf8, b6bdf8 ->? 1969b6, 54fdb3 ->? 053131, 54fdb3 ->? acd201, acd201 ->? 7de27b · output: debt line and summaries spec, testing, oracles, hygiene, releases (and trace, flows from L2; brevity, and process from L2, with base v1.2.0); rc 1 if a failure occurs · verification: tests/test_l1.py · requirement: b0224f,05f2c7,0ca988,dc5a17,0cda1c,3cb694,3ebf26,c37db9,3ef31f,4138e4,5e12bf,67771c,6a3885,6f21a9,740ad9,755ab7,050c63,03438d,982ac5,317b2a,cf3c56,0bd87b,8204df,ba66a1,29572c,1c6b0d

[fl:e9ed6c] graph.check_flow: instrumentum graph check → failures by rule or rc 0
  trigger: instrumentum graph check · spans: e0bd8c -> 8a98f8, 8a98f8 -> 1830e1, 1830e1 -> 52fef0, 8a98f8 -> 3b8201, 8a98f8 ->? 58634a, 8a98f8 ->? e5766f, e5766f -> 9a848b, 8a98f8 -> 940a3f, 940a3f -> b45b46, 8a98f8 -> 5f655f, 5f655f ->? 4418ec, 5f655f ->? 68eef7, 5f655f -> 611cda · output: «graph: N nodes, N edges; N failures» and failures of rules 16, 17, 20 · verification: tests/test_graph.py · requirement: 001843

[fl:7a79a8] graph.query_flow: instrumentum graph neighbors or summary → bounded neighbors or counts
  trigger: instrumentum graph neighbors --id ID · spans: e0bd8c -> 8a98f8, 8a98f8 -> 3b8201, 8a98f8 ->? e5766f, 8a98f8 -> 7496b9, 8a98f8 ->? 84305b · output: neighbors with a truncation notice, or an rc that is not 0 for incorrect input · verification: tests/test_graph.py · requirement: 001843

[fl:9971fd] graph.impact_flow: instrumentum graph impact → dependents of a change and its Impact trailer, or its tests
  trigger: instrumentum graph impact · spans: e0bd8c -> 8a98f8, 8a98f8 -> 7de27b, 7de27b -> 52fef0, 7de27b ->? 3b8201, 7de27b ->? 6cbc24, 6cbc24 -> 9a848b, 6cbc24 -> 52fef0, 6cbc24 -> 3b8201, 7de27b ->? 1830e1, 7de27b ->? 58634a, 7de27b ->? e5766f, 7de27b ->? 9a848b, 7de27b ->? 6c6853, 7de27b ->? b0e6e8, 8a98f8 ->? 58634a, 8a98f8 ->? 940a3f · output: one block for each changed ID and «Impact: HEX», the selected test files with --tests, or «impact: no existing capability or contract changed»; rc 2 on an unknown revision · verification: tests/test_impact.py · requirement: 09c928,f0eb04

[fl:c6b8b1] graph.mutate_flow: instrumentum graph add-node, add-edge or remove → atomic write of the canonical stored layer
  trigger: instrumentum graph add-node · spans: e0bd8c -> 8a98f8, 8a98f8 -> 3b8201, 8a98f8 ->? 8c665b, 8a98f8 ->? 8dcbcc, 8a98f8 ->? 93b755, 8c665b -> 4c9864, 8dcbcc ->? 4c9864, 93b755 ->? 4c9864, 4c9864 -> b45b46, b45b46 -> 4418ec · output: canonical file, or rc 1 and no write · verification: tests/test_graph.py · requirement: 001843

[fl:57515f] tests.judge_flow: instrumentum run-tests → test outcome from JUnit XML
  trigger: instrumentum run-tests · spans: e0bd8c -> e12f20, e12f20 -> 566a5e · output: == SUMMARY tests …; rc 1 with failures, slow tests or skips; rc 2 if the tool cannot read the XML · verification: tests/test_tools.py · requirement: 1341c2

[fl:8acfbd] findings.judge_flow: instrumentum lint or secrets → failures from third-party findings, without secret values
  trigger: instrumentum lint · spans: e0bd8c ->? d0e49c, d0e49c -> 776bf2, d0e49c -> 566a5e, e0bd8c ->? b9c6a7, b9c6a7 -> 566a5e · output: == SUMMARY lint … or == SUMMARY secrets … · verification: tests/test_tools.py · requirement: 1d41b8,1e0a80,dfd56e

[fl:42911d] verdict.emit_flow: instrumentum verdict → VERIFIED (Ln) or UNVERIFIED (Ln)
  trigger: instrumentum verdict · spans: e0bd8c -> b5dddf, b5dddf ->? 1969b6, b5dddf ->? 0dcd71 · output: verdict with two states and the level · verification: tests/test_tools.py · requirement: 39dcf0,982ac5,8204df

[fl:9fbf38] evals.run_flow: instrumentum evals → comparison of golden transcripts and invariants
  trigger: instrumentum evals · spans: e0bd8c -> 1967f5, 1967f5 -> 566a5e · output: == SUMMARY evals … with the first differing line · verification: tests/test_evals_sync.py · requirement: ab18fe

[fl:eab918] clones.find_flow: instrumentum clones → structural and behavioural clone pairs that the verifier did not allow
  trigger: instrumentum clones · spans: e0bd8c -> 2916ad, 2916ad -> 7ff8e9, 2916ad -> 566a5e · output: == SUMMARY clones … with one failure for each clone pair · verification: tests/test_clones.py · requirement: d2a46b,d33e7f

[fl:30a44a] runtime.audit_flow: instrumentum trace, then instrumentum runtime → rules 13–15 on the observed calls
  trigger: instrumentum runtime · spans: e0bd8c ->? 13468e, e0bd8c ->? 9a57ca, 9a57ca -> 5e0a77, 9a57ca -> 566a5e, 9a57ca ->? 6246c6 · output: == SUMMARY runtime … with one failure for each missing caller, internal mock, unobserved span or detour (at L3, `check` does not do the rule 13 callers, this flow does them) · verification: tests/test_runtime.py · requirement: d7f589,0f8b85,4e1734

[fl:6601ab] text.judge_flow: instrumentum brevity --channel pr|report → a PR description or an agent report in its limit
  trigger: instrumentum brevity --channel pr · spans: e0bd8c -> f8ebb3, f8ebb3 -> 566a5e · output: == SUMMARY brevity-pr … or == SUMMARY brevity-report …; rc 1 above the limit, 2 without a valid channel · verification: tests/test_base120.py · requirement: 37a45a

[fl:645d0a] tests.dominance_flow: instrumentum dominance --trace F → one decision for each disputed test pair from limited mutation
  trigger: instrumentum dominance --trace F · spans: e0bd8c -> 253fed, 253fed -> b495b8, 253fed ->? 5405d1, 253fed ->? 6246c6 · output: one line for each pair (same kills, keep and delete, not redundant, undecided) and `dominance: N pairs` · verification: tests/test_dominance.py · requirement: 359533

[fl:6419c7] repo.inspect_flow: instrumentum catalog, id or spec-sync → generated catalog, a new ID or newer releases
  trigger: instrumentum catalog · spans: e0bd8c ->? cd41c6, e0bd8c ->? 39b13d, e0bd8c ->? d82b68 · output: Markdown on stdout, one ID, or release lines with rc 1/0/2 · verification: tests/test_tools.py · requirement: 78d687,7a6fa3,9b5d30

[fl:e65412] repo.verify_flow: scripts/verify → VERIFIED (Ln) or UNVERIFIED (Ln) of this repository
  trigger: scripts/verify · spans: fd94c4 -> 5e89f3, 5e89f3 -> 6694e0, 6694e0 -> 6645b5, 5e89f3 -> e0bd8c, fd94c4 -> b76f7e, b76f7e -> a03709 · output: summaries of each gate, with the build and the example repository, and the verdict · verification: tests/test_verify.py · requirement: c84c23,a4ca75,be7b3e

[fl:ca76de] junit.report_flow: a shell test suite records its cases and writes them as JUnit XML for run-tests
  trigger: junit_write FILE SUITE · spans: 74867c -> 715fc5 · output: one JUnit XML suite with escaped names and messages · verification: tests/test_junit.py · requirement: 90c0e5

[fl:cf881e] template.verify_flow: the scripts/verify of an adopting project → VERIFIED (Ln) or UNVERIFIED (Ln)
  trigger: scripts/verify (copied from templates/) · spans: a03709 -> b45e7f, b45e7f -> a18ef5 · output: summaries of the built-in gates and of the steps of the project, and the verdict · verification: tests/test_verify.py · requirement: be7b3e,4e7c09
