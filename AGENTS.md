Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: Library / SDK / CLI | Modules: S | Level: L3 | SHA256: fcf09a091f7b

# AGENTS.md — instrumentum-mechanicum

> Line 1 declares the base: lex-mechanicum v1.4.0, profile Library / SDK / CLI, module S, level **L3** (ADR-11). The enforced copy is in `docs/base-spec/`. `instrumentum check` compares its sha256 offline (rule 22). M1–M16 are mandatory. Do not load the full specification. Always read §0–§2, module S and the summary of §4. Read §5–§6 for planning and §7–§8 for code and tests. Read §9–§12 for integration and for reviews of versions. The concrete bindings are in `BASE-CONFORMANCE.md`. The contract is in `docs/ARCHITECTURE.md`.

`instrumentum` is the single toolset of lex-mechanicum. One artifact (`instrumentum.pyz`), `instrumentum.json` and `templates/` give a project the gates of its level. The project does not write governance code. All text uses ASD-STE100 Simplified Technical English. The only exception is `README.es.md`, the Spanish version of `README.md`. Keep the two files equivalent (ADR-4).

## How work is done

1. **Change class (§0.7):** For class P, the tests and the gates must pass. Class C is a new or changed capability or flow. For class C, write a requirement and search for duplicates. Run `instrumentum graph neighbors --id fn:ID --dir in` and paste its output into each brief of a slice that edits that ID. Obey the test budget. Class A is a change to the public contract: orders, configuration keys, JSONL, failure text and templates. For class A, also write an ADR in `docs/REQUIREMENTS.md`. `gate: review-only`
2. **Criterion first (M1, M6):** Write the requirement `[req:ID]` in `docs/REQUIREMENTS.md`. Write a test in `tests/` (or a scenario in `evals/`) that cites it with `# req: ID` at the start of a line. The test must fail before you write the code. Put the test in its own commit. The writer of the code does not write its tests and does not edit `tests/`, `evals/` or the requirements. A commit that changes them must have `Oracle-authorized-by: <verifier>`. `gate: process, oracles`
3. **Capability tag (§4.1):** Each top-level function of the sources has its two-line tag in the standard grammar, if its name does not start with `_`. The tag has an ID from `instrumentum id` and a verb of the vocabulary. Its `effects` must be correct. A test file must reach the function. The function must have a place in a flow of `docs/ARCHITECTURE.md`. A `public_surface` function is the exception. `README.md` and `README.es.md` list the `high` functions. `gate: trace, flows`
4. **Deliberate alteration:** Before you trust a new oracle, make it fail one time. Break the item that it guards, make sure that it fails, then restore the item. `gate: review-only`
5. **One offline verification command:** Run `scripts/verify --prepare` one time, with network. Then run `scripts/verify`. The last line is `VERIFIED (L3)` or `UNVERIFIED (L3)`. Before a commit, do not send its output to `tail`. Read the verdict line and the exit code. Do a maximum of 3 rounds. Then give the last diagnosis. `gate: review-only`
6. **Own graph with the tool:** Change `docs/project-graph.jsonl` only with `instrumentum graph add-node|add-edge|remove`. Put the graph change in the same commit as its cause. `gate: graph`
7. **Own branch:** Work on your own branch from `main`. Do not push, merge into `main` or push tags without the explicit authorization of the owner. Never force push. Never move a published tag. If git has no identity, set `GIT_AUTHOR_*`/`GIT_COMMITTER_*` for each commit. `gate: review-only`
8. **Ephemeral rootless containers:** Run all code in a container with `--userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`. With a remote podman, put mounted temporary directories in the repository and in `.gitignore` (`.tmp/`). Do not install items on the host. Do not write secrets in files or in output. `gate: review-only`
9. **Releases:** Increase `VERSION` in `instrumentum/__init__.py` and build with `scripts/build`. Add the entry (`sha256_12`, `breaking`, `migration_notes`) to `releases-manifest.json` and merge into `main`. Tag that commit of `main` `vX.Y.Z`, annotated with `vX.Y.Z sha256:<12 hex>`. If you publish a release by mistake, mark it `"withdrawn": true`. Never move it. `gate: releases`
10. **Release discovery:** Run `instrumentum spec-sync` with network, outside the verification. For each new base release, apply the 4 gates of §16.2. Then write it in `BASE-CONFORMANCE.md`. `gate: spec`
11. **Brevity (§7.7):** A comment has a maximum of 100 characters and 3 lines. A docstring has a maximum of 200 characters. A commit subject has a maximum of 72 characters and a commit body 400. A PR description has a maximum of 1500 characters and the final report 800. Do a check with `python3 -m instrumentum brevity --channel pr|report`. Put longer detail in an ADR or in `docs/audits/`, and link to it. `gate: brevity`
12. **No loose files (M13):** Each tracked file must match a category of `instrumentum.json` (`files.categories`) or an implicit category. Do not add helper scripts outside these categories. `gate: hygiene`
13. **Redundant tests (§7.1, §10.2):** To decide a disputed test pair, run `python3 -m instrumentum dominance --trace F --pair A~B` on that pair only. Do not mutate the full package unless the owner asks for it. `gate: testing`
14. **Impact evidence (rules 18, 27):** Stage the change and run `python3 -m instrumentum graph impact`. Examine the dependents that it shows. Put its `Impact:` line at the end of the commit message. Some commits fail without this line: a commit that edits or removes an existing capability, an untagged helper that it names, or a contract file. `gate: process`
15. **Iterate on the scope of the graph (§7.8):** During the work, run only the test files of `python3 -m instrumentum graph impact --tests` and the test files that you add. Before you add a case, read the incoming `verifies` edges. If a case of the same requirement exists, extend it. Only `scripts/verify` on the full suite gives the verdict. `gate: review-only`
16. **Language (ASD-STE100):** Write all text in ASD-STE100 Simplified Technical English: documents, templates, comments, docstrings, messages and commit messages. Use short sentences: a maximum of 20 words in procedures and 25 words in descriptions. Use the active voice and one instruction in each sentence. Use one word for one meaning. Only `README.es.md` is in Spanish. `gate: review-only`

## Where each thing is

| What | Where |
|---|---|
| Source package (the build puts it in `instrumentum.pyz`) | `instrumentum/` |
| Build and verification | `scripts/build`, `scripts/verify`, `tools/Containerfile.verify` |
| Files that an adopting project copies | `templates/` |
| Requirements and ADRs (protected oracle) | `docs/REQUIREMENTS.md` |
| Contract, configuration schema, invariants, owners, flows | `docs/ARCHITECTURE.md` |
| Migration from governance code of each project | `docs/MIGRATION.md` |
| Conformance, vocabulary, debt, log of base releases | `BASE-CONFORMANCE.md` |
| Copy of the adopted base (do not edit) | `docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md` |
| Own graph (stored layer) and configuration | `docs/project-graph.jsonl`, `instrumentum.json` |
| Tests (protected oracle) | `tests/` |
| Golden scenarios, example repositories, invariants (protected oracle) | `evals/` |
| Reports of single audits | `docs/audits/` |
| History of each element | `CHANGELOG.md` |
| Published versions and their sha256 | `releases-manifest.json` |
| License | `LICENSE` (MIT) |
