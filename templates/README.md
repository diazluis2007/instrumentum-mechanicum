# Adopting instrumentum in a project

🌐 **English** · [Español](./README.es.md)

One pinned file (`instrumentum.pyz`), one configuration file and the files of this directory give a project every gate of its level.

1. **Copy the artifact** from a release tag of instrumentum-mechanicum to `tools/instrumentum.pyz`. Check it: `sha256sum tools/instrumentum.pyz` must start with the `sha256_12` of that version in `releases-manifest.json` (and in the tag message). Never edit the file.
2. **Write `instrumentum.json`** at the root (start from `templates/instrumentum.json`): `sources`, `tests`, `docs` and, if your conventions differ, the keys of `docs/ARCHITECTURE.md`. Unknown keys are errors. Add `"tool": {"path": "tools/instrumentum.pyz", "sha256_12": "…", "version": "X.Y.Z"}` to pin it.
3. **Copy the templates:**
   - `templates/AGENTS.md` → `AGENTS.md` and `templates/BASE-CONFORMANCE.md` → `BASE-CONFORMANCE.md`; fill the `<placeholders>`, line 1 (profile, modules, level, sha256 of the spec copy) and the M1–M16 statuses.
   - Copy the base specification to `docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md`.
   - `templates/scripts/verify` → `scripts/verify` (keep it executable) and `templates/Containerfile.verify` → `tools/Containerfile.verify`. Edit the variables at the top of the script (`IMG`, `RUFF_PATHS`, `SHELL_FILES`, `TEST_CMD`, and `CONTAINER_STEPS`/`HOST_STEPS`/`SKIP_GATES` for steps of your own, in the verification container or, when they need the host, such as a test against real infrastructure, on the host: they print `== SUMMARY NAME: …` lines; list new names in `verify.extra_summaries`).
   - If your tests are shell scripts, copy `templates/test/junit.sh` next to your test helper so that each suite writes JUnit XML (`junit_case NAME MS [fail|skip MESSAGE]`, `junit_write FILE SUITE`).
4. **Write the documents:** `docs/REQUIREMENTS.md` (`[req:ID] title · criterion: … · method: T · priority: high · status: active`), `docs/ARCHITECTURE.md` (flows), `CHANGELOG.md`, `README.md`. Tests cite requirements with `# req: ID`. The grammar may be in another language (for example, Spanish): it is described in `instrumentum.json` (`grammar.*`, `testing.*`, `debt.*` keys), without code.
5. **Seed the graph** (L2): `python3 tools/instrumentum.pyz graph add-node …` and `graph add-edge …` for modules and their dependencies; `docs/project-graph.jsonl` is never edited by hand.
6. **Verify:** `scripts/verify --prepare` once, with network (builds the verification image, pulls the pinned lint and secret images); then `scripts/verify` offline. It ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`.
7. **Existing violations:** list them in the `## Shrinking debt (rule 11)` section of `BASE-CONFORMANCE.md`; the list only shrinks.

Add `.tmp/` to `.gitignore`: anything mounted into a container from a temporary directory must live under the repository.

To move existing governance of your own (traceability, graph or verification scripts) to instrumentum: [`docs/MIGRATION.md`](../docs/MIGRATION.md).
