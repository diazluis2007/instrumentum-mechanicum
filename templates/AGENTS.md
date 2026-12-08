Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: <Service / API | Library / SDK / CLI | AI / Agentic System> | Modules: <S, I, A, O, D, T> | Level: <L1 | L2 | L3> | SHA256: <12_HEX_DIGEST>

# AGENTS.md — <project>

> Line 1 declares the base (lex-mechanicum v1.4.0), the profile, the modules, the level and the sha256 of the copy in `docs/base-spec/`. `python3 tools/instrumentum.pyz check` compares that sha256 offline (rule 22). M1–M16 are binding. Concrete bindings: `BASE-CONFORMANCE.md`. Each instruction below names on its first line the summary that checks it (`gate: …`) or declares `gate: review-only` (rule 25, checked from L2).

## Selective reading (§0.6)

Never load the whole specification. Always §0–§2, the active modules of §3 and the summary of §4; §5–§6 when planning, §7–§8 when coding and testing, §9–§12 when integrating or reviewing versions. Gates above the declared level are pending; their obligations still bind.

## How work is done

1. **Change class (§0.7):** P (≤ 10 lines, no contract change) → tests and gates green. C (new or changed capability) → requirement `[req:ID]`, `python3 tools/instrumentum.pyz graph neighbors --id fn:ID --dir in` before editing (paste it into the brief of every slice that edits that ID), a search for duplicates, the test budget. A (public contract, external, breaking) → an ADR too (M16). `gate: review-only`
2. **Criterion first (M1, M6):** the requirement and a test that cites it (`# req: ID` at the start of a line) exist, red, in an earlier commit than the code (rule 26). Whoever writes code does not edit `tests/`, `evals/` or the requirements; a commit that touches them carries `Oracle-authorized-by: <verifier>`. `gate: process, oracles`
3. **Capability tag (§4.1):** every top-level function of the sources whose name does not start with `_` carries a two-line tag with an ID from `python3 tools/instrumentum.pyz id`, a verb of the vocabulary, honest `effects`, a test that reaches it and a place in a flow (`[fl:ID]`) unless it is `public_surface`. `gate: trace, flows`
4. **One verification command:** `scripts/verify` (once with network: `scripts/verify --prepare`) ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. Check the verdict line and the exit code; up to 3 rounds, then hand over the last diagnosis. `gate: review-only`
5. **Graph:** `docs/project-graph.jsonl` only changes through `graph add-node|add-edge|remove`; never hand-write derived relations (`calls`, `implements`, `verifies`). `gate: graph`
6. **Containers:** everything that runs code runs in an ephemeral rootless container with `--network none` and a read-only tree. Secrets never in files or output. `gate: review-only`
7. **Branches:** own branch from `main`; never push, merge into `main` or force push without the owner's authorization. `gate: review-only`
8. **Brevity (§7.7):** comments ≤ 100 characters and ≤ 3 lines, docstrings ≤ 200, commit subjects ≤ 72 and bodies ≤ 400; the PR description ≤ 1500 and your final report ≤ 800 (`brevity --channel pr|report`). Longer detail goes to an ADR or a report, linked. `gate: brevity`
9. **No loose files (M13):** every tracked file matches a category (`files.categories` of `instrumentum.json`, or the sources, tests, docs and documents); use the prescribed orders and scripts, never ad-hoc helpers. `gate: hygiene`
10. **Redundant tests (§7.1, §10.2):** merge cases that run the same code with other data into one table case; to decide which case of a disputed pair goes, run `dominance --trace F --pair A~B` on that pair only, never mutation of the whole package unless the owner asks. `gate: testing`
11. **Impact evidence (rules 18, 27):** stage the change, run `python3 tools/instrumentum.pyz graph impact`, read the dependents it lists and fix or retire the affected ones, then put its `Impact: <12 hex>` line in the last paragraph of the commit message; a commit that edits or removes an existing capability (or an untagged helper it names) or a contract file without it fails. `gate: process`
12. **Iterate on the graph's scope (§7.8):** while working, run only the test files of `python3 tools/instrumentum.pyz graph impact --tests` plus the tests you add; before adding a case, read the incoming `verifies` edges of the capability and its requirement and extend an existing case of the same requirement instead; a scoped run is never verification: only `scripts/verify` over the whole suite gives the verdict. With no selected file, or a change to build or test-support files, run the whole suite. `gate: review-only`

## Commands (instrumentum)

| Order | Use |
|---|---|
| `check` | every static gate of the level (spec, testing, oracles, hygiene, releases, brevity; trace, flows, process from L2) |
| `brevity --channel pr\|report` | a PR description or a final report on stdin, within its ceiling |
| `run-tests [--junit F]` | test outcome from the built-in runner or JUnit XML |
| `evals` | golden scenarios and invariants (L2) |
| `graph SUB` | `fmt`, `add-node`, `add-edge`, `remove`, `derive`, `check`, `summary`, `neighbors`, `impact [--tests] [--commit REV]` |
| `lint`, `secrets` | ruff/shellcheck output and gitleaks report on stdin (`scripts/verify` pipes them) |
| `verdict` | summaries on stdin → `VERIFIED (Ln)` or `UNVERIFIED (Ln)` |
| `catalog`, `id` | generated catalog and traceability matrix; a new random 6-hex ID |
| `spec-sync` | with network, outside `scripts/verify`: newer releases of the base and of instrumentum |

## Shrinking debt (rule 11)

Legacy findings are listed in `BASE-CONFORMANCE.md`, section `## Shrinking debt (rule 11)`, one line each: `` - `ENTRY`: reason ``. ENTRY is `[rule N] object` (hides the failure with that prefix) or `KIND KEY[=N]`:

`unit FILE:NAME` · `duplicate ID,ID` · `no-flow ID` · `no-caller ID|FILE:NAME` · `cases-requirement ID=N` · `cases-file FILE=N` · `ccn FILE:CASE=N` · `table FILE:K=N` · `time FILE:CASE=MS` · `lint TOOL:FILE:CODE=N` · `lint-disabled TOOL:PREFIX:CODE` · `brevity FILE=N` · `loose FILE` · `reference DOC:TARGET` · `redundant FILE:CASE~FILE:CASE`

An entry that matches no current violation fails; a counted entry must equal the observation exactly. The debt only goes down.

## Upstream tracking (§0.4, §16.2)

Run `python3 tools/instrumentum.pyz spec-sync` at the start of a maintenance session (with network, never inside `scripts/verify`). For each new release apply the four gates (applicability, net value, non-regression proof in a branch and container, action) and log the decision in the evaluation table of `BASE-CONFORMANCE.md`.
