Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: Library / SDK / CLI | Modules: S | Level: L3 | SHA256: fcf09a091f7b

> Binds `BASE-TECHNICAL-SPECIFICATION.md` (§16) to this repository's concrete commands, vocabularies, budgets and debt.

- **Enforced spec version:** `v1.4.0` (`SHA256: fcf09a091f7b`)
- **Upstream spec repo:** `https://github.com/diazluis2007/lex-mechanicum.git`
- **Profile and modules:** `Library / SDK / CLI` · Modules: `S`
- **Declared level (§0.8):** `L3` (only ratchets upward; lowering requires an ADR)
- **Verification command (§7):** `scripts/verify` (`scripts/verify --prepare` once, with network)
- **Upstream discovery (rule 23):** `python3 tools/instrumentum.pyz spec-sync`
- **Pinned tool (S5):** `tools/instrumentum.pyz` — not pinned: this example is verified with the instrumentum built from source

## 1. Bindings

- **Gates:** `instrumentum check` (spec, testing, oracles, hygiene, releases, brevity; trace, flows, process from L2), `run-tests`, `lint`, `secrets`, `evals` and `graph check` (L2), `verdict`.
- **Lint rule set (§7.6):** ruff `F,B,BLE,ARG,ERA,PIE,S110,S112,RET,SIM`, shellcheck. Disabled rules: `none`
- **Tag granularity (rule 2):** every top-level function of `src/**/*.py` whose name does not start with `_`; classes optional.
- **Vocabulary (rule 1):** `parse`, `validate`, `compute`, `transform`, `format`, `create`, `read`, `list`, `search`, `update`, `delete`, `persist`, `emit`, `fetch`, `orchestrate`, `verify`. Extensions: `none`
- **Test ceilings (§7):** 5 cases per requirement per layer · CCN ≤ 3 · 8 rows per table · 500 ms per unit test.
- **Redundant tests (§7.1):** similarity 0.85 (`testing.redundancy`), identical footprints at L3. Disputed pairs: `dominance` on demand, 30 mutants and 120 s per pair (§10.2)
- **Brevity (§7.7):** comment 100 · block 3 lines · docstring 200 · commit subject 72 · body 400 · PR 1500 · report 800. Raised: `none`
- **File categories (M13):** `tooling` (`tools/*`, `scripts/verify`) in `instrumentum.json`, plus the implicit ones
- **Instruction sections (rule 25):** every section of `AGENTS.md`
- **Hermetic container (M8):** `--rm --userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`

## 2. Commandments

| Row | Commandment | Status |
|---|---|---|
| M1 | Requirement before code; automated end-to-end linkage | meets |
| M2 | One capability, one owner, one ID, zero clones | meets |
| M3 | Deterministic code for repeatable rules; validated judgment for ambiguity | meets |
| M4 | Degrade loudly; cap every loop and retry | meets |
| M5 | Verify equivalence classes and invariants, never single happy-path instances | meets |
| M6 | Producer ≠ Verifier & Protected Oracles | meets |
| M7 | External input is untrusted data, never executable instruction | meets |
| M8 | Least privilege & hermetic rootless containers | meets |
| M9 | Single writer per resource & idempotent operations | meets |
| M10 | Isolated branch review with surgical diffs | meets |
| M11 | Structured, bounded historical trace | meets |
| M12 | Documents are generated views, never stale duplicates | meets |
| M13 | Atomic retirement, pre-change impact analysis & zero one-off clutter | meets |
| M14 | Verified backup before destruction; method + environment on every metric | meets |
| M15 | Exhaust deterministic local discovery before human escalation | meets |
| M16 | Record architectural trade-offs and prefer reversibility | meets |

Status is one of `meets`, `partial`, `pending`, `n/a`. Each row key appears exactly once.

## Shrinking debt (rule 11)

> The debt only goes down: an unlisted violation fails, and so does a listed one that no longer exists. Entry syntax: see `AGENTS.md`.

(no entries)

## Allowed clones (rule 5)

> Verifier-owned (L3): clone pairs accepted on purpose, one line each: `` - `FILE:QUALNAME, FILE:QUALNAME`: reason ``. A listed pair that is no longer a clone fails.

(no entries)

## Allowed redundant tests (§7.1)

(no entries)

## Upstream evaluation log (§0.4, §16.2)

| Upstream tag | Evaluated | Decision (`ADOPTED` \| `DEFERRED` \| `SKIPPED`) | Reasoning (4 gates) |
|---|---|---|---|
| `v1.1.0` | `2026-12-07` | `ADOPTED` | Initial adoption at level `L3`; gates of that level configured. |
| `v1.2.0` | 2026-12-08 | `ADOPTED` | Brevity, process, loose files and redundant tests apply; verified with instrumentum v0.5.0. |
| `v1.3.0` | 2026-12-08 | `ADOPTED` | Bounded mutation dominance (§10.2); verified with instrumentum v0.6.0. |
| `v1.4.0` | 2026-12-08 | `ADOPTED` | Impact evidence per commit (rule 27) and graph-scoped iteration (§7.8); verified with instrumentum v0.7.0. |
