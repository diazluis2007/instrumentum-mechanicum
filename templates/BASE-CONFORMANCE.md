# Conformance manifest (`BASE-CONFORMANCE.md`)

> Binds `BASE-TECHNICAL-SPECIFICATION.md` (§16) to this repository's concrete commands, vocabularies, budgets and debt.

- **Enforced spec version:** `v1.1.0` (`SHA256: <12_HEX>`)
- **Upstream spec repo:** `https://github.com/diazluis2007/lex-mechanicum.git`
- **Profile and modules:** `<Profile>` · Modules: `<S, I, A, O, D, T>`
- **Declared level (§0.8):** `<L1 | L2 | L3>` (only ratchets upward; lowering requires an ADR)
- **Verification command (§7):** `scripts/verify` (`scripts/verify --prepare` once, with network)
- **Upstream discovery (rule 23):** `python3 tools/instrumentum.pyz spec-sync`
- **Pinned tool (S5):** `tools/instrumentum.pyz` — `sha256_12` and version in `instrumentum.json` (`tool`)

## 1. Bindings

- **Gates:** `instrumentum check` (spec, testing, oracles, hygiene, releases; trace, flows from L2), `run-tests`, `lint`, `secrets`, `evals` and `graph check` (L2), `verdict`.
- **Lint rule set (§7.6):** ruff `F,B,BLE,ARG,ERA,PIE,S110,S112,RET,SIM`, shellcheck. Disabled rules: `<none | rule — justification>`
- **Vocabulary (rule 1):** `parse`, `validate`, `compute`, `transform`, `format`, `create`, `read`, `list`, `search`, `update`, `delete`, `persist`, `emit`, `fetch`, `orchestrate`, `verify`. Extensions: `<none>`
- **Test ceilings (§7):** 5 cases per requirement per layer · CCN ≤ 3 · 8 rows per table · 500 ms per unit test.
- **Hermetic container (M8):** `--rm --userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`

## 2. Commandments

| Row | Commandment | Status |
|---|---|---|
| M1 | Requirements with testable criteria before code | pending |
| M2 | No duplicated capabilities | pending |
| M3 | One hermetic offline verification command | pending |
| M4 | Complexity and size budgets | pending |
| M5 | Every capability traceable to requirement, test and flow | pending |
| M6 | Protected oracles; sober tests | pending |
| M7 | Untrusted input validated | pending |
| M8 | Rootless, offline, read-only containers | pending |
| M9 | One owner per file; acyclic modules | pending |
| M10 | Documents consistent with code | pending |
| M11 | Changelog per element | pending |
| M12 | Honest effects | pending |
| M13 | Impact analysis; no dead code | pending |
| M14 | Reproducible, pinned tools | pending |
| M15 | Secrets never in the repository | pending |
| M16 | ADRs for architectural decisions | pending |

Status is one of `meets`, `partial`, `pending`, `n/a`. Each row key appears exactly once.

## Shrinking debt (rule 11)

> The debt only goes down: an unlisted violation fails, and so does a listed one that no longer exists. Entry syntax: see `AGENTS.md`.

(no entries)

## Upstream evaluation log (§0.4, §16.2)

| Upstream tag | Evaluated | Decision (`ADOPTED` \| `DEFERRED` \| `SKIPPED`) | Reasoning (4 gates) |
|---|---|---|---|
| `v1.1.0` | `<YYYY-MM-DD>` | `ADOPTED` | Initial adoption at level `<Ln>`; gates of that level configured. |
