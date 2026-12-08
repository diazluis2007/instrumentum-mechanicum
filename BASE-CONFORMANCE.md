Mandatory-Base: v1.2.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: Library / SDK / CLI | Modules: S | Level: L3 | SHA256: 7fcdadc64e24

# Base conformance (`BASE-CONFORMANCE.md`)

- **Enforced version:** lex-mechanicum `v1.2.0` (SHA256 `7fcdadc64e24`), identical copy of the annotated tag `v1.2.0` in `docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md`.
- **Base repository:** `https://github.com/diazluis2007/lex-mechanicum.git`
- **Profile and modules:** Library / SDK / CLI · S.
- **Declared level (§0.8):** L3 (ADR-11; it only goes up, lowering it requires an ADR).
- **Hermetic, offline verification in one command:** `scripts/verify` (with network, once: `scripts/verify --prepare`).
- **Golden validation (rule 21):** `evals/`, run by `instrumentum evals` inside `scripts/verify`.
- **Discovery of base releases (rule 23):** `python3 -m instrumentum spec-sync`, with network and outside verification; it writes nothing.

## Bindings, vocabularies and ceilings

- **Configuration:** `instrumentum.json` (standard grammar; schema in `docs/ARCHITECTURE.md`).
- **Tag granularity (rule 2):** every top-level function of `instrumentum/**/*.py` whose name does not start with `_` (classes optional), and every function of `scripts/verify`; private helpers stay untagged and are covered by their caller's tag.
- **`object.verb` verbs (rule 1):** core of the base without extensions: `parse`, `validate`, `compute`, `transform`, `format`, `create`, `read`, `list`, `search`, `update`, `delete`, `persist`, `emit`, `fetch`, `orchestrate`, `verify`.
- **Honest effects (rule 1):** by `ast` for Python; shell units by the shell adapter.
- **Modules (rule 17, §6):** `module:core` ← `module:graph` ← `module:gates` ← `module:cli` ← `module:build` ← `module:tests`, seeded with `instrumentum graph add-node|add-edge`.
- **Test ceilings (§7):** ≤ 5 tests per requirement, cyclomatic complexity ≤ 3 per test, ≤ 8 table rows, ≤ 500 ms per test, no skips, no file without tests. Properties live in `evals/invariants.py` with a fixed seed.
- **Anti-slop lint (§7.6):** ruff `0.8.6` (`ghcr.io/astral-sh/ruff@sha256:62f2e1a04cc789d427e1fc476a823b5d0745b2ec24474c79d4923d3c1b572742`) with `F, B, BLE, ARG, ERA, PIE, S110, S112, RET, SIM`; shellcheck `0.10.0` (`docker.io/koalaman/shellcheck@sha256:0fa384f2a6171aef8aab2999a531c8c8158727d54a8f20157a5c3c51a734d6b2`). Disabled: none; `ERA001` on a requirement or flow citation line is not counted by `instrumentum lint` (ADR-8, `dfd56e`).
- **Secrets:** gitleaks `8.21.2` (`ghcr.io/gitleaks/gitleaks@sha256:0e99e8821643ea5b235718642b93bb32486af9c8162c8b8731f7cbdc951a7f46`) with `--redact`.
- **Verification images:** `localhost/instrumentum-verify:1` from `tools/Containerfile.verify` (`python:3.11-slim` by digest and `git=1:2.39.5-0+deb12u3`), and `localhost/minimal-l2-verify:1` from the example's own `tools/Containerfile.verify` (the copy of the template).
- **Hermetic container (M8):** `podman run --rm --userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`.
- **Redundant tests (§7.1):** `testing.redundancy` 0.85 (structure, `5405d1`) and identical executed-line footprints at L3 (`6246c6`); no mutation tool bound (§10.2: the verifier decides which case of a pair goes).
- **Brevity (§7.7):** defaults of `brevity` in `instrumentum.json` (comment 100, block 3 lines, docstring 200, subject 72, body 400, PR 1500, report 800); none raised.
- **File categories (M13):** `files.categories` of `instrumentum.json` (tooling, templates, test support, examples, audits) plus the implicit ones.
- **Instruction sections (rule 25):** every section of `AGENTS.md`.
- **Pressure round (A8):** 3 rounds against `scripts/verify` before delivering with the last diagnosis.

## Gates (Appendix A)

| Gate | Rules | From | What enforces it | Status |
|---|---|---|---|---|
| G-SPEC | §0, §16, R22 | L1 | `instrumentum check` → `spec` (`47d792`) | active |
| G-TEST | M5, M6, §7 | L1 | `check` → `testing` (`2b94ae`, layers by `testing.integration`; redundant cases `5405d1`), `oracles` (`29bef4`); `run-tests` (`e12f20`); `runtime` footprints (`6246c6`) | active |
| G-LINT | M3, §7.6, §7.7 | L1 | `scripts/verify` (ruff, shellcheck) + `instrumentum lint` (`d0e49c`); `check` → `brevity` (`e65ab2`); `brevity --channel` (`f8ebb3`) for PRs and reports | active |
| G-HYGIENE | M8, M11, M13, §10, O6 | L1 | `check` → `hygiene` (`b3774a`, `6cce23`, `74f970`, `e737d8`, `5360bc`, `52581e`, loose files `f3d4d6`, references `5bfb57`); gitleaks + `instrumentum secrets` (`b9c6a7`); staged changes by `templates/hooks/pre-commit` (`027adb`) | active |
| Publishing (R23 applied to instrumentum) | M7, S5 | — | `check` → `releases` (`9680c5`); `scripts/build --check` (`6694e0`) | active |
| G-TRACE | M1, M2, R1–4, R6–11 | L2 | `check` → `trace` (`5b4580`, `41c54f`, `24c9b9`, `c9dfbf`) with the debt ratchet (`a04471`, `776bf2`); `catalog` (`cd41c6`) | active |
| G-GRAPH | M9, M13, R16–20 | L2 | `instrumentum graph check` on the own graph (`8a98f8`) | active |
| G-EVAL | Phase 8, R21 | L2 | `instrumentum evals` (`1967f5`): 4 golden scenarios and 7 invariants; the example repository verified end to end with the real images (`b76f7e`, summary `example`) | active |
| G-CLONE | M2, R5 | L2 / L3 | 5a: unique `object.verb` (`5b4580`); 5b–5c: `instrumentum clones` (`2916ad`, `7ff8e9`) | active |
| G-FLOW | M5, M13, R12–15 | L2 / L3 | static: `check` → `flows` (`7614bf`); runtime: `trace` (`13468e`) over a second test run and `runtime` (`9a57ca`): callers (static `5e0a77` plus observed), boundary-only mocks, span audit | active |
| G-PROCESS | M1, M6, R25–26 | L2 | `check` → `process`: instruction bindings (`b6bdf8`), criterion before code (`053131`) | active |

## Core commandments (M1–M16)

| # | How it is met | Status |
|---|---|---|
| M1 | Requirements with a falsifiable criterion in `docs/REQUIREMENTS.md`; criterion red in its own commit before producing; rule 8/9 checks | meets |
| M2 | Tag per unit, unique ID and `object.verb`, generated catalog; structural and behavioural clones checked by `clones` (one allowed pair, listed below) | meets |
| M3 | Every check is code; lint and images pinned by digest | meets |
| M4 | Timeouts on every subprocess (git, derive_command, evals steps, build); bounded graph queries; linear derivation (scale invariants) | meets |
| M5 | Tests by behaviour, seeded invariants, deliberate alterations of every requirement recorded in the commits; no mutation-testing tool yet (planned `d52240`) | partial |
| M6 | Oracle protection (`oracles` gate); tests written by workers other than the code authors | meets |
| M7 | Configuration, JUnit XML, linter output, gitleaks report, derive output and remote manifests validated before use | meets |
| M8 | Offline rootless verification with a read-only tree; secrets reported without values | meets |
| M9 | `instrumentum graph` is the single writer of the stored layer; one writer per file of the package (`docs/ARCHITECTURE.md`) | meets |
| M10 | Own branch; merge only by the owner's authorization | partial |
| M11 | `CHANGELOG.md` per element with 1 to 3 changes, checked | meets |
| M12 | Derived graph and catalog never saved | meets |
| M13 | Clutter gate; every function has a production caller; flows cover every capability | meets |
| M14 | No destructive operation outside `graph remove` | meets |
| M15 | Every failure is actionable (rule, object, expected, observed, action); `graph neighbors`, `catalog`, `id` and the debt list answer locally what an agent would otherwise ask; what is not verified is listed below | meets |
| M16 | ADR-1 to ADR-6 in `docs/REQUIREMENTS.md` | meets |

## Shrinking debt (rule 11)

- `time tests/test_verify.py:test_verify_script_runs_every_gate=30000`: the one end-to-end test of `scripts/verify` builds the zipapp once per gate (about 10 s); every other case stays ≤ 500 ms.
- `redundant tests/test_clones.py:test_a_constant_answer_to_every_generated_input_is_not_a_clone~tests/test_clones.py:test_agreement_on_boundary_inputs_alone_passes`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant tests/test_config.py:test_invalid_json_is_a_usage_error~tests/test_config.py:test_unknown_keys_are_rejected`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant tests/test_config.py:test_invalid_json_is_a_usage_error~tests/test_config.py:test_wrong_type_names_its_path`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant tests/test_config.py:test_unknown_keys_are_rejected~tests/test_config.py:test_wrong_type_names_its_path`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant tests/test_flows.py:test_reference_in_a_comment_does_not_count~tests/test_flows.py:test_self_reference_only_fails_rule_13`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant tests/test_git_gates.py:test_unreadable_manifest_fails~tests/test_git_gates.py:test_wrong_sha_in_manifest_fails`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant tests/test_tools.py:test_shellcheck_finding_fails~tests/test_tools.py:test_unreadable_line_fails`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant tests/test_verify.py:test_template_script_with_images_missing~tests/test_verify.py:test_verify_script_with_images_missing`: same structure, different literals; merge into one table case or allow the pair (verifier)
- `redundant-footprint tests/test_evals_sync.py:test_logged_release_is_up_to_date~tests/test_evals_sync.py:test_tag_outside_manifest_is_ignored`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_flows.py:test_capability_outside_every_flow_fails_rule_13~tests/test_flows.py:test_span_to_unknown_capability_fails_rule_12`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_flows.py:test_reference_in_a_comment_does_not_count~tests/test_flows.py:test_unreferenced_private_helper_fails_rule_13`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_flows.py:test_reference_in_a_comment_does_not_count~tests/test_flows.py:test_self_reference_only_fails_rule_13`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_flows.py:test_self_reference_only_fails_rule_13~tests/test_flows.py:test_unreferenced_private_helper_fails_rule_13`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_all_green_l2_verified~tests/test_tools.py:test_l1_verified`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_catalog_order_follows_id_not_file_order~tests/test_tools.py:test_deterministic_and_writes_nothing`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_catalog_order_follows_id_not_file_order~tests/test_tools.py:test_planned_in_separate_section`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_catalog_order_follows_id_not_file_order~tests/test_tools.py:test_sorted_catalog_and_matrix`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_deterministic_and_writes_nothing~tests/test_tools.py:test_planned_in_separate_section`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_deterministic_and_writes_nothing~tests/test_tools.py:test_sorted_catalog_and_matrix`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_header_without_level_is_l3~tests/test_tools.py:test_l3_without_l3_gates_is_unverified`: same executed lines, different assertions; merge into one case or allow the pair (verifier)
- `redundant-footprint tests/test_tools.py:test_planned_in_separate_section~tests/test_tools.py:test_sorted_catalog_and_matrix`: same executed lines, different assertions; merge into one case or allow the pair (verifier)

## Allowed clones (rule 5)

None.

## Base release evaluation log

| Version | Date | Decision | Reasoning |
|---|---|---|---|
| `v1.1.0` | 2026-12-07 | `ADOPTED` | Initial adoption at L2; the text is identical to the annotated tag and its sha256 is in its manifest. |
| `v1.2.0` | 2026-12-08 | `ADOPTED` | G1 applies (core, §7). G2: closes skipped process, loose files, verbose prose and redundant tests. G3: `scripts/verify` VERIFIED (L3) with 21 findings fixed; 8 structural and 13 footprint redundant pairs ratcheted as debt. G4: adopted with instrumentum v0.5.0. |

## Not verified yet

- JavaScript/TypeScript and Go adapters (planned `cabfdf`).
- Mutation reports (`d52240`). Rules 13–15 at run time cover the Python code only: the shell units (`scripts/verify`, templates) are audited statically.
- Rule 5c probes only annotated pure functions: 10 of this repository are not probed (reported by `clones`).
- Redundant cases by footprint (§7.1, L3) cover Python test cases only; shell cases are compared by structure.
- PR descriptions and agent reports are bounded only where CI or the agent harness pipes them to `brevity --channel`.
