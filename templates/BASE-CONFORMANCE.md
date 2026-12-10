Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: <Service / API | Library / SDK / CLI | AI / Agentic System> | Modules: <S, I, A, O, D, T> | Level: <L1 | L2 | L3> | SHA256: <12_HEX_DIGEST>

# Conformance manifest (`BASE-CONFORMANCE.md`)

> This file binds `BASE-TECHNICAL-SPECIFICATION.md` (§16) to the commands, vocabularies, budgets and debt of this repository.

- **Enforced spec version:** `v1.4.0` (`SHA256: <12_HEX>`)
- **Upstream spec repo:** `https://github.com/diazluis2007/lex-mechanicum.git`
- **Profile and modules:** `<Profile>` · Modules: `<S, I, A, O, D, T>`
- **Declared level (§0.8):** `<L1 | L2 | L3>`. The level can only go up. To lower it, write an ADR.
- **Verification command (§7):** `scripts/verify`. Run `scripts/verify --prepare` one time, with network.
- **Upstream discovery (rule 23):** `python3 tools/instrumentum.pyz spec-sync`
- **Pinned tool (S5):** `tools/instrumentum.pyz`. `instrumentum.json` pins its `sha256_12` and its version (`tool`).

## 1. Bindings

- **Gates:** `instrumentum check` (spec, testing, oracles, hygiene, releases, brevity, and from L2 also trace, flows, process), `run-tests`, `lint`, `secrets`, `evals` and `graph check` (L2), `verdict`.
- **Lint rule set (§7.6):** ruff `F,B,BLE,ARG,ERA,PIE,S110,S112,RET,SIM`, shellcheck. Disabled rules: `<none | rule — justification>`
- **Tag granularity (rule 2):** `<public: every top-level function of the sources whose name does not start with _ | base (rules.granularity): also every private function with effects other than none>`
- **Vocabulary (rule 1):** `parse`, `validate`, `compute`, `transform`, `format`, `create`, `read`, `list`, `search`, `update`, `delete`, `persist`, `emit`, `fetch`, `orchestrate`, `verify`. Extensions: `<none>`
- **Test limits (§7):** 5 cases for each requirement in each layer · CCN 3 or less · 8 rows in each table · 500 ms for each unit test.
- **Redundant tests (§7.1):** Similarity 0.85 (`testing.redundancy`, from L2). Identical footprints (L3). `dominance` decides disputed pairs on demand, with 30 mutants and 120 s for each pair. It does not mutate the full package unless the owner asks for it (§10.2).
- **Brevity (§7.7):** comment 100 · block 3 lines · docstring 200 · commit subject 72 · body 400 · PR 1500 · report 800. Increased: `<none | key=N — justification>`
- **File categories (M13):** `<files.categories of instrumentum.json, or none beyond the implicit ones>`
- **Instruction sections (rule 25):** `<every section of AGENTS.md | process.sections>`
- **Hermetic container (M8):** `--rm --userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`

## 2. Commandments

| Row | Commandment | Status |
|---|---|---|
| M1 | Requirement before code; automated end-to-end linkage | pending |
| M2 | One capability, one owner, one ID, zero clones | pending |
| M3 | Deterministic code for repeatable rules; validated judgment for ambiguity | pending |
| M4 | Degrade loudly; cap every loop and retry | pending |
| M5 | Verify equivalence classes and invariants, never single happy-path instances | pending |
| M6 | Producer ≠ Verifier & Protected Oracles | pending |
| M7 | External input is untrusted data, never executable instruction | pending |
| M8 | Least privilege & hermetic rootless containers | pending |
| M9 | Single writer per resource & idempotent operations | pending |
| M10 | Isolated branch review with surgical diffs | pending |
| M11 | Structured, bounded historical trace | pending |
| M12 | Documents are generated views, never stale duplicates | pending |
| M13 | Atomic retirement, pre-change impact analysis & zero one-off clutter | pending |
| M14 | Verified backup before destruction; method + environment on every metric | pending |
| M15 | Exhaust deterministic local discovery before human escalation | pending |
| M16 | Record architectural trade-offs and prefer reversibility | pending |

The status is `meets`, `partial`, `pending` or `n/a`. Each row key occurs one time only. Line 1 is the same `Mandatory-Base` line as in `AGENTS.md` (rule 22).

## Shrinking debt (rule 11)

> The debt can only decrease. An unlisted violation fails. A listed violation that does not exist now also fails. For the entry syntax, refer to `AGENTS.md`.

(no entries)

## Allowed clones (rule 5)

> The verifier owns this list (L3). It contains clone pairs that the verifier accepts on purpose. Write one line for each pair: `` - `FILE:QUALNAME, FILE:QUALNAME`: reason ``. A listed pair that is not a clone now fails.

(no entries)

## Allowed redundant tests (§7.1)

> The verifier owns this list (L2). It contains redundant test pairs that the verifier accepts on purpose. Write one line for each pair: `` - `FILE:CASE, FILE:CASE`: reason ``. A listed pair that is not redundant now fails.

(no entries)

## Upstream evaluation log (§0.4, §16.2)

| Upstream tag | Evaluated | Decision (`ADOPTED` \| `DEFERRED` \| `SKIPPED`) | Reasoning (4 gates) |
|---|---|---|---|
| `v1.4.0` | `<YYYY-MM-DD>` | `ADOPTED` | Initial adoption at level `<Ln>`. The gates of that level are configured. |
