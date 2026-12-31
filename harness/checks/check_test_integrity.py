#!/usr/bin/env python3
"""Test-integrity & anti-reward-hacking guard (zero third-party dependencies).

Designed for owners who review Proof, Not Code: mechanically catches agents
trying to "fix" failing tests by skipping, disabling, or neutering test suites.

Rules:
  TEST-CHEAT-01  Unlinked skipped/disabled tests (`@pytest.mark.skip`, `pytest.skip`,
                 `@unittest.skip`, `it.skip`, `test.skip`, `describe.skip`, `xit`, `xdescribe`)
                 without a tracked issue/RFC link (`#123` / URL / `ABC-123`).
  TEST-CHEAT-02  Empty / assertion-free `assert True` / `expect(true).toBe(true)` tautology tests.

Audited escape hatch:
  # harness-allow: TEST-CHEAT-01 until:YYYY-MM-DD -- <concrete reason>
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
from dataclasses import dataclass
from pathlib import Path

from gate_state import files_under

PY_EXTS = {".py"}
TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}

ISSUE_LINK_RE = re.compile(r"(?:#\d+|https?://\S+|[A-Z]{2,10}-\d+)")
ALLOW_RE = re.compile(
    r"(?:#|//)\s*harness-allow:\s*([A-Z0-9-]+)(?:\s+until:(\d{4}-\d{2}-\d{2}))?(?:\s+--\s+(.+))?$"
)

PY_SKIP_RE = re.compile(
    r"(?:@pytest\.mark\.skip(?:if)?\b|pytest\.skip\s*\(|@unittest\.skip(?:If|Unless)?\b|self\.skipTest\s*\()"
)
TS_SKIP_RE = re.compile(
    r"(?:\b(?:it|test|describe)\.skip\s*\(|\bx(?:it|test|describe)\s*\()"
)
TAUTOLOGY_RE = re.compile(
    r"(?:^\s*assert\s+True\s*(?:#.*)?$|\bexpect\s*\(\s*true\s*\)\s*\.toBe\s*\(\s*true\s*\))"
)


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    rule: str
    message: str
    remediation: str


def _norm(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _matches_any(rel: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or rel.endswith(pat) or f"/{pat}" in f"/{rel}":
            return True
    return False


def _is_test_file(rel: str) -> bool:
    name = Path(rel).name
    parts = rel.split("/")
    return (
        "tests" in parts
        or "__tests__" in parts
        or name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
    )


def _has_allow(lines: list[str], lineno: int, rule: str) -> bool:
    if 1 <= lineno <= len(lines):
        m = ALLOW_RE.search(lines[lineno - 1])
        if m and m.group(1) == rule and len((m.group(3) or "").strip()) >= 5:
            return True
    return False


def check_file(path: Path, rel: str) -> list[Violation]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    is_py = path.suffix in PY_EXTS
    violations: list[Violation] = []

    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if is_py and stripped.startswith("#"):
            continue
        if not is_py and (stripped.startswith("//") or stripped.startswith("*")):
            continue

        skip_hit = PY_SKIP_RE.search(line) if is_py else TS_SKIP_RE.search(line)
        if skip_hit and not ISSUE_LINK_RE.search(line) and not _has_allow(lines, idx, "TEST-CHEAT-01"):
            # Also allow an issue link on the immediately preceding comment line
            prev = lines[idx - 2] if idx >= 2 else ""
            if not ISSUE_LINK_RE.search(prev):
                violations.append(
                    Violation(
                        rel,
                        idx,
                        "TEST-CHEAT-01",
                        f"Unlinked skipped/disabled test detected: `{stripped[:80]}`.",
                        "Fix the underlying code instead of skipping tests. If genuinely blocked externally, link a tracked issue (`#123` / URL) or explain in the PR Test Integrity Audit.",
                    )
                )

        if TAUTOLOGY_RE.search(line) and not _has_allow(lines, idx, "TEST-CHEAT-02"):
            violations.append(
                Violation(
                    rel,
                    idx,
                    "TEST-CHEAT-02",
                    f"Tautological assertion (`{stripped[:60]}`) passes unconditionally without testing behavior.",
                    "Replace with a real behavior assertion that fails when the feature breaks.",
                )
            )

    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Detect skipped/disabled/tautological test cheating.")
    parser.add_argument("--config", default="harness/config.json", help="Path to harness config.json")
    parser.add_argument("--roots", nargs="*", help="Override scan roots")
    args = parser.parse_args(argv)

    repo_root = Path.cwd()
    cfg_path = Path(args.config)
    full_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    ti_cfg = full_cfg.get("test_integrity", {})

    roots = args.roots if args.roots is not None else ti_cfg.get("roots", ["tests", "src", "web", "frontend", "packages"])
    ignore = ti_cfg.get(
        "ignore_globs",
        ["**/node_modules/**", "**/.venv/**", "**/__pycache__/**", "**/dist/**", "**/build/**", "**/.git/**", "harness/checks/test_templates/**"],
    )

    files: list[Path] = []
    for r in roots:
        p = Path(r)
        if not p.exists():
            continue
        if p.is_file() and p.suffix in (PY_EXTS | TS_EXTS):
            files.append(p)
        elif p.is_dir():
            for f in files_under(p):
                if f.suffix in (PY_EXTS | TS_EXTS):
                    rel = _norm(f, repo_root)
                    if not _matches_any(rel, ignore) and _is_test_file(rel):
                        files.append(f)

    all_violations: list[Violation] = []
    for f in files:
        all_violations.extend(check_file(f, _norm(f, repo_root)))

    if all_violations:
        print(f"FAIL [test-integrity]: {len(all_violations)} violation(s) across {len(files)} test file(s):\n")
        for v in all_violations:
            print(f"  {v.path}:{v.line} [{v.rule}] {v.message}")
            print(f"    -> Remediation: {v.remediation}\n")
        return 1

    print(f"OK [test-integrity]: 0 skipped/tautological test cheats ({len(files)} test file(s) scanned).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
