# instrumentum-mechanicum requirements

> Base: line 1 of `AGENTS.md` declares it. This file uses the standard grammar of the base (§4.1). This file is a protected oracle (M6). The writer of the code does not edit it. A commit that changes it must have `Oracle-authorized-by:`. The criteria refer to the contract in `docs/ARCHITECTURE.md`: orders, summaries, configuration keys and the failure line.

Method: `T` = an automated test in `tests/` (or a scenario in `evals/`) that cites the requirement with `# req: ID` at the start of a line in the test.

## Active requirements

### Distribution and command line

[req:a4ca75] The system must be published as one reproducible file that runs with Python ≥ 3.11 and only the standard library · criterion: `scripts/build --out F` builds `F` as a zipapp of the `instrumentum/` package, with `python -m zipapp` semantics. The zipapp has a `#!/usr/bin/env python3` interpreter line, sorted entries, fixed timestamps and fixed permissions. Two builds give identical bytes. `python3 F version` writes `instrumentum X.Y.Z` with the `VERSION` of `instrumentum/__init__.py`. The package imports no module outside the standard library · method: T · priority: high · status: active

[req:03438d] The system must read its configuration from `instrumentum.json`, with the standard grammar as default, and reject the items that it does not understand · criterion: Without `instrumentum.json`, each order uses the defaults of `docs/ARCHITECTURE.md`. An unknown key at any level, a value of the incorrect JSON type or incorrect JSON stops the order with rc 2. Then stderr shows `instrumentum: config: …` with the key path (for example `grammar.feilds`) · method: T · priority: high · status: active

[req:050c63] The system must accept a project grammar that the configuration describes (field names, vocabularies, requirement table, flow fields, test dialect) without project code · criterion: A repository uses a Spanish grammar that only `instrumentum.json` describes. The fields are `tipo`, `importancia`, `efectos`, `distinto de`, `verificación` and `requisito`. The values are `alta|media|baja` and `ninguno|lee|escribe|externo|irreversible`. The requirements are in a 5-column table. The flows have `disparador`, `pasos` joined by `→`, and `salida`. The shell tests have `caso` blocks. After translation of the vocabulary words, its `catalog` output is the same as the output of the same repository in the standard grammar · method: T · priority: high · status: active

[req:e62a42] The system must reject arguments that an order does not define · criterion: These orders stop with rc 2 and `instrumentum: unexpected argument …` on stderr, and do not run: `check`, `evals`, `lint`, `secrets`, `catalog`, `id` and `version` with an argument, and `spec-sync` with an argument other than `--check`. `--check` is the name that the base uses (rule 23). `spec-sync --check` does the same as `spec-sync` · method: T · priority: medium · status: active

### Graph (rules 16–20)

[req:001843] The system must supply the project graph (§4.4, rules 16–20) as the `graph` order · criterion: Each golden scenario `evals/scenarios/graph-*` (`impact-radar`, `seed-and-guard`, `stale-and-secret`, `custom-grammar`) gives its transcript (rc, stdout, stderr). The summary line is `graph: N nodes, N edges; N failures`, and errors are `instrumentum: MESSAGE`. The derived layer uses the grammar of `instrumentum.json` (fields, vocabularies, requirement table, flow fields). It also uses its top-level `sources`, `docs`, `tests` and `graph` keys, or the defaults if the file does not exist. The order reads no other configuration file · method: T · priority: high · status: active

### L1 gates

[req:05f2c7] The system must do an offline check that the adopted base is not changed (G-SPEC, rule 22) · criterion: `check` fails with `[rule 22]` in these conditions: Line 1 of the agents document is not a full `Mandatory-Base` header. Line 1 of the conformance document is different. The sha256 (first 12 hex) of the configured spec copy is different from the header. The version in the text of the copy (`> **Version X.Y.Z`) is different. The profile is not a bold profile name of the §13 table of the copy. A module is outside `S, I, A, O, D, T`. A correct repository gives `== SUMMARY spec: 1 OK, 0 FAIL, 0 SKIP ==` · method: T · priority: high · status: active

[req:0ca988] The system must use static analysis to limit the test effort (G-TEST, §7.1) for Python tests and shell-cases tests · criterion: `check` fails with `[rule §7]` if more than `max_cases` test cases in all test files cite a requirement. It also fails with `[rule §7]` if a test file without citations has more than `max_cases` cases, or if a test file has zero cases. It fails with `[rule §7-ccn]` if a case has a complexity above `max_ccn`. It fails with `[rule §7-table]` if a data table has more than `max_rows` rows. The debt ratchet applies to each counted observation above its limit. The tool does not count a citation in a string or a citation that is not at the start of a line · method: T · priority: high · status: active

[req:331777] The system must give a test budget to each layer (§7.1: 5 cases for each requirement in each layer, unit 500 ms, integration 5 s) · criterion: `testing.integration` gives the globs of the integration test files (default none). `check` counts the cases that cite a requirement in these files separately from the other cases (debt key `integration:ID`). Because of this, 5 unit cases and 5 integration cases of one requirement pass, and a sixth case in one of the layers fails with `[rule §7]`. If the JUnit `file` of a case is an integration test file, `run-tests` uses the limit `testing.integration_ms` (default 5000) for it, not `unit_ms` · method: T · priority: high · status: active

[req:dc5a17] The system must fail a test case that has no assertion (G-TEST, §7: more than 0 assertions) for Python tests and shell-cases tests · criterion: `check` fails `testing` with `[rule §7] FILE:CASE: expected > 0 assertions; observed 0` in two conditions. First: a Python test case contains no `assert` statement and no call whose name starts with `assert` or is `fail` or `raises`. This applies to its body and to the functions or methods of the same test file that it calls by name, also through other calls. Second: a shell case has no line outside comments that matches the `testing.assertion` regex. A case that asserts only through such a helper passes. A debt entry `no-assert FILE:CASE` hides the failure. If no case matches the entry, it fails with rule 11 · method: T · priority: high · status: active

[req:0cda1c] The system must protect the oracles (§7.3, M6) · criterion: In a git repository, `check` fails with `[rule §7.3]` for each commit of `merge-base(main, HEAD)..HEAD` that has no line `TRAILER: name` in its message and that changes a protected prefix. This also applies to a commit that changes the text of the requirements document outside generated blocks. `check` also fails for each uncommitted or untracked change in those paths. An authorized commit passes. Without a `main` branch, it fails with `[rule §7.3] git: expected a main branch to compare with` · method: T · priority: high · status: active

[req:1341c2] The system must judge test results from JUnit XML for all languages (G-TEST, §7.1, §7.5) · criterion: `run-tests --junit F…` fails (`[rule §7]`) for each failed case or error case. It also fails for each case that is slower than `unit_ms`, if no `time` debt entry increases its limit. It also fails if there are zero cases. It counts skipped cases as SKIP. It writes `== SUMMARY tests: OK, FAIL, SKIP ==`. If a case failed or was skipped, it stops with rc 1. Without `--junit` and with the runner `python-unittest`, it finds and runs `test*.py` of `testing.dir`. It makes JUnit XML (written to `--junit-out` if given) and judges it in the same way. If it cannot read the XML, it stops with rc 2 · method: T · priority: high · status: active

[req:1d41b8] The system must change pinned linter output into failures (G-LINT, §7.6) · criterion: `lint` reads stdin. Each ruff finding (`FILE:L:C: CODE text`) or shellcheck gcc finding (`FILE:L:C: level: text [SCnnnn]`) fails with `[rule §7.6]`. A `lint-disabled` entry that covers its tool, path prefix and code is the exception. The counts for each `TOOL:FILE:CODE` obey the debt ratchet. The order ignores tool summary lines (`Found N errors.`, `All checks passed!`). Each other line that is not empty fails as unreadable. Summary `lint` · method: T · priority: high · status: active

[req:dfd56e] The system must not count a requirement citation or a flow citation as commented-out code (G-LINT, §7.6) · criterion: `lint` ignores a ruff `ERA001` finding if its line in the file (read from the repository) matches the test citation (`# req: ID`, keyword `grammar.test_citation`) or the flow citation (`grammar.flow_citation`). An `ERA001` finding on a different line, or on a file that the order cannot read, continues to fail with `[rule §7.6]` · method: T · priority: high · status: active

[req:1e0a80] The system must report secrets that gitleaks finds without their value (G-HYGIENE, M8) · criterion: `secrets` reads a gitleaks JSON report on stdin. It fails with `[rule §8] secret RULE in FILE:LINE` for each finding. It never writes the `Secret`, `Match` or `Line` fields. An empty list passes. JSON that it cannot read fails. Summary `secrets` · method: T · priority: high · status: active

[req:b45324] The system must give adopting projects a pre-commit secret scan of the staged changes (§8) · criterion: `templates/hooks/pre-commit` runs the pinned gitleaks image offline on the staged changes of the repository (`git --staged`, redacted). If gitleaks reports a finding or cannot run, the hook stops with an exit code that is not zero, and the commit does not occur. If the staged changes are clean, it stops with exit code 0 · method: T · priority: medium · status: active

[req:39dcf0] The system must write a verdict with two states and the declared level, only when each expected gate gave its report (§7.5) · criterion: `verdict` reads summary lines on stdin. It writes `VERIFIED (Ln)` with rc 0 only if each expected summary of the level is present with 0 FAIL and 0 SKIP. The expected summaries also include `verify.extra_summaries`, or they are exactly the `--expect` list. A missing summary is a failure with the name `NAME (no summary: the gate did not finish)`. In all other conditions, it writes `UNVERIFIED (Ln)` with rc 1 · method: T · priority: high · status: active

[req:bc3870] The system must write the items that a verdict does not include (§7.5: current debt count, planned requirements, the blast radius of a skip) · criterion: Before its summary line, `verdict` writes `debt: N items · planned requirements: N`. If there are planned requirements, ` (ID, ID)` follows. For each skipped case, `run-tests` writes on stderr `[SKIP] KEY: blast radius fl:ID, fl:ID` or `[SKIP] KEY: blast radius none`. The flows in this line are the flows whose verification names the file of the case. `scripts/verify` and its template show the `[SKIP]` lines · method: T · priority: medium · status: active

[req:3cb694] The system must keep the living documents correct (G-HYGIENE, M11, rule 3, §10.3, §16.1) · criterion: `check` fails in these conditions. A changelog element (`### …`) has no state label, or has 0 or more than 3 changes (`[rule M11]`). A 6-hex ID in backticks in the current part of the changelog is not a requirement, a capability, a flow or an ID of the retired part (`[rule 3]`). A `changelog.forbidden` regex matches the current part (`[rule 3]`). An untracked file that is not ignored exists (`[rule §10.3]`). A `documents.required` file is missing (`[rule §10]`). A `conformance.rows` key does not have exactly one row, or its status is outside `conformance.states` (`[rule §16]`) · method: T · priority: high · status: active

[req:3ebf26] The system must fail on expired or unregistered feature flags (O6) · criterion: If `flags.registry` is configured, `check` fails with `[rule O6]` in these conditions. The `expires` date of a flag is before today (`INSTRUMENTUM_TODAY` overrides the date). A registry line has no `owner`, `requirement`, `removal` or `expires`. A flag cites a requirement that is not active or planned. With `flags.usage`, the sources use a flag name that is not in the registry. A flag that expires today passes · method: T · priority: medium · status: active

[req:c37db9] The system must check that the pinned copy of instrumentum is the published copy (S5) · criterion: If `tool.path` and `tool.sha256_12` are configured, `check` fails with `[rule S5]` if the sha256 (first 12 hex) of that file is different or if the file is missing · method: T · priority: medium · status: active

[req:3ef31f] The system must check the releases of a project against its manifest (rule 23 applied to the project) · criterion: If `releases` is configured, `check` fails with `[rule 23]` in these conditions. A local tag `vX.Y.Z` is not in the manifest. The artifact at that tag has a sha256_12 that is different from the manifest. The tool reads this file with `git show`, or builds it with the `build` command from `git archive` of the tag. The manifest lists the current version (from `version_file`/`version_pattern`) with a sha256_12 that is different from the artifact of the working tree. The tool cannot read the manifest · method: T · priority: high · status: active

### L2 gates

[req:4138e4] The system must validate the capability tags and the requirement chain (G-TRACE, rules 1, 4, 5a, 8, 9) · criterion: At L2, `check` fails with `[rule 1]` in these conditions: a fields line has no field, or has a value outside its vocabulary. A verb is outside the vocabulary. A summary is longer than `summary_max` or matches `summary_forbid`. A `distinct_from` ID is not a different tag. It fails with `[rule 1/5a]` for a repeated ID or a repeated `object.verb`. If `intent_similarity` is set, it fails with `[rule 5a]` when two summaries get to that value without a mutual `distinct_from`. It fails with `[rule 4]` if an overview document does not cite a `high` capability as `[fn:ID]`. It fails with `[rule 8]` if a tag cites a requirement that is missing or retired. It fails with `[rule 9]` if an active requirement with method `T` has no capability or no test that cites it. Planned requirements do not fail · method: T · priority: high · status: active

[req:5e12bf] The system must check that each tag declares at least the effects of its body (rule 1, correct effects) · criterion: For Python, `ast` examines the body and the untagged `_helpers` of the same file that it calls, also through other calls. `open` in read mode, `read_text`, `read_bytes`, `glob`, `rglob`, `iterdir`, `is_file` and `exists` are `read`. `open` with `w`, `a`, `x` or `+`, `write_text`, `write_bytes`, `mkdir`, `unlink`, `touch`, `os.replace`, `os.rename`, `os.remove`, `os.fdopen`, `os.makedirs`, `tempfile.mkstemp`, `shutil.copy`, `shutil.copytree` and `shutil.rmtree` are `write`. `subprocess.*`, `os.system`, `urllib.request.urlopen` and `socket.*` are `external`. For shell (if enabled), the tool examines the text outside comments, strings, heredocs and parameter expansions (`${…}`). Because of this, `${s//>/x}` is not a redirection. `rm`, `rmi` and `kill` are `irreversible`. `podman`, `curl`, `wget`, `gpg` and `/dev/tcp` are `external`. `mkdir`, `touch`, `chmod`, `mv`, `cp`, `install`, `tee` and a redirection to a file are `write`. A lower declared effect fails with `[rule 1] [fn:ID] OV: expected effects ≥ X` · method: T · priority: high · status: active

[req:67771c] The system must require a tag on each code unit of the declared granularity (rule 2) · criterion: At L2, `check` fails with `[rule 2] FILE NAME` for each untagged top-level Python function (`def`, `async def`) of the sources whose name does not start with `_`. It also fails for each untagged shell function of the sources. A `unit FILE:NAME` debt entry can list the unit. Then it does not fail. Classes can have a tag, but it is not necessary. The class or the callers of its methods cover the methods · method: T · priority: high · status: active

[req:1673f5] The system must supply the default tag granularity of the base (rule 2: the public surface and each unit with effects other than none) · criterion: The default of `rules.granularity` is `"public"`, the current behaviour. With `rules.granularity: "base"`, `check` at L2 also fails with `[rule 2] FILE NAME` for a top-level private Python function (`_name`) whose observed effects are not `none`. The observed effects come from its body and from the private helpers that it calls. A private pure function does not need a tag. Each other value of the key is a configuration error · method: T · priority: medium · status: active

[req:6a3885] The system must check that each capability that must have a test has a binding to one (rule 7) · criterion: A capability with importance `high` or `medium`, or with effects `external` or `irreversible`, fails with `[rule 7]` if its verification is `-` or a missing file. In `reach` mode, it also fails if no unit that the test file names gets to it through the derived `calls` graph. The test file names units with Python `module.symbol` or `from module import symbol`. If the unit is a public surface, a shell file or other file names it by path. In `mention` mode, it also fails if the test file names none of these: the unit, its ID, its file name or stem, or its `object.verb`. It also fails if the test file cites none of the requirements of the tag · method: T · priority: high · status: active

[req:6f21a9] The system must apply a debt list that can only decrease (rule 11) · criterion: In the `section` and `tsv` formats, an entry hides its matching finding. An entry that matches no finding fails with `[rule 11]`. Counted kinds obey the ratchet of `docs/ARCHITECTURE.md`. A count above the listed count fails with the rule of the gate. Each other difference fails with rule 11. `check` writes `debt: N items (rule 11)` · method: T · priority: high · status: active

[req:740ad9] The system must check flows against the catalog (rules 12–14) · criterion: At L2, `check` fails with `[rule 12]` in these conditions: a flow has no fields line or no spans. A span ID is not a capability. A flow ID is repeated, or is equal to a capability ID. A flow cites a missing or retired requirement. It fails with `[rule 13]` if no flow contains a capability whose type is not in `public_surface`. A `no-flow` debt entry can list the capability. If `flow_citation` is set, it fails with `[rule 14]` if the verification file of the flow is missing or does not cite the flow. With `rules.externals`, it fails with `[rule S4]` if the externals table and the `ext:` nodes of the stored graph are different · method: T · priority: high · status: active

[req:755ab7] The system must use static analysis to find code without a production caller (rule 13 at L2) · criterion: At L2, `check` fails with `[rule 13] FILE NAME` for each function of the sources if no production source refers to its name outside its own definition. In `tagged` mode, this applies only to tagged function units. The analysis ignores comment lines, `hooks` and dunder names. A `no-caller` debt entry can list the function. The analysis extracts the names of each file one time and crosses them with an index · method: T · priority: high · status: active

[req:78d687] The system must generate the capability catalog and the traceability matrix, and never keep them by hand (rules 6, 10) · criterion: `catalog` writes a deterministic table of capabilities, sorted by ID (ID, object.verb, type, importance, effects, file, requirements, verification). It also writes a matrix of requirements (status, capabilities, tests, flows). The planned requirements are in a separate section. It writes no file · method: T · priority: medium · status: active

[req:7a6fa3] The system must make IDs that never collide · criterion: `id` writes one random 6-hex lowercase ID. This ID does not occur as a word in a tracked or untracked file of the repository outside `.git` · method: T · priority: low · status: active

[req:ab18fe] The system must run golden scenarios and invariants that validate the purpose (G-EVAL, rule 21) · criterion: `evals` copies each `evals.scenarios/NAME/repo/` (or an empty directory) to a temporary directory. It runs each argv of `steps.json` as `COMMAND ARGV`, with that directory as the working directory. COMMAND is `evals.command`, an argv whose relative paths start at the repository root. If it is null, COMMAND is `python3 <the running instrumentum>`. The order makes the transcript `$ DISPLAY ARGV\nrc N\nSTDOUT+STDERR` and compares it with `expected.txt`. At the first difference, it fails with `[rule 21] evals NAME line K`. It runs each `invariant_*` function of the configured invariant files. It fails for each returned violation. Zero scenarios and zero invariants is a failure. Summary `evals` · method: T · priority: high · status: active

[req:9b5d30] The system must find newer releases of the base and of instrumentum, and not write to the tree (rule 23) · criterion: `spec-sync` reads `Repo` and the version from line 1 of the agents document. If `tool.repo` is set, it also reads the instrumentum repository and `tool.version`. A version counts as new only if all these conditions are true: It is greater. For the base, it is not in the evaluation log of the conformance document (rows `` | `vX.Y.Z` | ``). It has a published tag. It is in the remote `releases-manifest.json`. Its file at the tag (`BASE-TECHNICAL-SPECIFICATION.md`, or the release artifact of instrumentum) has the `sha256_12` of the manifest. The order shows tags outside the manifest as ignored. rc 1: new releases. rc 0: up to date. rc 2: the remote is unreadable · method: T · priority: medium · status: active

[req:0a68e3] The system must let a releases manifest withdraw a published release, and not move its tag (rule 23, a published tag never moves) · criterion: `spec-sync` never shows a manifest entry with `"withdrawn": true` as a new release. It writes `spec-sync: ignored vX.Y.Z: withdrawn in releases-manifest.json`. `check` (`releases`) continues to check its tag and the artifact at the tag. `check` fails with `[rule 23]` if `withdrawn` is present and is not a boolean. It also fails if the current version of `version_file` is withdrawn · method: T · priority: medium · status: active

[req:afd573] The system must scale linearly with the size of the repository · criterion: The test uses a generated repository of 1000 capabilities in 100 files. In the verification container, `graph check` and `check` at L2 each stop in less than 5 s. An implementation that compares each body with each symbol goes above that budget · method: T · priority: high · status: active

[req:b0224f] The system must run exactly the gates of the declared level · criterion: On an L1 repository, `check` writes the summaries `spec`, `testing`, `oracles`, `hygiene` and `releases`, and no L2 summary. On an L2 repository, it also writes `trace` and `flows`. A header without `Level` is L3. At L3, `check` does not report the static callers of rule 13. `runtime` reports them (`d7f589`) · method: T · priority: high · status: active

[req:36391d] The system must never certify L3 with gates that it does not run (§0.8) · criterion: At L3 (declared, or a header without `Level`), `verdict` also expects the summaries `clones` (G-CLONE 5b–5c) and `runtime` (G-FLOW runtime and span audit). A missing summary is a failure with the name `NAME (no summary: an L3 gate; run it as templates/scripts/verify does at L3, or declare L2)`, and the verdict is `UNVERIFIED (L3)`. If the two summaries are present and green, the verdict can be `VERIFIED (L3)` · method: T · priority: high · status: active

[req:90c0e5] The system must give shell test suites a method to report each case as JUnit XML without project code · criterion: A bash suite sources `templates/test/junit.sh`. It records one passing case, one failing case and one skipped case with `junit_case NAME MS [fail|skip MESSAGE]`. Then it calls `junit_write FILE SUITE`. `run-tests --junit FILE` judges the file as `== SUMMARY tests: 1 OK, 1 FAIL, 1 SKIP ==` and names the failing case. The script escapes `<`, `>`, `&` and `"` in names and messages, so the XML stays readable · method: T · priority: medium · status: active

[req:4e7c09] The verification template must run the steps of the project, in its container or on the host, and let a step replace a built-in gate · criterion: In `templates/scripts/verify`, each command of `CONTAINER_STEPS` runs in the verification image with the same isolation as the gates. Each command of `HOST_STEPS` runs on the host from the repository root, after the built-in gates. `verdict` reads their `== SUMMARY` and `[FAIL]` lines as the lines of the built-in gates. The script does not run a gate that `SKIP_GATES` names (`check`, `tests`, `evals`, `graph`, `lint`, `secrets`). Because of this, a host step must supply its summary, or the verdict counts it as missing. If the two lists are empty, the script does the same as before · method: T · priority: high · status: active

[req:be7b3e] The system must let a new project get `VERIFIED (L2)` with only the artifact, its configuration and the templates · criterion: The example repository `evals/examples/minimal-l2/` contains only `templates/`, an `instrumentum.json` and its own code, tests, evals and documents. It gets `VERIFIED (L2)` when its `scripts/verify` runs with the built `instrumentum.pyz` and the real pinned images. This is the `example` summary of the `scripts/verify` of this repository, with no stubbed tool and no addition to the example. Its `scripts/verify` is equal to `templates/scripts/verify`, except the assignments of the editable variables. Its `BASE-CONFORMANCE.md` has the same commandment titles as `templates/BASE-CONFORMANCE.md` · method: T · priority: high · status: active

[req:c84c23] A single hermetic offline command must verify this repository and give its level · criterion: `scripts/verify` runs each gate in ephemeral rootless containers with `--network none` and a read-only tree. It builds `instrumentum.pyz` two times and fails if the bytes are different. It runs instrumentum from that build. It requires each summary. It writes `VERIFIED (Ln)` only with zero failures and zero skips. `scripts/verify --prepare` builds the verification image and pulls the pinned images · method: T · priority: high · status: active

### L3 gates

[req:d2a46b] The system must find structural clones (rule 5b, Type 1/2/3) · criterion: The order `clones` normalizes each Python function or method body. It removes identifiers, argument names and comments, and keeps node kinds, attribute names, operators and constant types. It also normalizes each shell function body: it removes comments and replaces variables. It compares each pair of units of `clones.min_tokens` (default 30) or more normalized tokens. If their shingle Jaccard similarity (`clones.shingle`, default 5) is `clones.threshold` (default 0.85) or more, it fails with `[rule 5b] A ~ B: expected similarity < T; observed S`. This also applies if their tags declare `distinct_from`. A pair in the `## Allowed clones (rule 5)` section of the conformance document (`` - `A, B`: reason ``, A and B as `FILE:QUALNAME`) passes. A listed pair that is not similar now fails with `[rule 5]`. A `clone A~B` debt entry hides its pair (rule 11). The comparison of 1000 generated different functions takes less than 5 s · method: T · priority: high · status: active

[req:d33e7f] The system must probe the behaviour of pure Python functions (rule 5c) · criterion: `clones` examines pairs of tagged top-level Python functions with `effects: none` and more than `clones.min_statements` (default 3) statements. The two functions must have the same annotated parameter types: int, float, str, bool, None, `list[...]`, `dict[str, ...]` or `Optional`. It runs them in one subprocess, with a time limit for each call. It uses canonical boundary inputs and `clones.probes` (default 100) inputs generated from `clones.seed`. It fails with `[rule 5c] A ~ B: expected different outputs; observed identical on N inputs` only if each output (value, or exception type) agrees and the generated inputs gave two or more different values. Because of this, agreement only on boundary inputs never gives a failure. A constant answer to each generated input also never gives a failure, because the probe did not get to the behaviour. The order counts pure functions without usable annotations in `clones: N pure functions not probed (no annotations)`, and they do not fail. The same allow list and debt apply · method: T · priority: high · status: active

[req:d7f589] The system must observe the calls of the tests and audit flows against them (rules 13 and 15 at run time, L3) · criterion: `trace --out F -- CMD…` runs CMD with a profiler. A temporary `sitecustomize` installs the profiler, and Python subprocesses inherit it. For each different call into a function of the Python `sources` (`FILE:QUALNAME`), the profiler adds one JSON line `{"caller", "callee", "test", "case"}` to F. The caller is the nearest source frame, or `test:FILE` if a test file comes first. `test` is the test file on the stack. `case` is the qualified name of its outermost frame there, which is the test case. If there is no test file, both are empty. A Python subprocess that starts in a test case inherits its `test` and `case`. For each test case and process, the profiler also adds one line `{"lines": ["FILE:N", …], "test", "case"}` with the source lines that ran. The order gives the exit code of CMD. `runtime --trace F` fails with `[rule 13]` for each function that the static analysis finds without a production caller, unless F shows a call to it from a different production function. At L3, `check` does not do rule 13, and `runtime` does it. The `no-caller` debt applies. `runtime` fails with `[rule 15] [fl:ID] A -> B` for each unconditional declared span that the verification test file of the flow does not observe. It also fails with `[rule 15] [fl:ID] A -> B` (detour) for each undeclared call in some test cases of that file. These are the test cases that observed each unconditional declared span of the flow, or any declared span if the flow has no unconditional span. The detour is a call from a capability of the flow to a different tagged capability with effects write, external or irreversible. Calls through untagged functions count as calls between the tagged functions around them. A unit that calls itself is not a span. Summary `runtime` · method: T · priority: high · status: active

[req:0f8b85] The system must permit mocks in flow tests only at external boundaries (rule 14, L3) · criterion: The verification test file of a flow can contain `patch(...)`, `patch.object(...)` or `patch.dict(...)` calls or decorators (from `unittest.mock` or `mock`). `runtime` fails with `[rule 14] [fl:ID] FILE:LINE` for each of them whose target is a module of the Python sources of the project. For `patch`, this is a dotted name whose module part is one of the dotted names of a source file (`src/app.py` → `src.app` or `app`). For `patch.object`, this is an imported project module or one of its names. Targets outside the sources pass · method: T · priority: high · status: active

[req:33a316] The verification template must run the L3 gates, and an L3 example must get `VERIFIED (L3)` · criterion: At L3, `templates/scripts/verify` runs `clones`. Then it runs the tests one more time under `trace` (the built-in runner, or `TEST_CMD`). Then it runs `runtime --trace`. The example `evals/examples/minimal-l3/` contains only the templates, level L3 and its flows. It gets `VERIFIED (L3)` when the `scripts/verify` of this repository verifies it with the real pinned images (summary `example`). Its `scripts/verify` is equal to the template, except the assignments of the editable variables · method: T · priority: high · status: active

### Base v1.2.0 gates (process, brevity, redundancy)

[req:982ac5] The system must run the gates of base v1.2.0 only for projects that adopted it · criterion: If line 1 of the agents document declares `Mandatory-Base: v1.2.0` or later, `check` writes the summary `brevity` from L1 and `process` from L2. It also runs the v1.2.0 parts of `hygiene` (`cf3c56`, `0bd87b`), `testing` (`29572c`) and `runtime` (`4e1734`). Then `verdict` expects `brevity` from L1 and `process` from L2. With an earlier version, none of them runs and none is expected · method: T · priority: high · status: active

[req:317b2a] The system must limit the length of comments, docstrings and commit messages (§7.7) · criterion: `check` fails `brevity` with `[rule §7.7]` in the files of `brevity.paths` (default the sources and the tests). It fails for a comment longer than `brevity.comment_line` (default 100) characters. It fails for a run of more than `brevity.comment_block` (default 3) full-line comments. It fails for a Python docstring longer than `brevity.docstring` (default 200) characters. It does not count a tag line and its fields line, or a citation line. It does not count the comment block at the start of a file (from line 1, or line 2 after a shebang). Tag lines and citation lines stop a run. For each commit of `merge-base(main, HEAD)..HEAD` that is not a merge, it fails for a subject longer than `brevity.commit_subject` (default 72). It also fails for a body longer than `brevity.commit_body` (default 400), without its trailer lines (`Name: value` in the last paragraph). A `brevity FILE=N` debt entry keeps the findings of FILE at exactly N (rule 11) · method: T · priority: high · status: active

[req:37a45a] The system must limit the length of a PR description and of the final report of an agent (§7.7) · criterion: `brevity --channel pr` and `brevity --channel report` read stdin. They fail with `[rule §7.7]` if the text outside fenced code blocks is longer than `brevity.pr` (default 1500) or `brevity.report` (default 800) characters. They write `== SUMMARY brevity-pr … ==` or `== SUMMARY brevity-report … ==`. They stop with rc 1 on failure, and with rc 0 in all other conditions. A different channel or a missing channel is incorrect usage (rc 2) · method: T · priority: medium · status: active

[req:cf3c56] The system must find tracked files outside all declared file categories (M13, loose code) · criterion: In a git repository, `check` fails `hygiene` with `[rule M13] FILE` for each tracked file that matches no glob of `files.categories` (an object of category name → globs). The file must also not be in one of the implicit categories. These are the `sources`, `tests` and `docs` globs, the configured documents, the evals scenarios and invariants, the stored graph, `instrumentum.json`, the paths of `tool`, `flags`, `releases` and `debt.file`, `.gitignore`, `.gitattributes` and `LICENSE*`. A `loose FILE` debt entry hides it · method: T · priority: high · status: active

[req:0bd87b] The system must find instructions that cite items that do not exist now (M12) · criterion: `check` examines each token in backticks of the agents document and the conformance document that names a repository path. It fails `hygiene` with `[rule M12] DOC:LINE TARGET` if the path does not exist and git does not ignore it. A path has no spaces and no `<>*?{}$|@`. It is not absolute and not a URL. It ends in a known file extension, with an optional `:N`, or it contains `/` and ends in `/` or starts with an existing directory. A file name without `/` exists if a tracked file has that name. `check` also examines each 6-hex ID in backticks, or in `[req:ID]`, `[fn:ID]` or `[fl:ID]`. It fails if the ID is not a requirement, a capability, a flow or a retired ID of the changelog. The check does not read text in fenced code blocks or line 1. A `reference DOC:TARGET` debt entry hides it · method: T · priority: high · status: active

[req:8204df] The system must bind each agent instruction to a gate, or declare it review-only (rule 25) · criterion: At L2 and L3, `check` fails `process` with `[rule 25] DOC:LINE` for each top-level list item of the agents document whose first line has no `` `gate: NAMES` ``. A list item starts with `- `, `* ` or `N. ` at the start of a line, outside fenced code blocks. The items are in the sections whose headings `process.sections` lists (default all). `check` also fails for a name that is not one of these: `review-only` (alone), a summary that the verdict expects at the declared level, or a gate of Appendix A (`G-SPEC` … `G-PROCESS`) with one or more such summaries. `verdict` adds ` · review-only instructions: N` to its transparency line · method: T · priority: high · status: active

[req:ba66a1] The system must show that the criterion came before the code (rule 26) · criterion: At L2 and L3, in a git repository, `check` examines each requirement that the `requirement` field of a tag cites. If a commit of `merge-base(main, HEAD)..HEAD` added the tag and no tag cited the requirement at the merge-base, `check` fails `process` with `[rule 26] req ID`. A test file or evals invariant file that cites it (`# req: ID`) at the merge-base, or in a commit of that range that is strictly earlier, prevents the failure. The observed part is `none`, `the same commit` or `a later commit` · method: T · priority: high · status: active

[req:29572c] The system must find redundant test cases by structure (§7.1, L2) · criterion: At L2 and L3, `check` fails `testing` with `[rule §7.1] A ~ B` (`FILE:CASE`) for each pair of test cases of the same layer that cite a common requirement. Their normalized bodies (identifiers, literals and comments removed, as in rule 5b) must have a shingle Jaccard similarity of `testing.redundancy` (default 0.85) or more. This applies to Python tests and shell-cases tests. A pair under `## Allowed redundant tests (§7.1)` of the conformance document (`` - `A, B`: reason ``) passes. A listed pair that is not redundant now fails. A `redundant A~B` debt entry hides it · method: T · priority: high · status: active

[req:4e1734] The system must find redundant test cases by footprint (§7.1, L3) · criterion: `runtime --trace F` examines each pair of Python test cases of the same layer that cite a common requirement. It fails with `[rule §7.1] A ~ B` if their sets of executed source lines in F (its `lines` records) are equal and not empty. The allow list of `29572c` applies. A `redundant-footprint A~B` debt entry hides the pair. The entry fails with `[rule 11]` if the pair is not redundant now · method: T · priority: high · status: active

### Bounded mutation (base v1.3.0, §10.2)

[req:359533] The system must use limited mutation to decide a disputed test pair (§10.2) · criterion: `dominance --trace F [--pair A~B …]` (A, B as `FILE:CASE`) uses the given pairs. Without pairs, it uses each redundant pair that `check` (structure) and `runtime` (footprint) report outside the allow list. For each pair, it mutates only the Python source lines that the two cases ran, from the `lines` records of F. The mutations are comparison, boolean, `not`, constant, `+`/`-` and `return` mutations. It makes a maximum of `dominance.mutants` (default 30, selected with `dominance.seed`), in a temporary copy of the repository. It runs only those two cases against each mutant with `dominance.command` (default: the built-in unittest runner). Each run has the limit `dominance.call_s` (default 30), and the pair has the limit `dominance.timeout` (default 120 s). It writes one line for each pair: `same kills` (keep the faster case), `keep A, delete B` (the kill set of A is strictly larger), `not redundant` (each case kills a mutant that the other case does not kill) or `undecided`. `undecided` occurs if there is no footprint, a case fails without mutation, there is no mutant, or the budget is used. It never writes the repository and never mutates a line outside the footprint of the pair. Without `--trace`, it is incorrect usage (rc 2) · method: T · priority: medium · status: active

### Impact evidence and scoped iteration (base v1.4.0, rules 18 and 27, §7.8)

[req:09c928] The system must write the impact of a change and its digest (rules 18, 27) · criterion: `graph impact` compares `HEAD` with the staged changes, or with the working tree if nothing is staged. `graph impact --commit REV` compares REV with its first parent. The changed IDs are these. First: each capability `fn:ID` tagged in the before tree whose unit is different in the after tree, or has no tag there. The unit goes from its definition line to its last line, without tag lines, and the order ignores whitespace at the end of lines. The unit of an untagged function of the same file that the unit names, also through other functions, also counts (the expansion of the `calls` derivation, ADR-3). Second: each `capability` node of the before merged view whose unit the toolset cannot find, if the change adds, modifies or deletes that file. This occurs if no tag that the toolset parses is in its `ref` file, for example with `graph.derive_command` or a language without a unit parser. The file is the part of `ref` before a `:`. Third: each `contract` node of the stored layer of the before tree whose `ref` names a file that the change adds, modifies or deletes. A `ref` is a list of file paths with commas, or directory prefixes that end in `/`. The order builds the before merged view (stored and derived layers, as `graph check` builds them) from the before tree read from Git, never from the working tree. For each changed ID in sorted order, it writes `ID [TYPE] TITLE`. Then it writes one line `  ← REL FROM [TYPE] TITLE` for each incoming edge of that view, sorted by (REL, FROM), or `  (no incoming edges)`. Then it writes `Impact: HEX`. HEX is the first 12 hex digits of the SHA-256 of a UTF-8 text. For each changed ID in sorted order, this text has the line `ID` and then one line `ID <- REL FROM` for each incoming edge in the same order. Each line ends in `\n`. If there is no changed ID (also for a root commit), the order writes `impact: no existing capability or contract changed` and no `Impact:` line. rc 0. Outside a git repository or for an unknown REV, rc 2 with `instrumentum: …`. It never writes the repository · method: T · priority: high · status: active

[req:f0eb04] The system must select the tests for the iteration on a change (§7.8) · criterion: `graph impact --tests [--commit REV]` uses the changed IDs of `09c928`. It writes the test files, one on each line, sorted and without `test:`. Each test file has a `verifies` edge in the before merged view to one of these targets: a changed capability, or a capability that gets to one through incoming `calls` edges (maximum depth 3). The target can also be a requirement that one of those capabilities `implements`. If a changed ID is a contract, it writes each test file of the before tree (its `tests` globs). If there is no changed ID, it writes nothing. It never writes `Impact:`. rc 0, and rc 2 as in `09c928` · method: T · priority: high · status: active

[req:1c6b0d] The system must require the impact trailer on each commit that edits an existing capability or contract (rule 27) · criterion: These conditions apply: line 1 of the agents document declares `Mandatory-Base: v1.4.0` or later, the level is L2 or L3, and the project is a git repository. Then `check` fails `process` with `[rule 27] commit HASH10` for each commit of `merge-base(main, HEAD)..HEAD` that is not a merge, if it has changed IDs (as `graph impact --commit`, `09c928`). The commit passes if the last paragraph of its message has a line `Impact: HEX` equal to the digest of that commit. The expected part names the changed IDs and the order `graph impact --commit HASH10`, and never shows the digest. The observed part is `none` or the trailer that it found. A commit without changed IDs passes, with or without a trailer. If the range has more than `process.impact_commits` (default 100) commits that are not merges, it fails one time with `[rule 27] branch` and checks none (M4). With an earlier base version, none of this runs · method: T · priority: high · status: active

## Planned requirements (later versions)

[req:cabfdf] The system must read JavaScript/TypeScript and Go through pinned external tools (lizard complexity, JUnit XML tests, eslint and golangci-lint output), and not run them · criterion: One example repository for each language in `evals/` gets its golden transcript · method: T · priority: high · status: planned

[req:d52240] The system must read mutation testing reports (mutmut, Stryker) for the pruning protocol of §10.2 · criterion: The kill scores of each test before and after pruning are compared · method: T · priority: medium · status: retired

## Decisions (ADR)

### ADR-1: one zipapp built from a package, standard library only

- Status: accepted · Date: 2026-12-07 · Commandment: M16, S5 · Class A

**Context.** Without a shared tool, each adopting project writes its own governance code, with thousands of lines. Each adopting project must copy one pinned artifact and write no governance code.

**Options.**
- (a) A single `.py` file. It is the easiest to pin, but 5000 or more lines in one file prevent review and module boundaries.
- (b) An installable wheel. It needs pip and a package index in offline containers, and it has its own supply chain.
- (c) A package in the repository, published as one `zipapp` (`instrumentum.pyz`). It is one file to copy and pin by sha256. `python3 instrumentum.pyz` runs it, and it has modules inside.
- (d) A container image. Each user must have podman, and the image hides the code from review.

**Decision.** (c), with Python ≥ 3.11 and only the standard library. The build is reproducible (sorted entries, fixed timestamps and modes). `releases-manifest.json` lists each version with `sha256_12`, `breaking` and `migration_notes`. An annotated tag `vX.Y.Z` seals it, and its message contains the sha256.

**Consequences.** The artifact is a binary file in the tree of the adopting project. It is pinned and never edited. To update it, copy the new file and its hash.

**How it is verified.** `a4ca75` (two builds, identical bytes), `3ef31f` (manifest against tags), `scripts/verify`.

### ADR-2: configuration instead of code; the derive command as the last alternative

- Status: accepted · Date: 2026-12-07 · Commandment: M3, M16, S4

**Context.** Projects write their tags, requirements and tests in different grammars, for example in Spanish, as the base permits. They also keep file lists, vocabularies and conventions. Without configuration, these items go into code.

**Decision.** Each convention is a key of `instrumentum.json`, with the standard grammar as default (`docs/ARCHITECTURE.md`). Unknown keys are errors. If the configuration cannot express an item, the project makes it as JSONL through `graph.derive_command`. The tool validates this output with the same rules.

**Consequences.** The grammar is data. A new convention is a new optional key with a test, never a fork.

**How it is verified.** `03438d`, `050c63`.

### ADR-3: `graph` uses the voice of instrumentum and reads only `instrumentum.json`

- Status: accepted · Date: 2026-12-07 · Commandment: M16, S1 · Class A

**Context.** The graph is one more order of a general tool. The names, messages and configuration file of a previous tool are noise for adopting projects.

**Decision.**
- The stored layer keeps the JSONL format of the base (§4.4: canonical form, `merge=union`).
- `graph check` writes `graph: N nodes, N edges; N failures`.
- Usage errors and configuration errors use `instrumentum: MESSAGE`, as in each other order.
- The only configuration is `instrumentum.json`, or its defaults.
- The `calls` derivation is by name: a unique symbol, the caller loads the callee, and untagged helpers of the same file count for their caller.

**Consequences.** A project that parsed the output of a different tool must adapt one time to these lines.

**How it is verified.** `001843` with the golden scenarios `evals/scenarios/graph-*`.

### ADR-4: ASD-STE100 Simplified Technical English for all text, except the Spanish overview

- Status: accepted · Date: 2026-12-07 · Amended: 2026-12-10 · Commandment: M16, S1

**Decision.** Code, messages, tests and documents use English. All text uses ASD-STE100 Simplified Technical English (amended 2026-12-10). Sentences are short: a maximum of 20 words in procedures and 25 words in descriptions. Use the active voice, one instruction in each sentence and one word for one meaning. `README.es.md` is the only file in Spanish. It is the Spanish version of `README.md`, with a language switch as in lex-mechanicum. Each change to one of the two files goes to the other file in the same commit. Projects keep their own language through the configured grammar (ADR-2). License MIT.

**Consequences.** `templates/README.es.md` is removed (amended 2026-12-10). The adoption guide is only `templates/README.md`. Text that quotes the base, such as the commandment titles, keeps the words of the base. The test fixtures in Spanish grammar stay, because they test `050c63`.

**How it is verified.** Review only. No gate measures the STE rules.

### ADR-5: the tool reads third-party tools, and never runs them

- Status: accepted · Date: 2026-12-07 · Commandment: M8, S5

**Context.** Lint, secrets, complexity and test runners are different for each language.

**Decision.** `scripts/verify` runs them in offline containers, pinned by digest. instrumentum reads their standard output: ruff concise, shellcheck gcc, gitleaks JSON and JUnit XML, and from v0.2 lizard, eslint and golangci-lint. The only built-in runner is `python-unittest`. It makes JUnit XML, and the same reader judges it.

**How it is verified.** `1341c2`, `1d41b8`, `1e0a80`.

### ADR-6: level L2 for v0.1.0

- Status: superseded by ADR-11 (L3 from v0.4.0) · Date: 2026-12-07 · Commandment: M16, §0.8

**Decision.** v0.1.0 implements L1 and L2 for all projects and declares L2 for this repository. G-CLONE 5b–5c and G-FLOW at run time are planned for v0.3.0 (L3). The conformance document shows them as pending.

**How it is verified.** `scripts/verify` writes `VERIFIED (L2)`.

### ADR-7: the tool counts assertions statically, with `ast` in Python and with a regex in shell

- Status: accepted · Date: 2026-12-07 · Commandment: M5, §7 (G-TEST: > 0 assertions)

**Context.** Appendix A requires more than 0 assertions in each test. A test that runs code without a check passes, but it guards nothing.

**Options.**
- (a) Count assertions at run time. This needs a hook for each runner and language.
- (b) Count them statically. For Python, `ast` finds assert statements and `assert*`, `fail` and `raises` calls, and it follows helpers of the same file by name. For shell, a configurable regex finds them, because each shell suite uses different names for its checks (`check`, `assert_eq`, …).

**Decision.** (b), with the new key `testing.assertion`. Its default is `(?<![\w-])(assert\w*|check|fail)(?![\w-])`, and only `shell-cases` uses it. The decision also adds the failure text of `dc5a17` and the plain debt kind `no-assert` (`FILE:CASE`, owner gate `testing`).

**Consequences.** The tool does not see an assertion in a helper that the test imports from a different file. Write it as debt, or call an `assert*` method.

**How it is verified.** `dc5a17`.

### ADR-8: requirement citations and flow citations are not commented-out code

- Status: accepted · Date: 2026-12-07 · Commandment: M3, M16, §7.6 (G-LINT)

**Context.** Tests cite their requirement with `# req: ID`. If the ID starts with a letter (`# req: ba46cb`), the comment is a valid Python annotation. Then ruff `ERA001` reports it as commented-out code. Because of this, approximately 6 of 16 IDs broke the lint of each adopting project at random. v0.1.0 hid this problem with a `lint-disabled ruff:tests/:ERA001` debt entry.

**Options.**
- (a) Change the citation grammar (`# req ID`). This breaks each adopting project and the examples of the base.
- (b) Disable `ERA001` for `tests/` in the template. Then the rule does not find real commented-out code in tests.
- (c) `lint` ignores an `ERA001` finding only if its line is a configured citation, read from the file.

**Decision.** (c).

**Consequences.** `lint` reads the cited lines of the repository, which `scripts/verify` mounts read-only. A real commented-out line continues to fail. The `ERA001` debt entries of this repository are removed.

**How it is verified.** `dfd56e`.

### ADR-9: v0.2.0 closes the items that the base asks of L1–L2 tooling, and refuses to certify L3

- Status: accepted · Date: 2026-12-07 · Commandment: M3, M15, M16, §0.8, §7, §8

**Context.** Against the base v1.1.0, v0.1.x did not have these items:
- Test layers. §7.1 gives a budget of 5 cases for each requirement *in each layer*, and 5 s for integration tests.
- The default granularity of the base. Rule 2 also tags impure private units.
- The items that §7.5 tells the verdict to write: debt count, planned requirements and the blast radius of a skip.
- A pre-commit scan of staged changes (§8).
- Also, v0.1.x wrote `VERIFIED (L3)` when it ran only the L1–L2 gates.

**Options for layers.** (a) A marker on each test (`# layer: integration`). (b) File globs.

**Decision.**
- (b) `testing.integration` and `testing.integration_ms`. In practice, the layers are already in separate directories, and JUnit gives the file.
- `rules.granularity` (default `public`, or `base`).
- `[SKIP] … blast radius` lines and a transparency line in `verdict`.
- `templates/hooks/pre-commit` with the pinned gitleaks image.
- At L3, the verdict requires the `clones` and `runtime` summaries. A project can supply them with its own steps until instrumentum has them (planned `d2a46b`, `d33e7f`, `d7f589`).

**Consequences.** A project that declares L3 (or a v1.0.0 header without `Level`) becomes `UNVERIFIED (L3)`. It stays so until it supplies those summaries or declares L2. This break is deliberate, because the previous verdict was false.

**How it is verified.** `331777`, `1673f5`, `bc3870`, `36391d`, `b45324`.

### ADR-10: L3 clone gates in the standard library, with an allow list that the verifier owns

- Status: accepted · Date: 2026-12-07 · Commandment: M2, M3, M16, rule 5b–5c

**Context.** L3 needs rule 5b (structural clones) and rule 5c (behavioural clones). ADR-9 made the verdict require the `clones` summary at L3.

**Options.**
- 5b: (a) Normalized AST shingles, with MinHash candidates and an exact Jaccard check, with only the standard library. (b) Read PMD-CPD output (many languages, a Java image).
- 5c inputs: (a) Generated from type annotations. The tool reports functions without annotations as not probed. (b) Annotations are mandatory.
- Accepted clones: (a) A permanent `## Allowed clones (rule 5)` section that the verifier owns. (b) Debt entries.

**Decision.**
- 5b (a) for Python and shell.
- 5c (a). The probe runs in a subprocess, with a time limit for each call, in the offline verification container.
- Allow list (a), and `clone A~B` debt for clones that exist at adoption.
- The tool compares floats to 12 significant digits and exceptions by type. Because of this, two forms of one formula are one behaviour.
- The owner approved the design on 2026-12-07 (D1, D2, D6, D8).

**Consequences.** The order `clones` runs project code, because it imports the probed modules. Because of this, it runs offline in the verification container, as the tests do. Other languages get L3 clones later (`cabfdf`).

**How it is verified.** `d2a46b`, `d33e7f`, and this repository runs `clones` in its own `scripts/verify`.

### ADR-11: runtime audit with a profiler, and this repository at L3

- Status: accepted · Date: 2026-12-07 · Commandment: M5, M13, M16, rules 13–15, §0.8

**Context.** L3 also needs rule 13 with runtime callers, rule 14 (mocks only at external boundaries) and rule 15 (span audit).

**Options.**
- Capture: (a) `instrumentum trace -- CMD`, which installs `sys.setprofile` through a temporary `sitecustomize`. It works with unittest, pytest or any Python runner, and subprocesses inherit it. (b) Only the built-in runner. (c) coverage.py data (third party, lines and not call edges).
- Detours: (a) Only undeclared calls to capabilities with effects write, external or irreversible. (b) All undeclared calls.
- Rule 14: (a) Static analysis of `patch` targets in the flow tests. (b) Detection at run time.

**Decision.**
- (a) for the three options, as the owner approved (D3, D4, D5, D7).
- At L3, the static rule 13 of `check` moves to `runtime`. `runtime` reports the union of static and observed callers.
- The traced run is a second test run. Because of this, the trace never makes the timed run slower.
- The tool does not trace shell units. It does not audit their span edges at run time.
- This repository declares L3, and its `scripts/verify` must write `VERIFIED (L3)`.

**Consequences.** A project at L3 runs its Python tests two times. A project with its own `sitecustomize` loses it during the traced run.

**How it is verified.** `d7f589`, `0f8b85`, `33a316`, and the `scripts/verify` of this repository.

### ADR-12: base v1.2.0 gates in the existing orders, controlled by the adopted base version

- Status: accepted · Date: 2026-12-08 · Commandment: M1, M12, M13, M16, §7.1, §7.7, rules 25–26 · Class A

**Context.** Base v1.2.0 adds the guard against redundant cases, the brevity budget, instruction references that must exist, zero loose files and rules 25–26.

**Options.**
- (a) New orders that `scripts/verify` must call.
- (b) New summaries of `check` (`brevity`, `process`) and new findings of `hygiene`, `testing` and `runtime`. Then templates need no new step.
- Activation: (a) always. (b) Only if the header declares v1.2.0 or later.

**Decision.**
- (b) and (b). A project adopts the new gates through the 4 gates of §16.2, never through an update of the tool.
- PR descriptions and agent reports are outside the repository. They get the stdin order `brevity --channel`.
- A footprint is the set of source lines that a case ran. `trace` changes from a profiler to `sys.settrace` and adds one `lines` record for each case (ADR-11 amended). Footprints at the call level gave 56 false pairs here, because each `check` case calls each gate.
- Mutation reports stay planned (`d52240`). Without them, the verifier decides which redundant case to delete.
- The owner approved the scope on 2026-12-08.

**Consequences.** A v1.1.0 project sees no change. A v1.2.0 project at L1 gets `brevity`, and at L2 also `process`.

**How it is verified.** `982ac5`, `317b2a`, `37a45a`, `cf3c56`, `0bd87b`, `8204df`, `ba66a1`, `29572c`, `4e1734`.

### ADR-13: limited mutation dominance in the standard library, on demand

- Status: accepted · Date: 2026-12-08 · Commandment: M4, M5, M16, §10.2 · Class A

**Context.** Base v1.3.0 prohibits mutation of the full package in verification and pruning. mutmut 3.10.0 records one exit code for each mutant, because its runs stop at the first failing test. Because of this, it cannot tell which case kills which mutant. A trial here gave thousands of mutants.

**Options.**
- (a) Read mutmut or Stryker reports (`d52240`).
- (b) Control the internal `MUTANT_UNDER_TEST` of mutmut for each case.
- (c) Mutate only the footprint lines of the disputed pair with the standard library, and run only its two cases.

**Decision.** (c), as the order `dominance`. `scripts/verify` never runs it. `d52240` is retired. The owner set the scope on 2026-12-08: only the disputed lines, a time budget, and never the full package unless the owner asks for it.

**Consequences.** A pair can give `not redundant`. The verifier then makes it an allow entry. The mutations are few and simple. Because of this, a pair whose mutants all survive stays `undecided`.

**How it is verified.** `359533`.

### ADR-14: impact evidence as a digest trailer, calculated again from the graph of the parent

- Status: accepted · Date: 2026-12-08 · Commandment: M3, M13, M16, rules 18, 27 · Class A

**Context.** Rule 18 tells agents to query `--dir in` before they edit existing items, but nothing checked it. In the sessions of 2026-12-08, no agent ran the query before an edit, and `AGENTS.md` bound it as review-only. Base v1.4.0 adds rule 27.

**Options.**
- (a) A trailer that lists each dependent. It is long, it goes against the brevity budget, and an agent can copy it from memory.
- (b) A 12-hex digest of the incoming edges of the changed IDs in the parent. It is short. An agent cannot write it without the order, and the order also writes the dependents.
- (c) A commit-msg hook that adds it. Then the agent never sees the list.
- (d) A PR section. It is outside the repository, and an offline check is not possible.

**Decision.** (b), as `graph impact` and a third check of `process`. The tool builds the before graph again from a `git archive` of the parent in a temporary directory, because the verification mount is read-only. A failure never writes the digest. Because of this, to repair it, the agent must run the order.

**Consequences.** A checked commit that changes a source file or a contract file costs a maximum of two tree extractions and one derivation. Other commits cost one `git diff --name-only`. A squash merge removes the evidence of each commit, as for rule 26. The iteration on a change runs the tests that `graph impact --tests` selects (§7.8). The verdict always comes from the full suite.

**How it is verified.** `09c928`, `1c6b0d`, `f0eb04`.
