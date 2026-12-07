"""Shell adapter: functions, references, honest effects and `case`-style test files, by text (rules 1, 2, 13; §7)."""

from __future__ import annotations

import re

RE_FUNC = re.compile(r"^(?:function\s+([A-Za-z_][\w-]*)\s*(?:\(\))?|([A-Za-z_][\w-]*)\s*\(\))\s*\{")
RE_WORD = re.compile(r"[A-Za-z_][\w-]*")
RE_HEREDOC = re.compile(r"<<-?\s*'?(\w+)'?\n.*?\n\s*\1\n", re.S)
RE_TABLE = re.compile(r"^\s*done\s*<<-?\s*'?(\w+)'?\s*$")
RE_DECISION = re.compile(r"(?<![\w-])(?:if|elif|for|while|until)(?![\w-])|&&|\|\|")
EFFECT_PATTERNS = (
    ("irreversible", re.compile(r"(?<![-\w])(?:rm|rmi)\b|\bkill\b")),
    ("external", re.compile(r"\bpodman\b|\bdocker\b|\bcurl\b|\bwget\b|\bgpg\b|\bssh\b|/dev/tcp")),
    ("write", re.compile(r"\bmkdir\b|\btouch\b|\bchmod\b|\bmv\b|\bcp\b|\binstall\b|\btee\b"
                         r"|(?<![-=<>&\d])>{1,2}\s*(?!&|/dev/null|=)[\"$\w./]")),
)


def _strip(text: str) -> str:
    """Text without heredocs, quoted strings, parameter expansions and comments, so that words inside them do not count."""
    t = RE_HEREDOC.sub("\n", text + "\n")
    t = re.sub(r'"(?:[^"\\]|\\.)*"', '""', t)
    t = re.sub(r"'[^'\n]*'", "''", t)
    t = re.sub(r"\$\{[^{}\n]*\}", "$V", t)  # `${s//>/x}` is no redirection
    return re.sub(r"(?m)(^|\s)#.*$", "", t)


# [fn:3ff7fa] shell-units.list: lists the functions of a shell file with their line span
#   type: adapter · importance: medium · effects: none · distinct_from: e8282b · verification: tests/test_trace.py · requirement: 67771c,755ab7
def list_shell_units(text: str) -> list[tuple[str, int, int, bool]]:
    """(name, first line, last line, True) for every `name() {` or `function name {`; the body ends at a line starting with `}`."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        m = RE_FUNC.match(line)
        if not m:
            continue
        if line.rstrip().endswith("}") and not line.rstrip().endswith("{"):
            end = i
        else:
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("}")), len(lines) - 1)
        out.append((m.group(1) or m.group(2), i + 1, end + 1, True))
    return out


# [fn:e8282b] shell-names.list: lists the words a shell file uses outside comment lines, with their line
#   type: adapter · importance: medium · effects: none · distinct_from: 3ff7fa · verification: tests/test_flows.py · requirement: 755ab7
def list_shell_names(text: str) -> list[tuple[str, int]]:
    return [(w, i + 1) for i, line in enumerate(text.splitlines()) if not line.lstrip().startswith("#")
            for w in RE_WORD.findall(line)]


# [fn:ad7c8d] shell-effects.compute: computes the highest effect a shell body performs outside comments, strings and heredocs
#   type: adapter · importance: medium · effects: none · distinct_from: a4c1f7 · verification: tests/test_trace.py · requirement: 5e12bf
def compute_shell_effects(body: str) -> str:
    t = _strip(body)
    return next((name for name, rx in EFFECT_PATTERNS if rx.search(t)), "none")


def _complexity(body: list[str]) -> int:
    n = 1
    for line in body:
        if line.lstrip().startswith("#"):
            continue
        t = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)
        t = re.sub(r"\$'(?:[^'\\]|\\.)*'|'[^']*'", "''", t)
        n += len(RE_DECISION.findall(t))
    return n


def _count_asserts(body: list[str], assertion: re.Pattern[str]) -> int:
    return sum(1 for x in body if not x.lstrip().startswith("#") and assertion.search(x))


# [fn:234f83] shell-cases.list: lists the cases of a shell test file with their cited requirements, complexity and data tables
#   type: adapter · importance: medium · effects: none · distinct_from: 1714dc · verification: tests/test_l1.py · requirement: 0ca988,dc5a17
def list_shell_cases(text: str, case: re.Pattern[str] | None, citation: re.Pattern[str],
                     assertion: re.Pattern[str]) -> tuple[list[tuple[str, list[str], int, int, int]], list[int]]:
    """Cases (title, requirement IDs, complexity, line, assertions) and the row count of each table (a heredoc feeding `done <<`).

    A case cites its own requirements or, when it cites none, those of the file header (before the first case). Without a
    case pattern the whole file is one case named after its first line.
    The assertions of a case are its non-comment lines where `assertion` matches.
    """
    lines = text.splitlines()
    starts = [i for i, x in enumerate(lines) if case and case.match(x)] if case else [0] if lines else []
    first = starts[0] if starts else len(lines)
    head = [i for x in lines[:first] if (m := citation.match(x)) for i in re.findall(r"[0-9a-f]{6}", m.group(1))]
    cases = []
    for i, end in zip(starts, [*starts[1:], len(lines)]):
        body = lines[i + 1 : end] if case else lines
        own = [r for x in body if (m := citation.match(x)) for r in re.findall(r"[0-9a-f]{6}", m.group(1))]
        title = case.sub("", lines[i]).strip().strip('"') if case else "(file)"
        cases.append((title, own or head, _complexity(body), i + 1, _count_asserts(body, assertion)))
    tables, i = [], 0
    while i < len(lines):
        m = RE_TABLE.match(lines[i])
        if m:
            j = next((k for k in range(i + 1, len(lines)) if lines[k].strip() == m.group(1)), len(lines))
            tables.append(sum(1 for x in lines[i + 1 : j] if x.strip()))
            i = j
        i += 1
    return cases, tables
