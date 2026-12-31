#!/usr/bin/env python3
"""Live hooks (HOOK-LIVE-01): are the guard, the edit check and the stop gate really switched on? (zero deps)

`harness/live_hooks.json` holds the settings; Claude Code only obeys `.claude/settings.json`.
  --check    fail when a live hook is missing there, so a half-installed harness cannot look healthy.
  (default)  add what is missing and keep everything already there. `--project DIR` picks another project.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ".claude/settings.json"
PURPOSE = {
    "PreToolUse": "dangerous commands are not blocked, or large changes can start without a plan",
    "PostToolUse": "edits are not checked right away",
    "SessionStart": "git hooks stay off in a fresh clone and paused work is not mentioned",
    "UserPromptSubmit": "nothing asks for a plan before coding",
    "Stop": "the agent can say \"done\" without passing the gate",
}


def _scripts(entries: list[dict]) -> set[str]:
    return set(re.findall(r"[\w-]+\.(?:py|mjs)", json.dumps(entries)))


def _covers(entry: dict, ours: dict) -> bool:
    """Whether a configured entry runs our script for every tool we need; an older copy may cover fewer."""
    matcher = entry.get("matcher") or "*"
    tools = set((ours.get("matcher") or "*").split("|"))
    return _scripts([ours]) <= _scripts([entry]) and (matcher == "*" or tools <= set(matcher.split("|")))


def _without(entries: list[dict], ours: dict) -> list[dict]:
    """`entries` minus their outdated copy of our script; the owner's own hooks stay."""
    kept = []
    for entry in entries:
        hooks = [hook for hook in entry.get("hooks") or [] if not _scripts([ours]) & _scripts([hook])]
        if hooks:
            kept.append({**entry, "hooks": hooks})
    return kept


def _read(path: Path) -> dict:
    """Settings as an object; a file that is absent or empty has none. Raises ValueError with a usable reason."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError as exc:
        raise ValueError(f"{path} is not plain JSON (comments are not allowed): {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("hooks") or {}, dict):
        raise ValueError(f"{path} must be a JSON object whose `hooks` is an object")
    for event, entries in (data.get("hooks") or {}).items():
        if entries is not None and not (isinstance(entries, list) and all(isinstance(entry, dict) for entry in entries)):
            raise ValueError(f"{path}: `hooks.{event}` must be a list of objects")
    return data


def _missing(ours: dict, theirs: dict) -> dict[str, list[dict]]:
    active = theirs.get("hooks") or {}
    found = {
        event: [entry for entry in entries if not any(_covers(entry_there, entry) for entry_there in active.get(event) or [])]
        for event, entries in ours["hooks"].items()
    }
    return {event: entries for event, entries in found.items() if entries}


def _switched_off_in(project: Path) -> Path | None:
    """The file whose `disableAllHooks` wins, by precedence: https://code.claude.com/docs/en/settings"""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    for path in (project / ".claude/settings.local.json", project / SETTINGS, home / "settings.json"):
        value = _read(path).get("disableAllHooks")
        if value is not None:
            return path if value else None
    return None


def _check(ours: dict, project: Path) -> int:
    missing = _missing(ours, _read(project / SETTINGS))
    off = _switched_off_in(project)
    if not missing and not off:
        print("OK [live-hooks]: the guard, the edit check and the stop gate are switched on.")
        return 0
    print("FAIL [live-hooks]: [HOOK-LIVE-01] protection is switched off:")
    for event in ours["hooks"] if off else missing:
        print(f"  - {event}: {PURPOSE.get(event, 'live hook missing')}")
    if missing:
        print(f"    -> Remediation: run `python3 harness/checks/merge_hooks.py` (Windows: `python`), commit {SETTINGS},")
        print("       and start a new session. Not allowed to? Do not work around it: ask the owner to run that command.")
    if off:
        print(f"    -> Remediation: `disableAllHooks` is set in {off}. Ask the owner to remove it, then start a new session.")
    return 1


def _merge(ours: dict, project: Path) -> int:
    path = project / SETTINGS
    theirs = _read(path)
    hooks = theirs["hooks"] = theirs.get("hooks") or {}
    for event, entries in _missing(ours, theirs).items():
        for entry in entries:
            hooks[event] = [*_without(hooks.get(event) or [], entry), entry]
    permissions = theirs["permissions"] = theirs.get("permissions") or {}
    deny = permissions.get("deny") or []
    permissions["deny"] = deny + [rule for rule in ours["permissions"]["deny"] if rule not in deny]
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
    try:
        return (_check if args.check else _merge)(ours, args.project)
    except ValueError as exc:
        print(f"FAIL [live-hooks]: [HOOK-LIVE-01] cannot tell whether protection is on: {exc}")
        print("    -> Remediation: make that file valid JSON, then run `python3 harness/checks/merge_hooks.py`.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
