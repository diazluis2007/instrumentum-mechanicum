Mandatory-Base: v1.1.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: <Service / API | Library / SDK / CLI | AI / Agentic System> | Modules: <S, I, A, O, D, T> | Level: <L1 | L2 | L3> | SHA256: <12_HEX_DIGEST>

# AGENTS.md — <project>

> Line 1 declares the base (lex-mechanicum v1.1.0), the profile, the modules, the level and the sha256 of the copy in `docs/base-spec/`. `python3 tools/instrumentum.pyz check` compares that sha256 offline (rule 22). M1–M16 are binding. Concrete bindings: `BASE-CONFORMANCE.md`.

## Selective reading (§0.6)

Never load the whole specification. Always §0–§2, the active modules of §3 and the summary of §4; §5–§6 when planning, §7–§8 when coding and testing, §9–§12 when integrating or reviewing versions. Gates above the declared level are pending; their obligations still bind.

## How work is done

1. **Change class (§0.7):** P (≤ 10 lines, no contract change) → tests and gates green. C (new or changed capability) → requirement `[req:ID]`, `python3 tools/instrumentum.pyz graph neighbors --id fn:ID --dir in`, a search for duplicates, the test budget. A (public contract, external, breaking) → an ADR too (M16).
2. **Criterion first (M1, M6):** the requirement and a test that cites it (`# req: ID` at the start of a line) exist, red, before the code. Whoever writes code does not edit `tests/`, `evals/` or the requirements; a commit that touches them carries `Oracle-authorized-by: <verifier>`.
3. **Capability tag (§4.1):** every top-level function of the sources whose name does not start with `_` carries a two-line tag with an ID from `python3 tools/instrumentum.pyz id`, a verb of the vocabulary, honest `effects`, a test that reaches it and a place in a flow (`[fl:ID]`) unless it is `public_surface`.
4. **One verification command:** `scripts/verify` (once with network: `scripts/verify --prepare`) ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. Check the verdict line and the exit code; up to 3 rounds, then hand over the last diagnosis.
5. **Graph:** `docs/project-graph.jsonl` only changes through `graph add-node|add-edge|remove`; never hand-write derived relations (`calls`, `implements`, `verifies`).
6. **Containers:** everything that runs code runs in an ephemeral rootless container with `--network none` and a read-only tree. Secrets never in files or output.
7. **Branches:** own branch from `main`; never push, merge into `main` or force push without the owner's authorization.

## Commands (instrumentum)

| Order | Use |
|---|---|
| `check` | every static gate of the level (spec, testing, oracles, hygiene, releases; trace, flows from L2) |
| `run-tests [--junit F]` | test outcome from the built-in runner or JUnit XML |
| `evals` | golden scenarios and invariants (L2) |
| `graph SUB` | `fmt`, `add-node`, `add-edge`, `remove`, `derive`, `check`, `summary`, `neighbors` |
| `lint`, `secrets` | ruff/shellcheck output and gitleaks report on stdin (`scripts/verify` pipes them) |
| `verdict` | summaries on stdin → `VERIFIED (Ln)` or `UNVERIFIED (Ln)` |
| `catalog`, `id` | generated catalog and traceability matrix; a new random 6-hex ID |
| `spec-sync` | with network, outside `scripts/verify`: newer releases of the base and of instrumentum |

## Shrinking debt (rule 11)

Legacy findings are listed in `BASE-CONFORMANCE.md`, section `## Shrinking debt (rule 11)`, one line each: `` - `ENTRY`: reason ``. ENTRY is `[rule N] object` (hides the failure with that prefix) or `KIND KEY[=N]`:

`unit FILE:NAME` · `duplicate ID,ID` · `no-flow ID` · `no-caller ID|FILE:NAME` · `cases-requirement ID=N` · `cases-file FILE=N` · `ccn FILE:CASE=N` · `table FILE:K=N` · `time FILE:CASE=MS` · `lint TOOL:FILE:CODE=N` · `lint-disabled TOOL:PREFIX:CODE`

An entry that matches no current violation fails; a counted entry must equal the observation exactly. The debt only goes down.

## Upstream tracking (§0.4, §16.2)

Run `python3 tools/instrumentum.pyz spec-sync` at the start of a maintenance session (with network, never inside `scripts/verify`). For each new release apply the four gates (applicability, net value, non-regression proof in a branch and container, action) and log the decision in the evaluation table of `BASE-CONFORMANCE.md`.
