#!/usr/bin/env python3
"""Live hooks (HOOK-LIVE-01): are the guard, the edit check and the stop gate really switched on? (zero deps)

`harness/live_hooks.json` holds the settings; Claude Code only obeys `.claude/settings.json`.
  --check    fail when a live hook is missing there, so a half-installed harness cannot look healthy.
  (default)  add what is missing and keep everything already there. `--project DIR` picks another project.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ".claude/settings.json"
PURPOSE = {
    "PreToolUse": "dangerous commands are not blocked",
    "PostToolUse": "edits are not checked right away",
    "SessionStart": "git hooks stay off in a fresh clone and paused work is not mentioned",
    "Stop": "the agent can say \"done\" without passing the gate",
}


def _scripts(entries: list[dict]) -> set[str]:
    return set(re.findall(r"[\w-]+\.(?:py|mjs)", json.dumps(entries)))


def _missing(ours: dict, theirs: dict) -> dict[str, list[dict]]:
    active = {} if theirs.get("disableAllHooks") else theirs.get("hooks", {})
    found = {
        event: [entry for entry in entries if not _scripts([entry]) <= _scripts(active.get(event, []))]
        for event, entries in ours["hooks"].items()
    }
    return {event: entries for event, entries in found.items() if entries}


def _check(ours: dict, path: Path) -> int:
    try:
        missing = _missing(ours, json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        missing = ours["hooks"]
    except ValueError as exc:
        print(f"FAIL [live-hooks]: [HOOK-LIVE-01] {SETTINGS} is not valid JSON, so no live hook runs: {exc}")
        return 1
    if not missing:
        print("OK [live-hooks]: the guard, the edit check and the stop gate are switched on.")
        return 0
    print(f"FAIL [live-hooks]: [HOOK-LIVE-01] protection is switched off in {SETTINGS}:")
    for event in missing:
        print(f"  - {event}: {PURPOSE.get(event, 'live hook missing')}")
    print("    -> Remediation: run `python3 harness/checks/merge_hooks.py` (Windows: `python`), commit the file, and")
    print("       start a new session. Not allowed to? Do not work around it: ask the owner to run that command.")
    print("       If `disableAllHooks` is set, only the owner may remove it.")
    return 1


def _merge(ours: dict, path: Path) -> int:
    theirs = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    hooks = theirs.setdefault("hooks", {})
    for event, entries in _missing(ours, {"hooks": hooks}).items():
        hooks.setdefault(event, []).extend(entries)
    deny = theirs.setdefault("permissions", {}).setdefault("deny", [])
    deny += [rule for rule in ours["permissions"]["deny"] if rule not in deny]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(theirs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  [merge] live hooks into {SETTINGS}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Switch on, or check, the live hooks.")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--project", type=Path, default=ROOT)
    args = parser.parse_args()
    ours = json.loads((ROOT / "harness/live_hooks.json").read_text(encoding="utf-8"))
    path = args.project / SETTINGS
    return _check(ours, path) if args.check else _merge(ours, path)


if __name__ == "__main__":
    sys.exit(main())
