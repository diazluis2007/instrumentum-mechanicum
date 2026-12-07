# Adopting instrumentum in a project

🌐 **English** · [Español](./README.es.md)

One pinned file (`instrumentum.pyz`), one configuration file and the files of this directory give a project every gate of its level.

0. **A git repository on `main`:** `git init -b main` (another name for the main branch goes in the `oracles.main` key); the oracle gate compares every commit with `main`.
1. **Copy the artifact** from a release tag of instrumentum-mechanicum to `tools/instrumentum.pyz` (`mkdir -p tools && curl -fsSL https://raw.githubusercontent.com/diazluis2007/instrumentum-mechanicum/vX.Y.Z/instrumentum.pyz -o tools/instrumentum.pyz`). Check it: `sha256sum tools/instrumentum.pyz` must start with the `sha256_12` of that version in `releases-manifest.json` (and in the tag message). Never edit the file.
2. **Write `instrumentum.json`** at the root (start from `templates/instrumentum.json`): `sources`, `tests`, `docs` and, if your conventions differ, the keys of `docs/ARCHITECTURE.md`. List in `hooks` the functions that only code outside the repository calls (the public API of a library, a CLI entry point, framework callbacks): rule 13 requires a production caller for every other function. Unknown keys are errors. Add `"tool": {"path": "tools/instrumentum.pyz", "sha256_12": "…", "version": "X.Y.Z"}` to pin it.
3. **Copy the templates:**
   - `templates/AGENTS.md` → `AGENTS.md` and `templates/BASE-CONFORMANCE.md` → `BASE-CONFORMANCE.md`; fill the `<placeholders>`, line 1 (profile, modules, level, sha256 of the spec copy; the same line in both files) and the M1–M16 statuses.
   - Copy the base specification from its tag: `mkdir -p docs/base-spec && curl -fsSL https://raw.githubusercontent.com/diazluis2007/lex-mechanicum/v1.1.0/BASE-TECHNICAL-SPECIFICATION.md -o docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md`; its `sha256sum` (first 12 hex) goes in line 1 and must equal the `sha256_12` of that version in lex-mechanicum's `releases-manifest.json`.
   - `templates/scripts/verify` → `scripts/verify` (keep it executable) and `templates/Containerfile.verify` → `tools/Containerfile.verify`. Edit the variables at the top of the script (`IMG`, `RUFF_PATHS`, `SHELL_FILES`, `TEST_CMD`, and `CONTAINER_STEPS`/`HOST_STEPS`/`SKIP_GATES` for steps of your own, in the verification container or, when they need the host, such as a test against real infrastructure, on the host: they print `== SUMMARY NAME: …` lines; list new names in `verify.extra_summaries`).
   - If your tests are shell scripts, copy `templates/test/junit.sh` next to your test helper so that each suite writes JUnit XML (`junit_case NAME MS [fail|skip MESSAGE]`, `junit_write FILE SUITE`).
   - Copy `templates/hooks/pre-commit` to `.git/hooks/pre-commit` (executable): it scans the staged changes for secrets with the pinned gitleaks image, offline, and blocks the commit on a finding (§8).
   - Integration tests in their own files: list them in `testing.integration` (globs); they get their own budget of 5 cases per requirement and 5 s per case (§7.1). For the base's default granularity (impure private units tagged too) set `rules.granularity` to `base`.
   - Level L3: `scripts/verify` runs `clones` (rules 5b–5c; annotate pure functions so rule 5c can probe them, and let the verifier list accepted pairs under `## Allowed clones (rule 5)` in `BASE-CONFORMANCE.md`). It also runs the tests a second time under `instrumentum trace` and then `runtime` (rules 13–15): every unconditional span of a flow must be called in the flow's test file, flow tests may only mock external modules, and a flow must not make undeclared calls to capabilities with effects. Python only; with tests in another language put `runtime` in `SKIP_GATES` and provide that summary with your own step. A complete project: [`evals/examples/minimal-l3/`](../evals/examples/minimal-l3/).
4. **Write the documents:** `docs/REQUIREMENTS.md` (`[req:ID] title · criterion: … · method: T · priority: high · status: active`), `docs/ARCHITECTURE.md` (flows), `CHANGELOG.md`, `README.md`. Tests cite requirements with `# req: ID`. From L2, `evals/` holds at least one golden scenario (`evals/scenarios/NAME/steps.json` + `expected.txt`) or one seeded invariant (`invariant_*` functions in `evals/invariants.py`). The grammar may be in another language (for example, Spanish): it is described in `instrumentum.json` (`grammar.*`, `testing.*`, `debt.*` keys), without code.
5. **Seed the graph** (L2): `python3 tools/instrumentum.pyz graph add-node …` and `graph add-edge …` for modules and their dependencies; `docs/project-graph.jsonl` is never edited by hand.
6. **Verify:** `scripts/verify --prepare` once, with network (builds the verification image, pulls the pinned lint and secret images); then `scripts/verify` offline. It ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`.
7. **Existing violations:** list them in the `## Shrinking debt (rule 11)` section of `BASE-CONFORMANCE.md`; the list only shrinks.

Add `.tmp/` to `.gitignore`: anything mounted into a container from a temporary directory must live under the repository.

A complete project built this way, verified on every change of instrumentum with the real images: [`evals/examples/minimal-l2/`](../evals/examples/minimal-l2/).

To move existing governance of your own (traceability, graph or verification scripts) to instrumentum: [`docs/MIGRATION.md`](../docs/MIGRATION.md).
