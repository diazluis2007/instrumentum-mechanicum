"""id: a random 6-hex ID that appears nowhere in the repository."""

from __future__ import annotations

import os
import re
from pathlib import Path
from secrets import token_hex

_WORD = re.compile(r"\b[0-9a-f]{6}\b")
_MAX_BYTES = 2_000_000


def _words_of(path: Path) -> set[str]:
    """6-hex words of one file, ignoring undecodable bytes; unreadable or oversized files give none."""
    try:
        if path.stat().st_size > _MAX_BYTES:
            return set()
        return set(_WORD.findall(path.read_text(encoding="utf-8", errors="ignore")))
    except OSError:
        return set()


# [fn:39b13d] id.create: creates a random 6-hex lowercase ID that is not a word of any file of the repository outside .git
#   type: governance · importance: low · effects: read · distinct_from: - · verification: tests/test_tools.py · requirement: 7a6fa3
def create_id(root: Path) -> str:
    used: set[str] = set()
    for here, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in files:
            used |= _words_of(Path(here) / name)
    candidate = token_hex(3)
    while candidate in used:
        candidate = token_hex(3)
    return candidate
