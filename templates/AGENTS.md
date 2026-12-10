Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: <Service / API | Library / SDK / CLI | AI / Agentic System> | Modules: <S, I, A, O, D, T> | Level: <L1 | L2 | L3> | SHA256: <12_HEX_DIGEST>

# AGENTS.md — <project>

> Line 1 declares the base (lex-mechanicum v1.4.0), the profile, the modules and the level. It also gives the sha256 of the copy in `docs/base-spec/`. `python3 tools/instrumentum.pyz check` compares that sha256 offline (rule 22). M1–M16 are mandatory. The concrete bindings are in `BASE-CONFORMANCE.md`. The first line of each instruction below names the summary that checks it (`gate: …`). If no summary checks it, the instruction declares `gate: review-only` (rule 25, checked from L2).

## Selective reading (§0.6)

Do not load the full specification. Always read §0–§2, the active modules of §3 and the summary of §4. Read §5–§6 for planning and §7–§8 for code and tests. Read §9–§12 for integration and for reviews of versions. The gates above the declared level are pending, but their obligations stay mandatory.

## How work is done

1. **Change class (§0.7):** Class P is 10 lines or less, with no contract change. For class P, the tests and the gates must pass. Class C is a new or changed capability. For class C, write a requirement `[req:ID]` and search for duplicates. Before you edit, run `python3 tools/instrumentum.pyz graph neighbors --id fn:ID --dir in`. Paste its output into the brief of each slice that edits that ID. Obey the test budget. Class A is a change to a public, external or breaking contract. For class A, also write an ADR (M16). `gate: review-only`
2. **Criterion first (M1, M6):** Write the requirement and a test that cites it (`# req: ID` at the start of a line). Commit them before the code (rule 26). The test must fail in that commit. The writer of the code does not edit `tests/`, `evals/` or the requirements. A commit that changes them must have `Oracle-authorized-by: <verifier>`. `gate: process, oracles`
3. **Capability tag (§4.1):** Each top-level function of the sources has a two-line tag, if its name does not start with `_`. The tag has an ID from `python3 tools/instrumentum.pyz id` and a verb of the vocabulary. Its `effects` must be correct. A test must reach the function. The function must have a place in a flow (`[fl:ID]`). A `public_surface` function is the exception. `gate: trace, flows`
4. **One verification command:** Run `scripts/verify --prepare` one time, with network. Then run `scripts/verify`. The last line is `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. Read the verdict line and the exit code. Do a maximum of 3 rounds. Then give the last diagnosis. `gate: review-only`
5. **Graph:** Change `docs/project-graph.jsonl` only with `graph add-node|add-edge|remove`. Do not write derived relations by hand (`calls`, `implements`, `verifies`). `gate: graph`
6. **Containers:** Run all code in an ephemeral rootless container with `--network none` and a read-only tree. Do not write secrets in files or in output. `gate: review-only`
7. **Branches:** Work on your own branch from `main`. Do not push, merge into `main` or force push without the authorization of the owner. `gate: review-only`
8. **Brevity (§7.7):** A comment has a maximum of 100 characters and 3 lines. A docstring has a maximum of 200 characters. A commit subject has a maximum of 72 characters and a commit body 400. A PR description has a maximum of 1500 characters and your final report 800 (`brevity --channel pr|report`). Put longer detail in an ADR or a report, and link to it. `gate: brevity`
9. **No loose files (M13):** Each tracked file must match a category. The categories are `files.categories` of `instrumentum.json` and the sources, tests, docs and documents. Use the prescribed orders and scripts. Do not write ad-hoc helpers. `gate: hygiene`
10. **Redundant tests (§7.1, §10.2):** If cases run the same code with different data, merge them into one table case. To find which case of a disputed pair to remove, run `dominance --trace F --pair A~B` on that pair only. Do not mutate the full package unless the owner asks for it. `gate: testing`
11. **Impact evidence (rules 18, 27):** Stage the change and run `python3 tools/instrumentum.pyz graph impact`. Read the dependents that it shows. Repair or retire the dependents that the change affects. Then put its `Impact: <12 hex>` line in the last paragraph of the commit message. Some commits fail without this line: a commit that edits or removes an existing capability, an untagged helper that it names, or a contract file. `gate: process`
12. **Iterate on the scope of the graph (§7.8):** During the work, run only the test files of `python3 tools/instrumentum.pyz graph impact --tests` and the tests that you add. Before you add a case, read the incoming `verifies` edges of the capability and of its requirement. If a case of the same requirement exists, extend it. A run on part of the suite is not a verification. Only `scripts/verify` on the full suite gives the verdict. If no file is selected, or if build or test-support files change, run the full suite. `gate: review-only`

## Commands (instrumentum)

| Order | Use |
|---|---|
| `check` | Runs each static gate of the level: spec, testing, oracles, hygiene, releases and brevity. From L2, also trace, flows and process. |
| `brevity --channel pr\|report` | Reads a PR description or a final report on stdin and compares its length with the limit. |
| `run-tests [--junit F]` | Gives the test result from the built-in runner or from JUnit XML. |
| `evals` | Runs the golden scenarios and the invariants (L2). |
| `graph SUB` | `fmt`, `add-node`, `add-edge`, `remove`, `derive`, `check`, `summary`, `neighbors`, `impact [--tests] [--commit REV]` |
| `lint`, `secrets` | Read ruff/shellcheck output and a gitleaks report on stdin. `scripts/verify` sends them. |
| `verdict` | Reads summaries on stdin and writes `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. |
| `catalog`, `id` | Write the catalog and the traceability matrix. Write a new random 6-hex ID. |
| `spec-sync` | Uses the network, outside `scripts/verify`. Finds newer releases of the base and of instrumentum. |

## Shrinking debt (rule 11)

Write old findings in `BASE-CONFORMANCE.md`, section `## Shrinking debt (rule 11)`. Write one line for each finding: `` - `ENTRY`: reason ``. ENTRY is `[rule N] object` or `KIND KEY[=N]`. `[rule N] object` hides the failure with that prefix. The kinds are:

`unit FILE:NAME` · `duplicate ID,ID` · `no-flow ID` · `no-caller ID|FILE:NAME` · `cases-requirement ID=N` · `cases-file FILE=N` · `ccn FILE:CASE=N` · `table FILE:K=N` · `time FILE:CASE=MS` · `lint TOOL:FILE:CODE=N` · `lint-disabled TOOL:PREFIX:CODE` · `brevity FILE=N` · `loose FILE` · `reference DOC:TARGET` · `redundant FILE:CASE~FILE:CASE`

An entry that matches no current violation fails. A counted entry must be equal to the observed count. The debt can only decrease.

## Upstream tracking (§0.4, §16.2)

At the start of a maintenance session, run `python3 tools/instrumentum.pyz spec-sync`. This command uses the network. Do not run it in `scripts/verify`. For each new release, apply the four gates: applicability, net value, proof of no regression in a branch and a container, and action. Write the decision in the evaluation table of `BASE-CONFORMANCE.md`.
