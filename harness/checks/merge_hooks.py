#!/usr/bin/env python3
"""Add this harness's live hooks to an existing Claude Code settings file, keeping everything already there.

Usage: merge_hooks.py <harness settings.json> <project settings.json>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def _scripts(entries: list[dict]) -> set[str]:
    return set(re.findall(r"[\w-]+\.(?:py|mjs)", json.dumps(entries)))


def main() -> int:
    source, target = (Path(arg) for arg in sys.argv[1:3])
    ours = json.loads(source.read_text(encoding="utf-8"))
    theirs = json.loads(target.read_text(encoding="utf-8"))
    hooks = theirs.setdefault("hooks", {})
    for event, entries in ours["hooks"].items():
        present = hooks.setdefault(event, [])
        present += [entry for entry in entries if not _scripts([entry]) <= _scripts(present)]
    deny = theirs.setdefault("permissions", {}).setdefault("deny", [])
    deny += [rule for rule in ours.get("permissions", {}).get("deny", []) if rule not in deny]
    target.write_text(json.dumps(theirs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  [merge] live hooks into {target.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
