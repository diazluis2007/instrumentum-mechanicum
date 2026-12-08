"""Command line of instrumentum: one order per gate group (docs/ARCHITECTURE.md, «Command-line contract»)."""

from __future__ import annotations

import sys
from pathlib import Path

from instrumentum import VERSION
from instrumentum.config import ConfigError, read_config
from instrumentum.gates.brevity import check_brevity, verify_text_brevity
from instrumentum.gates.debt import apply_debt
from instrumentum.gates.flows import check_callers, check_externals, check_flows
from instrumentum.gates.hygiene import (check_changelog, check_clutter, check_conformance, check_documents, check_flags, check_loose,
                                        check_references, check_tool)
from instrumentum.gates.oracles import check_oracles
from instrumentum.gates.process import check_commit_order, check_impact, check_instructions
from instrumentum.gates.redundancy import check_redundancy
from instrumentum.gates.releases import check_releases
from instrumentum.gates.spec import check_spec
from instrumentum.gates.testing import check_testing
from instrumentum.gates.trace import check_bindings, check_effects, check_granularity, check_tags
from instrumentum.graph import graph_main
from instrumentum.model import Project
from instrumentum.report import Finding, emit_summary
from instrumentum.tools.catalog import compute_catalog
from instrumentum.tools.clones import verify_clones
from instrumentum.tools.dominance import compute_dominance
from instrumentum.tools.evals import run_evals
from instrumentum.tools.ids import create_id
from instrumentum.tools.lint import verify_lint
from instrumentum.tools.runtests import run_tests
from instrumentum.tools.runtime import trace_command, verify_runtime
from instrumentum.tools.secrets import verify_secrets
from instrumentum.tools.specsync import spec_sync
from instrumentum.tools.verdict import emit_verdict

USAGE = ("usage: instrumentum [--repo DIR] ORDER\n  orders: graph SUB…, check, run-tests [--junit F…] [--junit-out F], evals, lint, "
         "secrets, verdict [--expect A,B], brevity --channel pr|report, dominance --trace F [--pair A~B…], clones, trace --out F -- CMD…, runtime --trace F, catalog, id, spec-sync [--check], version")
L1_GATES = ("spec", "testing", "oracles", "hygiene", "releases")
L2_GATES = ("trace", "flows")


class Usage(Exception):
    """Invalid command-line usage (rc 2)."""


def _gate_findings(project: Project, gate: str) -> list[Finding]:
    if gate == "spec":
        return check_spec(project)
    if gate == "testing":
        redundant = project.v120() and project.level() in ("L2", "L3")
        return check_testing(project) + (check_redundancy(project) if redundant else [])
    if gate == "oracles":
        return check_oracles(project)
    if gate == "hygiene":
        return (check_changelog(project) + check_clutter(project) + check_documents(project) + check_conformance(project)
                + check_flags(project) + check_tool(project)
                + (check_loose(project) + check_references(project) if project.v120() else []))
    if gate == "releases":
        return check_releases(project)
    if gate == "brevity":
        return check_brevity(project)
    if gate == "process":
        return check_instructions(project) + check_commit_order(project) + check_impact(project)
    if gate == "trace":
        return check_tags(project) + check_effects(project) + check_granularity(project) + check_bindings(project)
    callers = [] if project.level() == "L3" else check_callers(project)  # at L3 rule 13 is the union judged by `runtime`
    return check_flows(project) + callers + check_externals(project)


# [fn:54fdb3] check.orchestrate: runs every static gate of the declared level, applies the debt list and prints one summary per gate
#   type: governance · importance: high · effects: external · distinct_from: e0bd8c · verification: tests/test_l1.py · requirement: b0224f,6f21a9
def orchestrate_check(project: Project) -> int:
    l2 = project.level() in ("L2", "L3")
    gates = L1_GATES + (L2_GATES if l2 else ()) + ((("brevity",) + (("process",) if l2 else ())) if project.v120() else ())
    by_gate = apply_debt(project, {g: _gate_findings(project, g) for g in gates}, ("no-caller",) if project.level() == "L3" else ())
    print(f"debt: {len(project.debt())} items (rule 11)")
    rc = 0
    for g in gates:
        rc |= emit_summary(g, by_gate[g])
    return rc


def _options(args: list[str], names: tuple[str, ...]) -> dict[str, list[str]]:
    """Each option takes every following argument up to the next option (`--junit A.xml B.xml`, as a glob expands)."""
    out: dict[str, list[str]] = {n: [] for n in names}
    i = 0
    while i < len(args):
        name = args[i]
        if name not in names or i + 1 >= len(args) or args[i + 1] in names:
            raise Usage(f"unexpected argument {name!r}")
        i += 1
        while i < len(args) and args[i] not in names:
            out[name].append(args[i])
            i += 1
    return out


_NO_ARGUMENTS = ("check", "evals", "lint", "secrets", "catalog", "id", "version", "clones")


def _reject_extra(order: str, args: list[str]) -> None:
    """Orders without options take no argument; spec-sync takes only --check, the name the base gives it (rule 23)."""
    extra = args if order in _NO_ARGUMENTS else [a for a in args if a != "--check"] if order == "spec-sync" else []
    if extra:
        raise Usage(f"unexpected argument {extra[0]!r}")


def _trace_arguments(args: list[str]) -> tuple[str, list[str]]:
    """`--out FILE -- COMMAND…`."""
    if len(args) < 4 or args[0] != "--out" or args[2] != "--":
        raise Usage("trace needs --out FILE -- COMMAND …")
    return args[1], args[3:]


def _dispatch(order: str, args: list[str], root: Path) -> int:
    _reject_extra(order, args)
    if order == "version":
        print(f"instrumentum {VERSION}")
        return 0
    if order == "id":
        print(create_id(root))
        return 0
    project = Project(root, read_config(root))
    if order == "check":
        return orchestrate_check(project)
    if order == "run-tests":
        o = _options(args, ("--junit", "--junit-out"))
        return run_tests(project, o["--junit"], (o["--junit-out"] or [""])[-1])
    if order == "evals":
        return run_evals(project, [sys.executable, sys.argv[0]] if sys.argv[0].endswith(".pyz") else [sys.executable, "-m", "instrumentum"])
    if order == "lint":
        return verify_lint(project, sys.stdin.read())
    if order == "secrets":
        return verify_secrets(project, sys.stdin.read())
    if order == "verdict":
        o = _options(args, ("--expect",))
        expect = [x for v in o["--expect"] for x in v.split(",") if x]
        return emit_verdict(project, sys.stdin.read(), expect)
    if order == "trace":
        out, command = _trace_arguments(args)
        return trace_command(project, out, command)
    if order == "runtime":
        o = _options(args, ("--trace",))
        if len(o["--trace"]) != 1:
            raise Usage("runtime needs --trace FILE")
        return verify_runtime(project, o["--trace"][0])
    if order == "clones":
        return verify_clones(project)
    if order == "dominance":
        o = _options(args, ("--trace", "--pair"))
        if len(o["--trace"]) != 1:
            raise Usage("dominance needs --trace FILE (from instrumentum trace)")
        pairs = [tuple(p.split("~", 1)) for p in o["--pair"]]
        if any(len(p) != 2 or ":" not in p[0] or ":" not in p[1] for p in pairs):
            raise Usage("a pair is FILE:CASE~FILE:CASE")
        return compute_dominance(project, o["--trace"][0], pairs)  # type: ignore[arg-type]
    if order == "brevity":
        o = _options(args, ("--channel",))
        if o["--channel"] not in (["pr"], ["report"]):
            raise Usage("brevity needs --channel pr or --channel report")
        return verify_text_brevity(project, o["--channel"][0], sys.stdin.read())
    if order == "catalog":
        print("\n".join(compute_catalog(project)))
        return 0
    if order == "spec-sync":
        rc, lines = spec_sync(project)
        print("\n".join(lines))
        return rc
    raise Usage(f"unknown order {order!r}")


# [fn:e0bd8c] cli.orchestrate: parses the command line, dispatches the order and returns its exit code
#   type: public_surface · importance: high · effects: external · distinct_from: 54fdb3 · verification: tests/test_config.py · requirement: 03438d,b0224f,be7b3e,e62a42
def main(argv: list[str]) -> int:
    args = list(argv)
    root = Path(".")
    try:
        if args[:1] == ["--repo"]:
            if len(args) < 2:
                raise Usage("--repo needs a directory")
            root, args = Path(args[1]), args[2:]
        if not args or args[0] in ("-h", "--help"):
            print(USAGE, file=sys.stderr if not args else sys.stdout)
            return 2 if not args else 0
        if args[0] == "graph":
            try:
                return graph_main((["--repo", str(root)] if root != Path(".") else []) + args[1:])
            except ConfigError as e:
                print(f"instrumentum: config: {e}", file=sys.stderr)
                return 2
        return _dispatch(args[0], args[1:], root.resolve())
    except ConfigError as e:
        print(f"instrumentum: config: {e}", file=sys.stderr)
        return 2
    except Usage as e:
        print(f"instrumentum: {e}\n{USAGE}", file=sys.stderr)
        return 2
