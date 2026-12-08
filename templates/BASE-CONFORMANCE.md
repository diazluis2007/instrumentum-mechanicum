Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: <Service / API | Library / SDK / CLI | AI / Agentic System> | Modules: <S, I, A, O, D, T> | Level: <L1 | L2 | L3> | SHA256: <12_HEX_DIGEST>

# Conformance manifest (`BASE-CONFORMANCE.md`)

> Binds `BASE-TECHNICAL-SPECIFICATION.md` (§16) to this repository's concrete commands, vocabularies, budgets and debt.

- **Enforced spec version:** `v1.4.0` (`SHA256: <12_HEX>`)
- **Upstream spec repo:** `https://github.com/diazluis2007/lex-mechanicum.git`
- **Profile and modules:** `<Profile>` · Modules: `<S, I, A, O, D, T>`
- **Declared level (§0.8):** `<L1 | L2 | L3>` (only ratchets upward; lowering requires an ADR)
- **Verification command (§7):** `scripts/verify` (`scripts/verify --prepare` once, with network)
- **Upstream discovery (rule 23):** `python3 tools/instrumentum.pyz spec-sync`
- **Pinned tool (S5):** `tools/instrumentum.pyz` — `sha256_12` and version pinned in `instrumentum.json` (`tool`)

## 1. Bindings

- **Gates:** `instrumentum check` (spec, testing, oracles, hygiene, releases, brevity; trace, flows, process from L2), `run-tests`, `lint`, `secrets`, `evals` and `graph check` (L2), `verdict`.
- **Lint rule set (§7.6):** ruff `F,B,BLE,ARG,ERA,PIE,S110,S112,RET,SIM`, shellcheck. Disabled rules: `<none | rule — justification>`
- **Tag granularity (rule 2):** `<public: every top-level function of the sources whose name does not start with _ | base (rules.granularity): also every private function with effects other than none>`
- **Vocabulary (rule 1):** `parse`, `validate`, `compute`, `transform`, `format`, `create`, `read`, `list`, `search`, `update`, `delete`, `persist`, `emit`, `fetch`, `orchestrate`, `verify`. Extensions: `<none>`
- **Test ceilings (§7):** 5 cases per requirement per layer · CCN ≤ 3 · 8 rows per table · 500 ms per unit test.
- **Redundant tests (§7.1):** similarity 0.85 (`testing.redundancy`, from L2), identical footprints (L3). Disputed pairs: `dominance` on demand, 30 mutants and 120 s per pair; never the whole package unless the owner asks (§10.2)
- **Brevity (§7.7):** comment 100 · block 3 lines · docstring 200 · commit subject 72 · body 400 · PR 1500 · report 800. Raised: `<none | key=N — justification>`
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

Status is one of `meets`, `partial`, `pending`, `n/a`. Each row key appears exactly once. Line 1 is the same `Mandatory-Base` line as `AGENTS.md` (rule 22).

## Shrinking debt (rule 11)

> The debt only goes down: an unlisted violation fails, and so does a listed one that no longer exists. Entry syntax: see `AGENTS.md`.

(no entries)

## Allowed clones (rule 5)

> Verifier-owned (L3): clone pairs accepted on purpose, one line each: `` - `FILE:QUALNAME, FILE:QUALNAME`: reason ``. A listed pair that is no longer a clone fails.

(no entries)

## Allowed redundant tests (§7.1)

> Verifier-owned (L2): redundant test pairs accepted on purpose, one line each: `` - `FILE:CASE, FILE:CASE`: reason ``. A listed pair that is no longer redundant fails.

(no entries)

## Upstream evaluation log (§0.4, §16.2)

| Upstream tag | Evaluated | Decision (`ADOPTED` \| `DEFERRED` \| `SKIPPED`) | Reasoning (4 gates) |
|---|---|---|---|
| `v1.4.0` | `<YYYY-MM-DD>` | `ADOPTED` | Initial adoption at level `<Ln>`; gates of that level configured. |
