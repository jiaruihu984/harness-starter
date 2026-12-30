#!/usr/bin/env python3
"""Stop-the-bleeding Ratchet baseline runner for legacy repositories (zero dependencies).

Implements @poteto's 2-step legacy cleanup sequence:
  1. Stop the bleeding (`--record --allow-increase`): snapshot existing violations per (checker, file, rule)
     into `.harness/ratchet-baseline.json` so a strict new rule can activate TODAY.
  2. Enforce no-new-debt (`--check`): fail if ANY new violation appears or ANY existing
     file's violation count increases. Print a notice when counts drop so `/weed` can
     ratchet the baseline downward until zero.

This is the single entry point the git hooks, local-gate, and CI use to run the sensors.
An empty baseline means zero tolerance. Advisory WARN notices are printed but never counted.

`--files` limits a check to those files, as far as each checker is configured to scan them.

Exit codes: 0 = no new debt, 1 = new debt, 2 = a checker crashed (never treated as clean).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from check_test_changes import is_test_path
from gate_state import GitError, is_product, list_files

VIOLATION_LINE_RE = re.compile(r"^\s{2}(.+?):(\d+)\s+\[([A-Z0-9:-]+)\]\s+")
FAIL_BANNER_RE = re.compile(r"^FAIL \[[^\]]+\]: (\d+) violation", re.MULTILINE)
CHECKERS = ("architecture", "hygiene", "stack", "test_integrity", "python", "typescript")
PY_EXTS = {".py"}
TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
UNCHECKED_EXTS = {".vue", ".svelte"}
MANIFESTS = {"package.json", "pyproject.toml", "requirements.txt"}
TEST_ROOTS = ["tests", "src", "web", "frontend", "packages"]


class CheckerCrashError(RuntimeError):
    """A checker did not finish normally, so its violation counts cannot be trusted."""


@dataclass
class CheckerResult:
    notices: str
    details: dict[str, list[str]] = field(default_factory=dict)

    @property
    def counts(self) -> dict[str, int]:
        return {key: len(blocks) for key, blocks in sorted(self.details.items())}


def _run_checker(name: str, cmd: list[str], cwd: Path) -> CheckerResult:
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    except OSError as exc:
        raise CheckerCrashError(f"`{name}` could not start: {exc}") from exc

    crash = f"`{name}` crashed (exit {proc.returncode}):\n{proc.stdout}{proc.stderr}"
    if proc.returncode == 0:
        # Every checker ends with an OK line; silence means it never reached its verdict.
        if not re.search(r"^OK \[", proc.stdout, re.MULTILINE):
            raise CheckerCrashError(crash)
        return CheckerResult(notices=proc.stdout.strip())

    banner = FAIL_BANNER_RE.search(proc.stdout)
    if proc.returncode != 1 or banner is None:
        raise CheckerCrashError(crash)
    details = _parse_violations(proc.stdout[banner.start():])
    if sum(map(len, details.values())) != int(banner.group(1)):
        raise CheckerCrashError(crash)
    return CheckerResult(notices=proc.stdout[: banner.start()].strip(), details=details)


def _parse_violations(output: str) -> dict[str, list[str]]:
    """Group violation text blocks (message + remediation) by `file::rule`."""
    details: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in output.splitlines():
        m = VIOLATION_LINE_RE.match(line)
        if m:
            rel_path, _lineno, rule = m.groups()
            norm_path = rel_path.replace("\\", "/")
            current = details.setdefault(f"{norm_path}::{rule}", [])
            current.append(line)
        elif current and line.strip():
            current[-1] += f"\n{line}"
    return details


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


def scan_all(
    cwd: Path, roots: list[str] | None, profile: str | None, only: list[str] | None = None
) -> dict[str, CheckerResult]:
    return {
        name: _run_checker(name, cmd, cwd)
        for name, cmd in _default_commands(roots, profile).items()
        if not only or name in only
    }


def scan_files(cwd: Path, files: list[str], cfg: dict) -> dict[str, CheckerResult]:
    """Run each checker on just the files its own configuration covers."""

    def covered(section: str, exts: set[str], default_roots: list[str]) -> list[str]:
        part = cfg.get(section, {})
        roots = part.get("roots", default_roots)
        return [
            f for f in files
            if PurePosixPath(f).suffix in exts
            and any(f == r or f.startswith(f"{r.rstrip('/')}/") for r in roots)
            and not any(fnmatch.fnmatch(f"/{f}", pat.replace("**/", "*/")) for pat in part.get("ignore_globs", []))
        ]

    python_files = covered("python", PY_EXTS, ["src", "scripts"])
    scopes = {
        "architecture": covered("architecture", PY_EXTS | TS_EXTS, []),
        "hygiene": covered("hygiene", PY_EXTS | TS_EXTS, []),
        "stack": python_files,
        "test_integrity": [f for f in covered("test_integrity", PY_EXTS | TS_EXTS, TEST_ROOTS) if is_test_path(f)],
        "python": python_files,
        "typescript": covered("typescript", TS_EXTS, []),
    }
    results = {
        name: _run_checker(name, _default_commands(scope, None)[name], cwd)
        for name, scope in scopes.items() if scope
    }
    if any(PurePosixPath(f).name in MANIFESTS for f in files):
        found = _run_checker("stack", _default_commands(None, None)["stack"], cwd)
        found.details = {key: blocks for key, blocks in found.details.items() if key.split("::")[0] in files}
        results["stack"] = found
    return results


def uncovered_files(cwd: Path, cfg: dict) -> list[str]:
    """Product code no pattern checker looks at, so a ban on it would only seem to be active."""
    roots = [r.rstrip("/") + "/" for r in cfg.get("hygiene", {}).get("roots", [])]
    try:
        files = list_files(cwd)
    except GitError:
        return []
    return [
        f for f in files
        if PurePosixPath(f).suffix in PY_EXTS | TS_EXTS | UNCHECKED_EXTS and is_product(f) and not is_test_path(f)
        and not re.search(r"^(scripts|verify|docs|examples)/|\.config\.\w+$", f)
        and (PurePosixPath(f).suffix in UNCHECKED_EXTS or not f.startswith(tuple(roots)))
    ]


def compare_against_baseline(
    current: dict[str, dict[str, int]],
    baseline: dict[str, dict[str, int]],
) -> tuple[list[tuple[str, str, str]], list[str]]:
    regressions: list[tuple[str, str, str]] = []
    improvements: list[str] = []

    all_checkers = sorted(set(current) | set(baseline))
    for checker in all_checkers:
        cur_map = current.get(checker, {})
        base_map = baseline.get(checker, {})
        for key in sorted(set(cur_map) | set(base_map)):
            c = cur_map.get(key, 0)
            b = base_map.get(key, 0)
            if c > b:
                regressions.append((checker, key, f"[{checker}] {key}: {b} -> {c} (+{c - b} new violation(s))"))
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
    parser.add_argument("--files", nargs="+", help="With --check, look only at these repo-relative files.")
    parser.add_argument("--profile", choices=["lean", "standard", "strict"], help="Optional override profile.")
    parser.add_argument("--only", nargs="+", choices=CHECKERS, help="With --check, run just these checkers.")
    parser.add_argument(
        "--allow-increase",
        action="store_true",
        help="Let --record raise the baseline. Only for first adoption on a legacy repo; report the count to the owner.",
    )
    args = parser.parse_args(argv)
    if args.record and args.only:
        parser.error("--record always scans every checker; drop --only.")
    if args.files and (args.record or args.only or args.roots):
        parser.error("--files only works with a plain --check.")

    cwd = Path.cwd()
    baseline_path = Path(args.baseline)
    try:
        if args.files:
            cfg = json.loads(Path("harness/config.json").read_text(encoding="utf-8"))
            results = scan_files(cwd, args.files, cfg)
        else:
            results = scan_all(cwd, args.roots, args.profile, args.only)
    except CheckerCrashError as exc:
        print(f"ERROR [ratchet]: {exc}\nNo verdict is possible until this checker runs cleanly.")
        return 2
    current = {name: result.counts for name, result in results.items() if result.details}

    baseline: dict[str, dict[str, int]] = (
        json.loads(baseline_path.read_text(encoding="utf-8"))
        if baseline_path.is_file()
        else {}
    )
    baseline = {name: counts for name, counts in baseline.items() if name in results}
    if args.files:
        baseline = {
            name: {key: n for key, n in counts.items() if key.split("::")[0] in args.files}
            for name, counts in baseline.items()
        }
    regressions, improvements = compare_against_baseline(current, baseline)

    if args.record:
        if regressions and not args.allow_increase:
            print(f"FAIL [ratchet]: --record would raise the baseline by {len(regressions)} entry/entries:")
            for _checker, _key, summary in regressions:
                print(f"  - {summary}")
            print("\nFix them. Only when first adopting the harness on a legacy repo, add --allow-increase.")
            return 1
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        total = sum(sum(v.values()) for v in current.values())
        print(f"OK [ratchet]: recorded baseline ({total} existing violation(s)) to {baseline_path}.")
        return 0

    for name, result in results.items():
        if result.notices:
            print(result.notices)
        if result.details:
            print(f"[{name}]: {sum(result.counts.values())} violation(s) found, compared against baseline below.")
    print()

    if improvements:
        print(f"GREAT [ratchet]: {len(improvements)} entry/entries improved! Run `--record` to lock the lower baseline:")
        for item in improvements:
            print(f"  - {item}")
        print()

    if not (args.files or args.only or args.roots):
        missed = uncovered_files(cwd, json.loads(Path("harness/config.json").read_text(encoding="utf-8")))
        if missed:
            print(f"WARN [ratchet]: {len(missed)} product code file(s) are NOT checked for banned patterns: {', '.join(missed[:5])}")
            print("  Add their folder to every `roots` list in harness/config.json. `.vue` and `.svelte` files cannot be checked yet.\n")

    if regressions:
        print(f"FAIL [ratchet]: {len(regressions)} new violation(s) exceed baseline:")
        for checker, key, summary in regressions:
            print(f"  - {summary}")
            for block in results[checker].details[key]:
                print(f"  {block}")
        print("\nFix the newly introduced violations instead of raising the baseline.")
        return 1

    print("OK [ratchet]: 0 new violations above baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
