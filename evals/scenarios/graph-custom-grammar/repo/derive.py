"""Derived layer of a project with its own grammar (ADR-2): «ID name -> ID» lines in capabilities.txt."""

import json
from pathlib import Path

for line in Path("capabilities.txt").read_text(encoding="utf-8").splitlines():
    capability, _, callee = line.partition(" -> ")
    ident, name = capability.split(" ", 1)
    print(json.dumps({"k": "node", "id": f"fn:{ident}", "type": "capability", "title": name}))
    if callee:
        print(json.dumps({"k": "edge", "from": f"fn:{ident}", "rel": "calls", "to": f"fn:{callee}"}))
