Mandatory-Base: v1.1.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: Library / SDK / CLI | Modules: S | Level: L2 | SHA256: 7db715160600

> Binds `BASE-TECHNICAL-SPECIFICATION.md` (§16) to this repository's concrete commands, vocabularies, budgets and debt.

- **Enforced spec version:** `v1.1.0` (`SHA256: 7db715160600`)
- **Upstream spec repo:** `https://github.com/diazluis2007/lex-mechanicum.git`
- **Profile and modules:** `Library / SDK / CLI` · Modules: `S`
- **Declared level (§0.8):** `L2` (only ratchets upward; lowering requires an ADR)
- **Verification command (§7):** `scripts/verify` (`scripts/verify --prepare` once, with network)
- **Upstream discovery (rule 23):** `python3 tools/instrumentum.pyz spec-sync`
- **Pinned tool (S5):** `tools/instrumentum.pyz` — `sha256_12` and version in `instrumentum.json` (`tool`)

## 1. Bindings

- **Gates:** `instrumentum check` (spec, testing, oracles, hygiene, releases; trace, flows from L2), `run-tests`, `lint`, `secrets`, `evals` and `graph check` (L2), `verdict`.
- **Lint rule set (§7.6):** ruff `F,B,BLE,ARG,ERA,PIE,S110,S112,RET,SIM`, shellcheck. Disabled rules: `none`
- **Vocabulary (rule 1):** `parse`, `validate`, `compute`, `transform`, `format`, `create`, `read`, `list`, `search`, `update`, `delete`, `persist`, `emit`, `fetch`, `orchestrate`, `verify`. Extensions: `none`
- **Test ceilings (§7):** 5 cases per requirement per layer · CCN ≤ 3 · 8 rows per table · 500 ms per unit test.
- **Hermetic container (M8):** `--rm --userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`

## 2. Commandments

| Row | Commandment | Status |
|---|---|---|
| M1 | Requirements with testable criteria before code | meets |
| M2 | No duplicated capabilities | meets |
| M3 | One hermetic offline verification command | meets |
| M4 | Complexity and size budgets | meets |
| M5 | Every capability traceable to requirement, test and flow | meets |
| M6 | Protected oracles; sober tests | meets |
| M7 | Untrusted input validated | meets |
| M8 | Rootless, offline, read-only containers | meets |
| M9 | One owner per file; acyclic modules | meets |
| M10 | Documents consistent with code | meets |
| M11 | Changelog per element | meets |
| M12 | Honest effects | meets |
| M13 | Impact analysis; no dead code | meets |
| M14 | Reproducible, pinned tools | meets |
| M15 | Secrets never in the repository | meets |
| M16 | ADRs for architectural decisions | meets |

Status is one of `meets`, `partial`, `pending`, `n/a`. Each row key appears exactly once.

## Shrinking debt (rule 11)

> The debt only goes down: an unlisted violation fails, and so does a listed one that no longer exists. Entry syntax: see `AGENTS.md`.

(no entries)

## Upstream evaluation log (§0.4, §16.2)

| Upstream tag | Evaluated | Decision (`ADOPTED` \| `DEFERRED` \| `SKIPPED`) | Reasoning (4 gates) |
|---|---|---|---|
| `v1.1.0` | `2026-12-07` | `ADOPTED` | Initial adoption at level `L2`; gates of that level configured. |
