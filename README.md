# instrumentum-mechanicum

🌐 **English** · [Español](./README.es.md)

## Purpose

`instrumentum` is the single toolset of [lex-mechanicum](https://github.com/diazluis2007/lex-mechanicum). It gives a project the gates of its level without governance code. The project does not write its own scripts for traceability, graph, test budgets or verdict.

These items give the gates:

- One artifact: `instrumentum.pyz`.
- One configuration file: `instrumentum.json`.
- The files of `templates/`.

The gates are:

- The gates of level **L1** and level **L2**.
- The gates of level **L3**, for Python only. Clones are available since v0.3.0. The runtime audit is available since v0.4.0.
- The gates of base v1.2.0, since v0.5.0.

The tool uses Python 3.11 or later and only the standard library. instrumentum does not install or run third-party tools (ruff, shellcheck, gitleaks, …). `scripts/verify` runs these tools in pinned containers and sends their output to instrumentum.

This repository uses ASD-STE100 Simplified Technical English for its text. The only exception is `README.es.md`, the Spanish version of this file (ADR-4).

## Quick start (adopting a project)

For the full procedure, read [`templates/README.md`](./templates/README.md).

1. Copy `instrumentum.pyz` from a release tag to `tools/instrumentum.pyz`. Use `curl -fsSL https://raw.githubusercontent.com/diazluis2007/instrumentum-mechanicum/vX.Y.Z/instrumentum.pyz -o tools/instrumentum.pyz`.
   - Its `sha256sum` must start with the `sha256_12` of that version in `releases-manifest.json`. The tag message also shows this value.
   - Do not edit the file.
2. Write `instrumentum.json` at the root. Start from `templates/instrumentum.json`.
   - In `hooks`, write the functions that only code outside the project calls. Examples are the public API of a library and entry points.
   - An unknown key is an error.
   - To pin the tool, use the `tool` key. This key is optional.
3. Copy the templates: `AGENTS.md`, `BASE-CONFORMANCE.md`, `scripts/verify` and `tools/Containerfile.verify`. Put a copy of the base specification in `docs/base-spec/`.
4. Write `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `CHANGELOG.md` and `README.md`.
   - Tests cite requirements with `# req: ID`.
   - Shell test suites write JUnit XML with `templates/test/junit.sh`.
5. Seed the graph (L2) with `python3 tools/instrumentum.pyz graph add-node …` and `graph add-edge …`.
6. Run `scripts/verify --prepare` one time, with network. Then run `scripts/verify` offline. The last line is `VERIFIED (Ln)` or `UNVERIFIED (Ln)`.

The project must be a git repository and its main branch must be `main` (`git init -b main`). If the main branch has a different name, write it in `oracles.main`. Add `.tmp/` to `.gitignore`. Write existing violations in the debt section of `BASE-CONFORMANCE.md`. This list can only become shorter.

## Orders

```
instrumentum [--repo DIR] ORDER [ARGS]
python3 instrumentum.pyz [--repo DIR] ORDER
python3 -m instrumentum [--repo DIR] ORDER
```

| Order | Behaviour |
|---|---|
| `graph SUB …` | Operations on the project graph (§4.4): `fmt [--check]`, `add-node`, `add-edge`, `remove`, `derive [--out F]`, `check`, `summary`, `neighbors`, `impact [--tests] [--commit REV]`. `impact` shows the dependents of the staged change or of REV, and its `Impact:` trailer (rule 27). With `--tests`, it shows the test files for the iteration (§7.8). |
| `check` | Runs each static gate of the declared level. Prints the debt count and one summary for each gate. |
| `run-tests [--junit F …] [--junit-out F]` | Gives the test result from JUnit XML. If you do not give `--junit`, the built-in runner makes the XML. |
| `evals` | Runs the golden scenarios and the invariants. |
| `lint` | Reads linter output (ruff, shellcheck) on stdin. It does not count `ERA001` on a line with a `# req:` citation or a flow citation (ADR-8). |
| `secrets` | Reads a gitleaks JSON report on stdin. |
| `verdict [--expect A,B,…]` | Reads summaries on stdin and writes `VERIFIED (Ln)` or `UNVERIFIED (Ln)`. |
| `catalog` | Writes the capability catalog and the traceability matrix (Markdown). |
| `id` | Writes a new random 6-hex ID. The repository does not contain this ID. |
| `spec-sync [--check]` | Uses the network to find newer releases of the base and of instrumentum. It does not write. The base uses the name `--check`. |
| `clones` | L3: Finds structural clones (rule 5b) and behavioural clones (rule 5c). Rule 5c probes pure annotated Python functions with seeded inputs. The pairs of `## Allowed clones (rule 5)` are not findings. |
| `trace --out F -- CMD…` | L3: Runs CMD (a Python test run) with a profiler. For each test case, the profiler records the calls into the Python functions of the project. It also records calls from subprocesses. |
| `runtime --trace F` | L3: Rule 13 adds the observed callers to the static callers. Rule 14: flow tests do not mock a project module. Rule 15: each declared span is observed and the flow makes no undeclared call with effects. |
| `brevity --channel pr\|report` | Reads a PR description or the final report of an agent on stdin. It measures the length outside fenced blocks (§7.7, base v1.2.0). It is for CI or the agent harness. The verdict does not use it. |
| `dominance --trace F [--pair A~B …]` | On demand: decides each disputed test pair (§10.2). It mutates only the lines that the two cases ran. It has a mutant limit and a time budget. It never mutates the full package. |
| `version` | Writes `instrumentum X.Y.Z`. |

Exit codes:

- `0`: success.
- `1`: the tool found failures. For `spec-sync`, `1` shows that new releases are available.
- `2`: incorrect usage, incorrect configuration or input that the tool cannot read. An argument that the order does not define is incorrect usage.

Output lines:

- Failure line (stderr): `[FAIL] [rule R] OBJECT: expected E; observed O; action: A`.
- Summary line (stdout), one for each gate: `== SUMMARY NAME: N OK, N FAIL, N SKIP ==`.
- Usage error (stderr): `instrumentum: MESSAGE`.

### Summaries and levels

Line 1 of `AGENTS.md` declares the level (`Level: Ln`). `check` runs only the gates of the declared level.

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
| `runtime` | `runtime`, on the calls that `trace` recorded in a second test run | L3 |

With base v1.2.0 or later (ADR-12), `check` also does these checks:

- `brevity`: It measures the length of comments, docstrings and commit messages.
- `hygiene`: It finds tracked files outside all declared categories. It also finds instructions that cite missing paths or IDs.
- `testing` (from L2) and `runtime` (L3): They find redundant test cases.
- `process` (from L2): Each instruction of `AGENTS.md` must name its gate. The criterion must have a commit before the code.

With base v1.4.0 or later (ADR-14), `process` also does a check of each branch commit that edits an existing capability or contract. The commit must have the `Impact:` trailer that `graph impact` writes.

`verdict` writes `VERIFIED (Ln)` only if each expected summary is present with zero failures and zero skips. Before the verdict, it writes the debt count and the planned requirements. A header without `Level` is L3. At L3, the `scripts/verify` template runs `clones` and `runtime`. Without these two summaries, the verdict is `UNVERIFIED (L3)` (ADR-9). For each skipped test, the tool writes its blast radius (`[SKIP] …`).

## Configuration

All keys are optional. The defaults are the standard grammar of the base. A typing error in a key is a configuration error (exit 2). It never disables a gate silently.

```json
{
  "sources": ["src/**/*.py"],
  "tests": ["tests/**/test_*.py"],
  "docs": ["*.md", "docs/**/*.md"],
  "tool": {"path": "tools/instrumentum.pyz", "sha256_12": "0123456789ab", "version": "0.6.0"}
}
```

[`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) contains the full schema and the meaning of each key. The grammar of a project is configuration, not code. Examples are Spanish field names, verbs and the requirement format. Use the `grammar.*`, `testing.*` and `debt.*` keys. To move existing governance scripts to instrumentum, read [`docs/MIGRATION.md`](./docs/MIGRATION.md).

## Development of this repository

```
scripts/verify --prepare    # one time, with network
scripts/verify              # offline: VERIFIED (L3) or UNVERIFIED (L3); it also verifies both examples
scripts/build               # reproducible instrumentum.pyz (default dist/instrumentum.pyz)
scripts/build --check       # two builds must be byte-identical
```

`scripts/verify` also verifies `evals/examples/minimal-l2` and `evals/examples/minimal-l3` with the real images.

Summary of [`AGENTS.md`](./AGENTS.md):

- Work on your own branch from `main`. Do not push, merge into `main` or push tags without the authorization of the owner. Never force push.
- Write the criterion first. Write a requirement in `docs/REQUIREMENTS.md` and a test that cites it (`# req: ID`). The test must fail before you write the code.
- The writer of the code does not edit `tests/`, `evals/` or the requirements. A commit that changes them must have `Oracle-authorized-by: <verifier>`.
- Each public top-level function has a capability tag. Get its ID from `instrumentum id`.
- Change `docs/project-graph.jsonl` only with `instrumentum graph`.
- A commit that edits an existing capability must have the `Impact:` line of `graph impact`. During the work, run the tests of `graph impact --tests`. At the end, run `scripts/verify`.
- Run all code in an ephemeral, rootless, offline container.
- All text uses ASD-STE100 Simplified Technical English. The only exception is `README.es.md`, the Spanish version of this file (ADR-4).

## Publishing a version

1. On a branch, increase `VERSION` in `instrumentum/__init__.py` and update `CHANGELOG.md`. A published version never changes.
2. Run `scripts/build --out instrumentum.pyz`.
3. Add the entry to `releases-manifest.json` with `sha256_12`, `breaking` and `migration_notes`.
4. Make sure that `scripts/verify` writes `VERIFIED (L3)`. Then commit.
5. Merge into `main` with a pull request, or with a fast-forward if the owner gives authorization. Make sure that `git show main:instrumentum.pyz | sha256sum` starts with the new `sha256_12`.
6. Tag that commit of `main` with `git tag -a vX.Y.Z -m "vX.Y.Z sha256:<12 hex>"`. Push the tag only with the explicit authorization of the owner.
7. A published tag never moves. If you publish a release by mistake, keep it and mark it `"withdrawn": true` in the manifest. `spec-sync` never shows a withdrawn release.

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

The license is MIT. Refer to [`LICENSE`](./LICENSE).
