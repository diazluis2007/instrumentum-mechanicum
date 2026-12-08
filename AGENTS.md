Mandatory-Base: v1.4.0 | Repo: https://github.com/diazluis2007/lex-mechanicum.git | Profile: Library / SDK / CLI | Modules: S | Level: L3 | SHA256: fcf09a091f7b

# AGENTS.md — instrumentum-mechanicum

> Line 1 declares the base: lex-mechanicum v1.1.0, profile Library / SDK / CLI, module S, level **L3** (ADR-11). The enforced copy is in `docs/base-spec/`; `instrumentum check` compares its sha256 offline (rule 22). M1–M16 are binding. Do not load the whole specification: always §0–§2, module S and the summary of §4; §5–§6 when planning, §7–§8 when coding and testing, §9–§12 when integrating or reviewing versions. Concrete bindings: `BASE-CONFORMANCE.md`. Contract: `docs/ARCHITECTURE.md`.

`instrumentum` is the single toolset of lex-mechanicum: one artifact (`instrumentum.pyz`) plus `instrumentum.json` and `templates/` give any project the gates of its level without writing governance code. Everything is in English; the only exceptions are the Spanish versions `README.es.md` and `templates/README.es.md`, each kept in step with its English pair (ADR-4).

## How work is done

1. **Change class (§0.7):** P → tests and gates green; C (new or changed capability or flow) → requirement, `instrumentum graph neighbors --id fn:ID --dir in` (pasted into every brief of a slice that edits that ID), search for duplicates, test budget; A (public contract: orders, configuration keys, JSONL, failure text, templates) → an ADR in `docs/REQUIREMENTS.md` as well. `gate: review-only`
2. **Criterion first (M1, M6):** requirement `[req:ID]` in `docs/REQUIREMENTS.md` and a test in `tests/` (or a scenario in `evals/`) that cites it with `# req: ID` at the start of a line inside the test, red before producing, in its own commit. Whoever writes code does not write its tests and does not edit `tests/`, `evals/` or the requirements: a commit that touches them carries `Oracle-authorized-by: <verifier>`. `gate: process, oracles`
3. **Capability tag (§4.1):** every top-level function of the sources whose name does not start with `_` carries its two-line tag in the standard grammar, with an ID from `instrumentum id`, a verb of the vocabulary, honest `effects`, a test file that reaches it, and a place in a flow of `docs/ARCHITECTURE.md` (unless it is `public_surface`). The `high` ones are listed in `README.md` and `README.es.md`. `gate: trace, flows`
4. **Deliberate alteration:** every new oracle is turned red on purpose once (break what it guards, see it fail, restore) before it is trusted. `gate: review-only`
5. **One offline verification command:** `scripts/verify` (once, with network: `scripts/verify --prepare`) ends in `VERIFIED (L3)` or `UNVERIFIED (L3)`. Never pipe it into `tail` before a commit: check the verdict line and the exit code. Up to 3 rounds; then deliver with the last diagnosis. `gate: review-only`
6. **Own graph with the tool:** `docs/project-graph.jsonl` only changes through `instrumentum graph add-node|add-edge|remove`, in the same commit as its motive. `gate: graph`
7. **Own branch** from `main`; never push, merge into `main` or push tags without the owner's explicit authorization; never force push; a published tag never moves. Without a git identity, set `GIT_AUTHOR_*`/`GIT_COMMITTER_*` per commit. `gate: review-only`
8. **Ephemeral rootless containers** for everything that runs code: `--userns=keep-id --cap-drop=ALL --security-opt=no-new-privileges --read-only --tmpfs /tmp --network none -v "$PWD:/w:ro"`. With a remote podman, mounted temporary directories live under the repository and in `.gitignore` (`.tmp/`). Nothing is installed on the host. Secrets never in files or output. `gate: review-only`
9. **Releases:** bump `VERSION` in `instrumentum/__init__.py`, build with `scripts/build`, add the entry (`sha256_12`, `breaking`, `migration_notes`) to `releases-manifest.json`, merge into `main`, and tag that commit of `main` `vX.Y.Z` annotated with `vX.Y.Z sha256:<12 hex>`; a release published by mistake is marked `"withdrawn": true`, never moved. `gate: releases`
10. **Release discovery:** `instrumentum spec-sync` (with network, outside verification); each new base release is logged in `BASE-CONFORMANCE.md` after the 4 gates of §16.2. `gate: spec`
11. **Brevity (§7.7):** comments ≤ 100 characters and ≤ 3 lines, docstrings ≤ 200, commit subjects ≤ 72 and bodies ≤ 400; PR descriptions ≤ 1500 and the final report ≤ 800, checked with `python3 -m instrumentum brevity --channel pr|report`. Longer detail goes to an ADR or `docs/audits/` and is linked. `gate: brevity`
12. **No loose files (M13):** every tracked file matches a category of `instrumentum.json` (`files.categories`) or an implicit one; no helper scripts outside them. `gate: hygiene`
13. **Redundant tests (§7.1, §10.2):** a disputed test pair is decided with `python3 -m instrumentum dominance --trace F --pair A~B` on that pair only; never mutate the whole package unless the owner asks. `gate: testing`
14. **Impact evidence (rules 18, 27):** stage the change, run `python3 -m instrumentum graph impact`, review the dependents it lists, and end the commit message with its `Impact:` line; a commit that edits or removes an existing capability, an untagged helper it names, or a contract file without it fails. `gate: process`
15. **Iterate on the graph's scope (§7.8):** while working, run only the test files of `python3 -m instrumentum graph impact --tests` plus the ones you add; read the incoming `verifies` edges before adding a case and extend an existing case of the same requirement instead; only `scripts/verify` over the whole suite gives the verdict. `gate: review-only`

## Where each thing lives

| What | Where |
|---|---|
| Source package (built into `instrumentum.pyz`) | `instrumentum/` |
| Build and verification | `scripts/build`, `scripts/verify`, `tools/Containerfile.verify` |
| Files an adopting project copies | `templates/` |
| Requirements and ADRs (protected oracle) | `docs/REQUIREMENTS.md` |
| Contract, configuration schema, invariants, owners, flows | `docs/ARCHITECTURE.md` |
| Migration from per-project governance code | `docs/MIGRATION.md` |
| Conformance, vocabulary, debt, base release log | `BASE-CONFORMANCE.md` |
| Copy of the adopted base (never edited) | `docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md` |
| Own graph (stored layer) and configuration | `docs/project-graph.jsonl`, `instrumentum.json` |
| Tests (protected oracle) | `tests/` |
| Golden scenarios, example repositories, invariants (protected oracle) | `evals/` |
| One-off audit reports | `docs/audits/` |
| History per element | `CHANGELOG.md` |
| Published versions and their sha256 | `releases-manifest.json` |
| License | `LICENSE` (MIT) |
