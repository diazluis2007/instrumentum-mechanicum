"""Configuration: `instrumentum.json` over the standard-grammar defaults (docs/ARCHITECTURE.md).

Unknown keys and wrong types are errors, so a typo never silently disables a gate.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

CONFIG_FILE = "instrumentum.json"
CORE_VERBS = ["parse", "validate", "compute", "transform", "format", "create", "read", "list", "search", "update",
              "delete", "persist", "emit", "fetch", "orchestrate", "verify"]

DEFAULTS: dict = {
    "sources": [],
    "docs": ["*.md", "docs/**/*.md"],
    "tests": ["tests/**/test_*.py", "test/**/test-*.sh"],
    "graph": {"stored": "docs/project-graph.jsonl", "derive_command": [], "timeout": 60},
    "documents": {
        "agents": "AGENTS.md", "conformance": "BASE-CONFORMANCE.md",
        "spec": "docs/base-spec/BASE-TECHNICAL-SPECIFICATION.md", "requirements": "docs/REQUIREMENTS.md",
        "architecture": "docs/ARCHITECTURE.md", "changelog": "CHANGELOG.md", "overview": ["README.md"], "required": [],
    },
    "grammar": {
        "fields": {"type": "type", "importance": "importance", "effects": "effects", "distinct_from": "distinct_from",
                   "verification": "verification", "requirement": "requirement"},
        "importance": {"high": "high", "medium": "medium", "low": "low"},
        "effects": {"none": "none", "read": "read", "write": "write", "external": "external", "irreversible": "irreversible"},
        "public_surface": ["public_surface"],
        "verbs": list(CORE_VERBS),
        "verbs_from": None,
        "summary_max": 160,
        "summary_forbid": None,
        "requirements": {"format": "line", "fields": {"method": "method", "status": "status"},
                         "status": {"active": "active", "planned": "planned", "retired": "retired"},
                         "section": None, "columns": None},
        "flows": {"fields": {"trigger": "trigger", "spans": "spans", "output": "output", "verification": "verification",
                             "requirement": "requirement"}},
        "test_citation": "req",
        "flow_citation": None,
    },
    "testing": {"dialect": "python", "runner": "python-unittest", "dir": "tests", "case_pattern": None,
                "assertion": r"(?<![\w-])(assert\w*|check|fail)(?![\w-])",
                "max_cases": 5, "max_ccn": 3, "max_rows": 8, "unit_ms": 500, "integration": [], "integration_ms": 5000,
                "redundancy": 0.85},
    "oracles": {"protected": ["tests/", "evals/"], "requirements": True, "trailer": "Oracle-authorized-by", "main": "main"},
    "changelog": {"state": "**Current state:**", "changes": "**Latest changes:**", "retired": "Retired elements", "forbidden": []},
    "debt": {"format": "section", "section": "## Shrinking debt (rule 11)", "file": None, "kinds": {}},
    "conformance": {"rows": [f"M{i}" for i in range(1, 17)], "states": ["meets", "partial", "pending", "n/a"]},
    "hooks": [],
    "flags": None,
    "releases": None,
    "tool": None,
    "rules": {"effects": {"python": True, "shell": False}, "bindings": "reach", "granularity": "public", "intent_similarity": None,
              "callers": "all", "externals": None},
    "evals": {"scenarios": "evals/scenarios", "invariants": ["evals/invariants.py"], "display": "instrumentum", "timeout": 30,
              "command": None},
    "verify": {"extra_summaries": []},
    "clones": {"threshold": 0.85, "min_tokens": 30, "shingle": 5, "min_statements": 3, "probes": 100, "seed": 20261207,
               "call_ms": 200, "timeout": 60},
    "brevity": {"comment_line": 100, "comment_block": 3, "docstring": 200, "commit_subject": 72, "commit_body": 400,
                "pr": 1500, "report": 800, "paths": None},
    "files": {"categories": {}},
    "process": {"sections": None, "impact_commits": 100},
    "dominance": {"mutants": 30, "timeout": 120, "call_s": 30, "seed": 20261207, "command": None},
}

# Shapes of the keys whose default is null: name → type, or a dict of allowed sub-keys.
_NULLABLE: dict[str, object] = {
    "grammar.verbs_from": {"file": str, "pattern": str},
    "grammar.summary_forbid": str,
    "grammar.requirements.section": str,
    "grammar.requirements.columns": {"count": int, "id": int, "title": int, "method": int, "status": (int, type(None))},
    "grammar.flow_citation": str,
    "testing.case_pattern": str,
    "debt.file": str,
    "flags": {"registry": str, "usage": (str, type(None))},
    "releases": {"manifest": str, "artifact": str, "build": list, "version_file": str, "version_pattern": str},
    "tool": {"path": str, "sha256_12": str, "version": str, "repo": str},
    "rules.intent_similarity": (int, float),
    "rules.externals": {"section": str},
    "evals.command": list,
    "brevity.paths": list,
    "process.sections": list,
    "dominance.command": list,
}
_MAPS = {"debt.kinds"}  # free keys, string values
_LIST_MAPS = {"files.categories"}  # free keys, lists of strings
_CHOICES = {
    "grammar.requirements.format": ("line", "table"), "testing.dialect": ("python", "shell-cases"),
    "testing.runner": ("python-unittest", "junit"), "debt.format": ("section", "tsv"),
    "rules.bindings": ("reach", "mention"), "rules.granularity": ("public", "base"), "rules.callers": ("all", "tagged"),
}


class ConfigError(Exception):
    """Invalid configuration (rc 2)."""


def _type_name(t: object) -> str:
    names = [x.__name__ for x in (t if isinstance(t, tuple) else (t,))]
    return " or ".join("null" if n == "NoneType" else n for n in names)


def _check_shape(path: str, value: object, shape: object) -> None:
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            raise ConfigError(f"{path}: expected an object, got {type(value).__name__}")
        for k, v in value.items():
            if k not in shape:
                raise ConfigError(f"{path}.{k}: unknown key")
            _check_shape(f"{path}.{k}", v, shape[k])
        return
    if isinstance(value, bool) and shape in (int, float, (int, float)):
        raise ConfigError(f"{path}: expected {_type_name(shape)}, got bool")
    if not isinstance(value, shape):  # type: ignore[arg-type]
        raise ConfigError(f"{path}: expected {_type_name(shape)}, got {type(value).__name__}")


def _merge(path: str, base: object, value: object) -> object:
    if path in _NULLABLE:
        if value is not None:
            _check_shape(path, value, _NULLABLE[path])
            if isinstance(value, list) and not all(isinstance(x, str) for x in value):
                raise ConfigError(f"{path}: expected a list of strings")
        return value
    if path in _LIST_MAPS:
        if not isinstance(value, dict) or not all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in value.values()):
            raise ConfigError(f"{path}: expected an object of lists of strings")
        return value
    if path in _MAPS:
        if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
            raise ConfigError(f"{path}: expected an object of strings")
        return value
    if isinstance(base, dict):
        if not isinstance(value, dict):
            raise ConfigError(f"{path}: expected an object, got {type(value).__name__}")
        out = dict(base)
        for k, v in value.items():
            sub = f"{path}.{k}" if path else k
            if k not in base:
                raise ConfigError(f"{sub}: unknown key")
            out[k] = _merge(sub, base[k], v)
        return out
    numeric = isinstance(base, int) and not isinstance(base, bool) and isinstance(value, float)
    if (isinstance(base, bool) != isinstance(value, bool) or not isinstance(value, type(base))) and not numeric:
        raise ConfigError(f"{path}: expected {type(base).__name__}, got {type(value).__name__}")
    if isinstance(base, list) and not all(isinstance(x, (str, int, float)) for x in value):  # type: ignore[union-attr]
        raise ConfigError(f"{path}: expected a list of scalars")
    if path in _CHOICES and value not in _CHOICES[path]:
        raise ConfigError(f"{path}: expected one of {', '.join(_CHOICES[path])}, got {value!r}")
    return value


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ConfigError(f"{path.name}: invalid JSON ({e})") from e


# [fn:52fef0] config.read: reads instrumentum.json over the standard-grammar defaults and rejects unknown keys and wrong types
#   type: config · importance: high · effects: read · distinct_from: 1830e1 · verification: tests/test_config.py · requirement: 03438d
def read_config(root: Path) -> dict:
    path = root / CONFIG_FILE
    if not path.is_file():
        return copy.deepcopy(DEFAULTS)
    return _merge("", copy.deepcopy(DEFAULTS), _read_json(path))  # type: ignore[return-value]


# [fn:1830e1] graph-config.read: gives the graph its keys (stored layer, sources, docs, tests, derive command, timeout) from the project configuration
#   type: config · importance: medium · effects: read · distinct_from: 52fef0 · verification: tests/test_graph.py · requirement: 001843,03438d
def read_graph_config(root: Path) -> dict:
    cfg = read_config(root)
    return {"stored": cfg["graph"]["stored"], "sources": cfg["sources"], "docs": cfg["docs"], "tests": cfg["tests"],
            "derive_command": cfg["graph"]["derive_command"], "timeout": cfg["graph"]["timeout"], "project": cfg}
