# instrumentum-mechanicum

🌐 **English** · [Español](./README.es.md)

## Purpose

`instrumentum` is the single toolset of [lex-mechanicum](https://github.com/diazluis2007/lex-mechanicum). One artifact (`instrumentum.pyz`), one configuration file (`instrumentum.json`) and the files of `templates/` give any project the gates of levels **L1**, **L2** and, for Python, **L3** (clones since v0.3.0, runtime audit since v0.4.0), and the gates of base v1.2.0 since v0.5.0 without writing governance code: no project needs its own scripts for traceability, graph, test budgets or verdict.

Python >= 3.11, standard library only. Third-party tools (ruff, shellcheck, gitleaks, …) are never installed or run by instrumentum: `scripts/verify` runs them in pinned containers and pipes their output to it.

## Quick start (adopting a project)

Full detail: [`templates/README.md`](./templates/README.md) (in Spanish: [`templates/README.es.md`](./templates/README.es.md)).

1. Copy `instrumentum.pyz` from a release tag to `tools/instrumentum.pyz` (`curl -fsSL https://raw.githubusercontent.com/diazluis2007/instrumentum-mechanicum/vX.Y.Z/instrumentum.pyz -o tools/instrumentum.pyz`). `sha256sum` of it must start with the `sha256_12` of that version in `releases-manifest.json` (and in the tag message). Never edit it.
2. Write `instrumentum.json` at the root (start from `templates/instrumentum.json`); list in `hooks` the functions only outside code calls (a library's public API, entry points). Unknown keys are errors. Optionally pin the tool with the `tool` key.
3. Copy the templates: `AGENTS.md`, `BASE-CONFORMANCE.md`, the base specification copy under `docs/base-spec/`, `scripts/verify` and `tools/Containerfile.verify`.
4. Write `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `CHANGELOG.md` and `README.md`; tests cite requirements with `# req: ID`. Shell test suites write JUnit XML with `templates/test/junit.sh`.
5. Seed the graph (L2) with `python3 tools/instrumentum.pyz graph add-node …` and `graph add-edge …`.
6. `scripts/verify --prepare` once, with network; then `scripts/verify` offline. It ends in `VERIFIED (Ln)` or `UNVERIFIED (Ln)`.

The repository is a git repository whose main branch is `main` (`git init -b main`; another name goes in `oracles.main`). Add `.tmp/` to `.gitignore`. List existing violations in the debt section of `BASE-CONFORMANCE.md`; it only shrinks.

## Orders

```
instrumentum [--repo DIR] ORDER [ARGS]
python3 instrumentum.pyz [--repo DIR] ORDER
python3 -m instrumentum [--repo DIR] ORDER
```

| Order | Behaviour |
|---|---|
| `graph SUB …` | the project graph (§4.4): `fmt [--check]`, `add-node`, `add-edge`, `remove`, `derive [--out F]`, `check`, `summary`, `neighbors`, `impact [--tests] [--commit REV]` (dependents of the staged change or of REV and its `Impact:` trailer, rule 27; with `--tests`, the test files to iterate on, §7.8) |
| `check` | every static gate of the declared level; prints the debt count and one summary per gate |
| `run-tests [--junit F …] [--junit-out F]` | test outcome from JUnit XML, or from the built-in runner when no `--junit` is given |
| `evals` | golden scenarios and invariants |
| `lint` | linter output on stdin (ruff, shellcheck); `ERA001` on a `# req:` or flow citation line is not counted (ADR-8) |
| `secrets` | gitleaks JSON report on stdin |
| `verdict [--expect A,B,…]` | summaries on stdin → `VERIFIED (Ln)` or `UNVERIFIED (Ln)` |
| `catalog` | generated capability catalog and traceability matrix (Markdown) |
| `id` | a new random 6-hex ID not present in the repository |
| `spec-sync [--check]` | with network: newer releases of the base and of instrumentum (`--check` is the name the base gives it; it never writes) |
| `clones` | L3: structural clones (rule 5b) and behavioural clones (5c, pure annotated Python functions on seeded inputs), minus the pairs of `## Allowed clones (rule 5)` |
| `trace --out F -- CMD…` | L3: runs CMD (a Python test run) with a profiler that records, per test case, the calls into the project's Python functions (subprocesses included) |
| `runtime --trace F` | L3: rule 13 with the observed callers added to the static ones, rule 14 (no mock of a project module in flow tests) and rule 15 (declared spans observed, no undeclared detour with effects) |
| `brevity --channel pr\|report` | a PR description or an agent's final report on stdin, bounded outside fenced blocks (§7.7, base v1.2.0); for CI or the agent harness, not part of the verdict |
| `dominance --trace F [--pair A~B …]` | on demand: decides each disputed test pair by mutating only the lines its two cases ran, under a mutant cap and a time budget (§10.2); never the whole package |
| `version` | prints `instrumentum X.Y.Z` |

Exit codes: `0` success, `1` failures found (for `spec-sync`: new releases), `2` invalid usage (including an argument the order does not define), invalid configuration or unreadable input.

Failure line (stderr): `[FAIL] [rule R] OBJECT: expected E; observed O; action: A`.
Summary line (stdout), one per gate: `== SUMMARY NAME: N OK, N FAIL, N SKIP ==`.
Usage errors (stderr): `instrumentum: MESSAGE`.

### Summaries and levels

The level comes from line 1 of `AGENTS.md` (`Level: Ln`); `check` runs only the gates of the declared level.

| Summary | Printed by | Level |
|---|---|---|
| `spec`, `testing`, `oracles`, `hygiene`, `releases` | `check` | L1 |
| `tests` | `run-tests` | L1 |
| `lint` | `lint` | L1 |
| `secrets` | `secrets` | L1 |
| `trace`, `flows` | `check` | L2 |
| `brevity` | `check` | L1, base v1.2.0 |
| `process` | `check` | L2, base v1.2.0 |
| `graph` | `scripts/verify` around `graph check` | L2 |
| `evals` | `evals` | L2 |
| `clones` | `clones` | L3 |
| `runtime` | `runtime` over the calls `trace` recorded during a second test run | L3 |

With base v1.2.0 or later (ADR-12), `check` also measures comment, docstring and commit-message length (`brevity`), finds tracked files outside every declared category and instructions citing missing paths or IDs (`hygiene`), redundant test cases (`testing` from L2, `runtime` at L3), and from L2 checks that every instruction of `AGENTS.md` names its gate and that the criterion was committed before the code (`process`). With base v1.4.0 or later (ADR-14), `process` also checks that every branch commit that edits an existing capability or contract carries the `Impact:` trailer `graph impact` prints.

`verdict` reports `VERIFIED (Ln)` only when every expected summary is present with zero failures and zero skips, and first prints the debt count and the planned requirements. A header without `Level` is L3: without the `clones` and `runtime` summaries, which the template's `scripts/verify` runs at L3, the verdict is `UNVERIFIED (L3)` (ADR-9). Skipped tests print their blast radius (`[SKIP] …`).

## Configuration

Every key is optional; defaults are the standard grammar of the base. A typo is a configuration error (exit 2), never a silently disabled gate.

```json
{
  "sources": ["src/**/*.py"],
  "tests": ["tests/**/test_*.py"],
  "docs": ["*.md", "docs/**/*.md"],
  "tool": {"path": "tools/instrumentum.pyz", "sha256_12": "0123456789ab", "version": "0.6.0"}
}
```

The full schema, with the meaning of each key, is in [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md). A project's own grammar (for example Spanish field names, verbs and requirement format) is configuration, not code: `grammar.*`, `testing.*` and `debt.*` keys. Moving existing governance scripts to instrumentum: [`docs/MIGRATION.md`](./docs/MIGRATION.md).

## Development of this repository

```
scripts/verify --prepare    # once, with network
scripts/verify              # offline: ends in VERIFIED (L3) or UNVERIFIED (L3); also verifies evals/examples/minimal-l2 and minimal-l3 with the real images
scripts/build               # reproducible instrumentum.pyz (default dist/instrumentum.pyz)
scripts/build --check       # two builds must be byte-identical
```

Summary of [`AGENTS.md`](./AGENTS.md):

- Work on your own branch from `main`; never push, merge into `main` or push tags without the owner's authorization; never force push.
- Criterion first: a requirement in `docs/REQUIREMENTS.md` and a test citing it (`# req: ID`), red before the code. Whoever writes code does not edit `tests/`, `evals/` or the requirements; such commits carry `Oracle-authorized-by: <verifier>`.
- Every public top-level function carries a capability tag (ID from `instrumentum id`).
- `docs/project-graph.jsonl` only changes through `instrumentum graph`.
- A commit that edits an existing capability carries the `Impact:` line of `graph impact`; iterate on the tests of `graph impact --tests`, close with `scripts/verify`.
- Everything that runs code runs in an ephemeral, rootless, offline container.
- Everything is in English, except the Spanish versions `README.es.md` and `templates/README.es.md` (ADR-4).

## Publishing a version

1. On a branch: bump `VERSION` in `instrumentum/__init__.py` (a published version never changes) and update `CHANGELOG.md`.
2. `scripts/build --out instrumentum.pyz`.
3. Add the entry to `releases-manifest.json` with `sha256_12`, `breaking` and `migration_notes`.
4. `scripts/verify` ends in `VERIFIED (L3)`; commit.
5. Merge into `main` (pull request, or fast-forward with the owner's authorization) and check that `git show main:instrumentum.pyz | sha256sum` starts with the new `sha256_12`.
6. Tag that commit of `main`: `git tag -a vX.Y.Z -m "vX.Y.Z sha256:<12 hex>"`; push it only with the owner's explicit authorization.
7. A published tag never moves. A release published by mistake stays, marked `"withdrawn": true` in the manifest (`spec-sync` never offers it).

## High-importance capabilities (rule 4)

- `[fn:1967f5]` evals.orchestrate
- `[fn:24c9b9]` granularity.verify
- `[fn:29bef4]` oracles.verify
- `[fn:2b94ae]` testing-effort.verify
- `[fn:3b8201]` stored.read
- `[fn:41c54f]` effects.verify
- `[fn:4418ec]` record.format
- `[fn:47d792]` spec-copy.verify
- `[fn:4c9864]` stored.persist
- `[fn:4f3ee0]` derived.compute
- `[fn:52fef0]` config.read
- `[fn:54fdb3]` check.orchestrate
- `[fn:58634a]` derived.fetch
- `[fn:5b4580]` tags.verify
- `[fn:5e0a77]` callers.verify
- `[fn:5e89f3]` gates.orchestrate
- `[fn:5f655f]` graph.validate
- `[fn:611cda]` modules.verify
- `[fn:6645b5]` archive.create
- `[fn:6694e0]` build.verify
- `[fn:68eef7]` secrets.search
- `[fn:6cce23]` clutter.verify
- `[fn:7496b9]` neighbors.search
- `[fn:74f970]` documents.verify
- `[fn:7614bf]` flows.verify
- `[fn:776bf2]` debt-ratchet.verify
- `[fn:8a98f8]` graph.orchestrate
- `[fn:8c665b]` node.create
- `[fn:8dcbcc]` edge.create
- `[fn:940a3f]` stored.format
- `[fn:9680c5]` releases.verify
- `[fn:9a848b]` project.read
- `[fn:a04471]` debt.verify
- `[fn:b3774a]` changelog.verify
- `[fn:b5dddf]` verdict.emit
- `[fn:b9c6a7]` secrets.verify
- `[fn:c9dfbf]` bindings.verify
- `[fn:d0e49c]` lint.verify
- `[fn:e0bd8c]` cli.orchestrate
- `[fn:e12f20]` tests.orchestrate
- `[fn:e5766f]` project-derived.compute
- `[fn:e737d8]` conformance.verify
- `[fn:fd94c4]` verify.orchestrate
- `[fn:b76f7e]` example.verify
- `[fn:a03709]` template-verify.orchestrate
- `[fn:2916ad]` clones.verify
- `[fn:7ff8e9]` behaviour.compute
- `[fn:13468e]` calls.fetch
- `[fn:9a57ca]` runtime.verify
- `[fn:e65ab2]` brevity.verify
- `[fn:f3d4d6]` file-categories.verify
- `[fn:5bfb57]` references.verify
- `[fn:b6bdf8]` instructions.verify
- `[fn:053131]` commit-order.verify
- `[fn:5405d1]` redundant-cases.verify
- `[fn:6246c6]` footprints.verify
- `[fn:253fed]` pair-dominance.compute
- `[fn:6c6853]` impact.compute
- `[fn:6cbc24]` changes.list
- `[fn:7de27b]` change-impact.fetch
- `[fn:b0e6e8]` tests.list
- `[fn:acd201]` impact.verify

## License

MIT, see [`LICENSE`](./LICENSE).
