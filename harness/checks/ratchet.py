#!/usr/bin/env python3
"""Stop-the-bleeding Ratchet baseline runner for legacy repositories (zero dependencies).

Implements @poteto's 2-step legacy cleanup sequence:
  1. Stop the bleeding (`--record`): snapshot existing violations per (checker, file, rule)
     into `.harness/ratchet-baseline.json` so a strict new rule can activate TODAY.
  2. Enforce no-new-debt (`--check`): fail if ANY new violation appears or ANY existing
     file's violation count increases. Print a notice when counts drop so `/weed` can
     ratchet the baseline downward until zero.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

VIOLATION_LINE_RE = re.compile(r"^\s{2}(.+?):(\d+)\s+\[([A-Z0-9:-]+)\]\s+")


def _run_checker(cmd: list[str], cwd: Path) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    return proc.returncode, (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")


def _parse_counts(output: str) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for line in output.splitlines():
        m = VIOLATION_LINE_RE.match(line)
        if m:
            rel_path, _lineno, rule = m.groups()
            norm_path = rel_path.replace("\\", "/")
            counts[f"{norm_path}::{rule}"] += 1
    return dict(sorted(counts.items()))


def _default_commands(roots: list[str] | None, profile: str | None) -> dict[str, list[str]]:
    extra_roots = ["--roots", *roots] if roots else []
    extra_prof = ["--profile", profile] if profile else []
    return {
        "architecture": [sys.executable, "harness/checks/check_architecture.py", *extra_prof, *extra_roots],
        "hygiene": [sys.executable, "harness/checks/check_comments_and_hygiene.py", *extra_prof, *extra_roots],
        "stack": [sys.executable, "harness/checks/check_stack_freshness.py", *extra_roots],
        "test_integrity": [sys.executable, "harness/checks/check_test_integrity.py", *extra_roots],
        "python": [sys.executable, "harness/checks/check_python_invariants.py", *extra_roots],
        "typescript": ["node", "harness/checks/check_ts_invariants.mjs", *extra_roots],
    }


def scan_all(cwd: Path, roots: list[str] | None, profile: str | None) -> dict[str, dict[str, int]]:
    results: dict[str, dict[str, int]] = {}
    for name, cmd in _default_commands(roots, profile).items():
        _rc, out = _run_checker(cmd, cwd)
        parsed = _parse_counts(out)
        if parsed:
            results[name] = parsed
    return results


def compare_against_baseline(
    current: dict[str, dict[str, int]],
    baseline: dict[str, dict[str, int]],
) -> tuple[list[str], list[str]]:
    regressions: list[str] = []
    improvements: list[str] = []

    all_checkers = sorted(set(current) | set(baseline))
    for checker in all_checkers:
        cur_map = current.get(checker, {})
        base_map = baseline.get(checker, {})
        for key in sorted(set(cur_map) | set(base_map)):
            c = cur_map.get(key, 0)
            b = base_map.get(key, 0)
            if c > b:
                regressions.append(f"[{checker}] {key}: {b} -> {c} (+{c - b} new violation(s))")
            elif c < b:
                improvements.append(f"[{checker}] {key}: {b} -> {c} (-{b - c} weed(s) removed)")
    return regressions, improvements


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ratchet baseline enforcement for gradual legacy weeding.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record", action="store_true", help="Record current violation counts into baseline file.")
    mode.add_argument("--check", action="store_true", help="Fail if violations increased above baseline.")
    parser.add_argument(
        "--baseline",
        default=".harness/ratchet-baseline.json",
        help="Path to ratchet baseline JSON file.",
    )
    parser.add_argument("--roots", nargs="*", help="Optional override roots for scanning.")
    parser.add_argument("--profile", choices=["lean", "standard", "strict"], help="Optional override profile.")
    args = parser.parse_args(argv)

    cwd = Path.cwd()
    baseline_path = Path(args.baseline)
    current = scan_all(cwd, args.roots, args.profile)

    if args.record:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        total = sum(sum(v.values()) for v in current.values())
        print(f"OK [ratchet]: recorded baseline ({total} existing violation(s)) to {baseline_path}.")
        return 0

    baseline: dict[str, dict[str, int]] = (
        json.loads(baseline_path.read_text(encoding="utf-8"))
        if baseline_path.is_file()
        else {}
    )
    regressions, improvements = compare_against_baseline(current, baseline)

    if improvements:
        print(f"GREAT [ratchet]: {len(improvements)} entry/entries improved! Run `--record` to lock the lower baseline:")
        for item in improvements:
            print(f"  - {item}")
        print()

    if regressions:
        print(f"FAIL [ratchet]: {len(regressions)} new violation(s) exceed baseline:")
        for item in regressions:
            print(f"  - {item}")
        print("\nFix the newly introduced violations instead of raising the baseline.")
        return 1

    print("OK [ratchet]: 0 new violations above baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
