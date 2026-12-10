Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: Library / SDK / CLI | Modules: S | Level: L3 | SHA256: fcf09a091f7b

# Base conformance (`BASE-CONFORMANCE.md`)

- **Enforced version:** lex-mechanicum `v1.4.0` (SHA256 `fcf09a091f7b`). The file `docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md` is an identical copy of the annotated tag `v1.4.0`.
- **Base repository:** `https://github.com/diazluis2007/lex-mechanicum.git`
- **Profile and modules:** Library / SDK / CLI · S.
- **Declared level (§0.8):** L3 (ADR-11). The level can only go up. To lower it, write an ADR.
- **Hermetic, offline verification in one command:** `scripts/verify`. Run `scripts/verify --prepare` one time, with network.
- **Golden validation (rule 21):** `evals/`. `instrumentum evals` runs it in `scripts/verify`.
- **Discovery of base releases (rule 23):** `python3 -m instrumentum spec-sync`. It uses the network, outside the verification. It does not write.
- **Language:** ASD-STE100 Simplified Technical English for all text. The only exception is `README.es.md` (ADR-4).

## Bindings, vocabularies and limits

- **Configuration:** `instrumentum.json`, in the standard grammar. The schema is in `docs/ARCHITECTURE.md`.
- **Tag granularity (rule 2):** Each top-level function of `instrumentum/**/*.py` has a tag, if its name does not start with `_`. Tags on classes are optional. Each function of `scripts/verify` has a tag. Private helpers have no tag. The tag of their caller covers them.
- **`object.verb` verbs (rule 1):** The core of the base, without extensions: `parse`, `validate`, `compute`, `transform`, `format`, `create`, `read`, `list`, `search`, `update`, `delete`, `persist`, `emit`, `fetch`, `orchestrate`, `verify`.
- **Correct effects (rule 1):** For Python, `ast` finds the effects. For shell units, the shell adapter finds them.
- **Modules (rule 17, §6):** `module:core` ← `module:graph` ← `module:gates` ← `module:cli` ← `module:build` ← `module:tests`. `instrumentum graph add-node|add-edge` seeded them.
- **Test limits (§7):** A maximum of 5 tests for each requirement. A maximum cyclomatic complexity of 3 for each test. A maximum of 8 table rows. A maximum of 500 ms for each test. No skips. No file without tests. Properties are in `evals/invariants.py` with a fixed seed.
- **Anti-slop lint (§7.6):** ruff `0.8.6` (`ghcr.io/astral-sh/ruff@sha256:62f2e1a04cc789d427e1fc476a823b5d0745b2ec24474c79d4923d3c1b572742`) with `F, B, BLE, ARG, ERA, PIE, S110, S112, RET, SIM`. shellcheck `0.10.0` (`docker.io/koalaman/shellcheck@sha256:0fa384f2a6171aef8aab2999a531c8c8158727d54a8f20157a5c3c51a734d6b2`). No rule is disabled. `instrumentum lint` does not count `ERA001` on a line that cites a requirement or a flow (ADR-8, `dfd56e`).
- **Secrets:** gitleaks `8.21.2` (`ghcr.io/gitleaks/gitleaks@sha256:0e99e8821643ea5b235718642b93bb32486af9c8162c8b8731f7cbdc951a7f46`) with `--redact`.
- **Verification images:** `localhost/instrumentum-verify:1` from `tools/Containerfile.verify`. It uses `python:3.11-slim` by digest and `git=1:2.39.5-0+deb12u3`. `localhost/minimal-l2-verify:1` comes from the `tools/Containerfile.verify` of the example, which is a copy of the template.
- **Hermetic container (M8):** `podman run --rm --userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`.
- **Redundant tests (§7.1):** `testing.redundancy` 0.85 finds pairs by structure (`5405d1`). At L3, identical footprints of executed lines also find pairs (`6246c6`). `dominance` decides disputed pairs on demand (`253fed`). It mutates only their footprint lines, with 30 mutants and 120 s for each pair. It never mutates the full package (§10.2).
- **Brevity (§7.7):** The defaults of `brevity` in `instrumentum.json`: comment 100, block 3 lines, docstring 200, subject 72, body 400, PR 1500, report 800. No limit is increased.
- **File categories (M13):** `files.categories` of `instrumentum.json` (tooling, templates, test support, examples, audits) and the implicit categories.
- **Instruction sections (rule 25):** All sections of `AGENTS.md`.
- **Pressure round (A8):** A maximum of 3 rounds of `scripts/verify`. Then deliver with the last diagnosis.

## Gates (Appendix A)

| Gate | Rules | From | What enforces it | Status |
|---|---|---|---|---|
| G-SPEC | §0, §16, R22 | L1 | `instrumentum check` → `spec` (`47d792`) | active |
| G-TEST | M5, M6, §7 | L1 | `check` → `testing` (`2b94ae`, layers by `testing.integration`, redundant cases `5405d1`), `oracles` (`29bef4`). `run-tests` (`e12f20`). `runtime` footprints (`6246c6`) | active |
| G-LINT | M3, §7.6, §7.7 | L1 | `scripts/verify` (ruff, shellcheck) and `instrumentum lint` (`d0e49c`). `check` → `brevity` (`e65ab2`). `brevity --channel` (`f8ebb3`) for PRs and reports | active |
| G-HYGIENE | M8, M11, M13, §10, O6 | L1 | `check` → `hygiene` (`b3774a`, `6cce23`, `74f970`, `e737d8`, `5360bc`, `52581e`, loose files `f3d4d6`, references `5bfb57`). gitleaks and `instrumentum secrets` (`b9c6a7`). `templates/hooks/pre-commit` for staged changes (`027adb`) | active |
| Publishing (R23 applied to instrumentum) | M7, S5 | — | `check` → `releases` (`9680c5`). `scripts/build --check` (`6694e0`) | active |
| G-TRACE | M1, M2, R1–4, R6–11 | L2 | `check` → `trace` (`5b4580`, `41c54f`, `24c9b9`, `c9dfbf`) with the debt ratchet (`a04471`, `776bf2`). `catalog` (`cd41c6`) | active |
| G-GRAPH | M9, M13, R16–20 | L2 | `instrumentum graph check` on the own graph (`8a98f8`) | active |
| G-EVAL | Phase 8, R21 | L2 | `instrumentum evals` (`1967f5`): 4 golden scenarios and 7 invariants. Full verification of the example repository with the real images (`b76f7e`, summary `example`) | active |
| G-CLONE | M2, R5 | L2 / L3 | 5a: unique `object.verb` (`5b4580`). 5b–5c: `instrumentum clones` (`2916ad`, `7ff8e9`) | active |
| G-FLOW | M5, M13, R12–15 | L2 / L3 | Static: `check` → `flows` (`7614bf`). Runtime: `trace` (`13468e`) on a second test run and `runtime` (`9a57ca`): callers (static `5e0a77` and observed), mocks only at the boundary, span audit | active |
| G-PROCESS | M1, M6, M13, R18, R25–27 | L2 | `check` → `process`: instruction bindings (`b6bdf8`), criterion before code (`053131`), impact trailer for each commit (`acd201`) | active |

## Core commandments (M1–M16)

| # | How the project obeys it | Status |
|---|---|---|
| M1 | Requirements with a falsifiable criterion in `docs/REQUIREMENTS.md`. The criterion fails in its own commit before the code. Checks of rules 8 and 9 | meets |
| M2 | A tag for each unit, a unique ID and `object.verb`, a generated catalog. `clones` checks structural and behavioural clones (one allowed pair, below) | meets |
| M3 | Each check is code. Lint and images are pinned by digest | meets |
| M4 | Timeouts on each subprocess (git, derive_command, evals steps, build). Limited graph queries. Linear derivation (scale invariants) | meets |
| M5 | Tests by behaviour and seeded invariants. The commits record a deliberate alteration of each requirement. Limited mutation decides disputed test pairs (`359533`). Mutation of the full package occurs only if the owner asks for that audit | meets |
| M6 | Oracle protection (`oracles` gate). Workers that did not write the code write the tests | meets |
| M7 | The tool validates configuration, JUnit XML, linter output, gitleaks report, derive output and remote manifests before use | meets |
| M8 | Offline rootless verification with a read-only tree. Secrets are reported without values | meets |
| M9 | `instrumentum graph` is the single writer of the stored layer. One writer for each file of the package (`docs/ARCHITECTURE.md`) | meets |
| M10 | Own branch. Merge only with the authorization of the owner | partial |
| M11 | `CHANGELOG.md` for each element with 1 to 3 changes, checked | meets |
| M12 | The derived graph and the catalog are never saved | meets |
| M13 | Clutter gate. Each function has a production caller. Flows cover each capability | meets |
| M14 | No destructive operation outside `graph remove` | meets |
| M15 | Each failure gives an action (rule, object, expected, observed, action). `graph neighbors`, `catalog`, `id` and the debt list give local answers to agent questions. The list below shows what is not verified | meets |
| M16 | ADR-1 to ADR-6 in `docs/REQUIREMENTS.md` | meets |

## Shrinking debt (rule 11)

- `time tests/test_verify.py:test_verify_script_runs_every_gate=30000`: The single end-to-end test of `scripts/verify` builds the zipapp one time for each gate (approximately 10 s). Each other case takes 500 ms or less.

## Allowed clones (rule 5)

None.

## Base release evaluation log

| Version | Date | Decision | Reasoning |
|---|---|---|---|
| `v1.1.0` | 2026-12-07 | `ADOPTED` | Initial adoption at L2. The text is identical to the annotated tag. Its sha256 is in its manifest. |
| `v1.2.0` | 2026-12-08 | `ADOPTED` | G1: It applies (core, §7). G2: It closes skipped process, loose files, long prose and redundant tests. G3: `scripts/verify` VERIFIED (L3) after 21 findings were repaired. 8 structural and 13 footprint redundant pairs are in the debt list. G4: Adopted with instrumentum v0.5.0. |
| `v1.3.0` | 2026-12-08 | `ADOPTED` | G1: §10.2 applies (pruning). G2: It removes mutation of the full package from pruning. G3: `scripts/verify` VERIFIED (L3). G4: Adopted with instrumentum v0.6.0 (`dominance`). |
| `v1.4.0` | 2026-12-08 | `ADOPTED` | G1: §4.6 and §7.8 apply (L3 includes L2). G2: Impact evidence was review-only here, and no agent ran the query. G3: `scripts/verify` VERIFIED (L3), with the `Impact:` line on each branch commit. G4: Adopted with instrumentum v0.7.0. |

## Not verified yet

- JavaScript/TypeScript and Go adapters (planned `cabfdf`).
- Limited mutation dominance (`359533`) covers Python sources and unittest cases by default. Other runners must set `dominance.command`.
- At run time, rules 13–15 cover only the Python code. The audit of the shell units (`scripts/verify`, templates) is only static.
- Rule 5c probes only annotated pure functions. It does not probe 10 functions of this repository (`clones` shows them).
- Redundant cases by footprint (§7.1, L3) cover only Python test cases. The comparison of shell cases is by structure.
- The length limits for PR descriptions and agent reports apply only where CI or the agent harness sends them to `brevity --channel`.
