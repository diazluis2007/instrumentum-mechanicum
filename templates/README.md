# Adopting instrumentum in a project

This guide is in ASD-STE100 Simplified Technical English.

These three items give a project every gate of its level:

- One pinned file: `instrumentum.pyz`.
- One configuration file: `instrumentum.json`.
- The files of this directory.

Do these steps:

0. **Make a git repository on `main`:** Use `git init -b main`. If the main branch has a different name, write that name in the `oracles.main` key. The oracle gate compares each commit with `main`.
1. **Copy the artifact:** Copy `instrumentum.pyz` from a release tag of instrumentum-mechanicum to `tools/instrumentum.pyz`. Use this command: `mkdir -p tools && curl -fsSL https://raw.githubusercontent.com/diazluis2007/instrumentum-mechanicum/vX.Y.Z/instrumentum.pyz -o tools/instrumentum.pyz`.
   - Do a check of the file with `sha256sum tools/instrumentum.pyz`. The result must start with the `sha256_12` of that version in `releases-manifest.json`. The tag message also shows this value.
   - Do not edit the file.
2. **Write `instrumentum.json`** at the root. Start from `templates/instrumentum.json`.
   - Write the `sources`, `tests` and `docs` keys.
   - If your conventions are different, add the keys of `docs/ARCHITECTURE.md`.
   - In `hooks`, write the functions that only code outside the repository calls. Examples are the public API of a library, a CLI entry point and framework callbacks. For each other function, rule 13 must find a production caller.
   - An unknown key is an error.
   - To pin the tool, add `"tool": {"path": "tools/instrumentum.pyz", "sha256_12": "…", "version": "X.Y.Z"}`.
3. **Copy the templates:**
   - Copy `templates/AGENTS.md` to `AGENTS.md`. Copy `templates/BASE-CONFORMANCE.md` to `BASE-CONFORMANCE.md`. In the two files, replace the `<placeholders>` and set the status of M1–M16.
   - Line 1 shows the profile, the modules, the level and the sha256 of the specification copy. Line 1 must be the same in the two files.
   - Copy the base specification from its tag: `mkdir -p docs/base-spec && curl -fsSL https://raw.githubusercontent.com/diazluis2007/lex-mechanicum/v1.4.0/BASE-TECHNICAL-SPECIFICATION.md -o docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md`.
   - Write the first 12 hex digits of its `sha256sum` in line 1. This value must be the same as the `sha256_12` of that version in the `releases-manifest.json` of lex-mechanicum.
   - Copy `templates/scripts/verify` to `scripts/verify`. Keep it executable.
   - Copy `templates/Containerfile.verify` to `tools/Containerfile.verify`.
   - Edit the variables at the top of the script: `IMG`, `RUFF_PATHS`, `SHELL_FILES` and `TEST_CMD`.
   - For steps of your own, use `CONTAINER_STEPS`, `HOST_STEPS` and `SKIP_GATES`. A container step runs in the verification container. A host step runs on the host, for example a test against real infrastructure.
   - Your steps write `== SUMMARY NAME: …` lines. Add each new name to `verify.extra_summaries`.
   - If your tests are shell scripts, copy `templates/test/junit.sh` near your test helper. Then each suite writes JUnit XML with `junit_case NAME MS [fail|skip MESSAGE]` and `junit_write FILE SUITE`.
   - Copy `templates/hooks/pre-commit` to `.git/hooks/pre-commit` and make it executable. This hook uses the pinned gitleaks image to find secrets in the staged changes. It works offline. If it finds a secret, it stops the commit (§8).
   - Put integration tests in their own files. Write their globs in `testing.integration`. Each requirement gets a budget of 5 integration cases and 5 s for each case (§7.1).
   - The base tags impure private units too. To use this granularity, set `rules.granularity` to `base`.
4. **Level L3:** At L3, `scripts/verify` runs `clones` (rules 5b–5c).
   - Annotate pure functions. Rule 5c can then probe them.
   - The verifier writes accepted pairs under `## Allowed clones (rule 5)` in `BASE-CONFORMANCE.md`.
   - The script also runs the tests a second time under `instrumentum trace`. Then it runs `runtime` (rules 13–15).
   - The test file of a flow must call each unconditional span of the flow.
   - Flow tests can only mock external modules.
   - A flow must not make undeclared calls to capabilities with effects.
   - These rules apply only to Python. If your tests use a different language, put `runtime` in `SKIP_GATES`. Then supply that summary with a step of your own.
   - A full project: [`evals/examples/minimal-l3/`](../evals/examples/minimal-l3/).
5. **Write the documents:** Write `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md` (flows), `CHANGELOG.md` and `README.md`.
   - A requirement line has this format: `[req:ID] title · criterion: … · method: T · priority: high · status: active`.
   - Tests cite requirements with `# req: ID`.
   - From L2, `evals/` must have one golden scenario or one seeded invariant. A golden scenario is `evals/scenarios/NAME/steps.json` + `expected.txt`. A seeded invariant is an `invariant_*` function in `evals/invariants.py`.
   - The grammar can be in a different language, for example Spanish. Describe it in `instrumentum.json` with the `grammar.*`, `testing.*` and `debt.*` keys. You do not write code for it.
6. **Seed the graph** (L2): Use `python3 tools/instrumentum.pyz graph add-node …` and `graph add-edge …` for modules and their dependencies. Do not edit `docs/project-graph.jsonl` by hand.
7. **Verify:** Run `scripts/verify --prepare` one time, with network. This command builds the verification image and pulls the pinned lint and secret images. Then run `scripts/verify` offline. The last line is `VERIFIED (Ln)` or `UNVERIFIED (Ln)`.
8. **Existing violations:** Write them in the `## Shrinking debt (rule 11)` section of `BASE-CONFORMANCE.md`. This list can only become shorter.

Add `.tmp/` to `.gitignore`. A container can only mount a temporary directory that is in the repository.

[`evals/examples/minimal-l2/`](../evals/examples/minimal-l2/) is a full project that uses these steps. Each change of instrumentum verifies it with the real images.

To move your own governance scripts (traceability, graph or verification) to instrumentum, read [`docs/MIGRATION.md`](../docs/MIGRATION.md).
