#!/usr/bin/env python3
"""Diff-scoped mechanical discipline & machine-audited Test-Diff Truth Report (zero deps).

Closes the real-world gap where "bug fixes must add tests / never weaken assertions /
keep PRs narrow" existed only as prose. Inspects `git diff` directly so zero-code-reading
owners NEVER have to rely solely on an agent's self-report.

Rules:
  DIFF-TEST-01    Production source changed >= threshold lines with 0 test file changes.
  DIFF-ASSERT-01  Test file deleted, test function deleted, or net assertions decreased
                  (`removed > added`) — catches silent test weakening / reward hacking.
  DIFF-SIZE-01    Oversized mega-diff (>15 files or >600 lines in standard = WARN;
                  >20 files or >800 lines in strict = FAIL) encouraging narrow PRs.

Explicit operator overrides (must be intentional):
  HARNESS_ALLOW_NO_TESTS=1   Skip DIFF-TEST-01 for pure config/refactor commits.
  HARNESS_ACK_TEST_CHANGE=1  Acknowledge an intentional test deletion/rewrite after review.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

PROD_PREFIXES = ("src/", "web/src/", "frontend/src/", "packages/", "obsidian-plugin/src/", "app/")
CODE_EXTS = (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs")

ASSERT_RE = re.compile(
    r"^\s*(?:assert\b|self\.assert\w+\s*\(|pytest\.raises\s*\(|expect\s*\(|assert\.\w+\s*\()"
)
TEST_DEF_RE = re.compile(
    r"^\s*(?:async\s+def\s+test_\w+|def\s+test_\w+|(?:it|test)\s*\(\s*['\"`])"
)


@dataclass
class FileDiffStats:
    path: str
    status: str  # A, M, D, R
    added: int = 0
    removed: int = 0
    assertions_added: int = 0
    assertions_removed: int = 0
    test_defs_added: int = 0
    test_defs_removed: int = 0
    removed_assert_samples: list[str] | None = None


def _is_test_file(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    if norm.startswith(("harness/checks/test_templates/", "templates/")):
        return False
    name = Path(norm).name
    parts = norm.split("/")
    return (
        "tests" in parts
        or "__tests__" in parts
        or name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
    )


def _is_prod_code(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    if _is_test_file(norm):
        return False
    if not norm.endswith(CODE_EXTS):
        return False
    if norm.startswith(("harness/", "templates/", "configs/", ".harness/", "scripts/")):
        return False
    return norm.startswith(PROD_PREFIXES) or "/" not in norm


def _git(args: list[str], cwd: Path) -> tuple[int, str]:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    return proc.returncode, proc.stdout or ""


def _resolve_diff_args(cwd: Path, staged: bool, base: str | None) -> list[str]:
    if staged:
        return ["diff", "--cached", "--unified=0", "--no-color"]
    if base:
        return ["diff", f"{base}...HEAD", "--unified=0", "--no-color"]
    # Auto: prefer staged if any, else working tree vs HEAD
    rc, st = _git(["diff", "--cached", "--name-only"], cwd)
    if rc == 0 and st.strip():
        return ["diff", "--cached", "--unified=0", "--no-color"]
    return ["diff", "HEAD", "--unified=0", "--no-color"]


def _resolve_status_args(cwd: Path, staged: bool, base: str | None) -> list[str]:
    if staged:
        return ["diff", "--cached", "--name-status", "--no-color"]
    if base:
        return ["diff", f"{base}...HEAD", "--name-status", "--no-color"]
    rc, st = _git(["diff", "--cached", "--name-only"], cwd)
    if rc == 0 and st.strip():
        return ["diff", "--cached", "--name-status", "--no-color"]
    return ["diff", "HEAD", "--name-status", "--no-color"]


def parse_diff(cwd: Path, staged: bool, base: str | None) -> dict[str, FileDiffStats]:
    rc_st, st_out = _git(_resolve_status_args(cwd, staged, base), cwd)
    if rc_st != 0:
        return {}
    stats: dict[str, FileDiffStats] = {}
    for line in st_out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0][:1]
        path = parts[-1].replace("\\", "/")
        stats[path] = FileDiffStats(path=path, status=status, removed_assert_samples=[])

    rc_df, df_out = _git(_resolve_diff_args(cwd, staged, base), cwd)
    if rc_df != 0:
        return stats

    cur_file: str | None = None
    for line in df_out.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].replace("\\", "/")
            if cur_file not in stats:
                stats[cur_file] = FileDiffStats(path=cur_file, status="M", removed_assert_samples=[])
            continue
        if line.startswith("+++ /dev/null"):
            # Deleted file: keep previous --- a/<path>
            continue
        if line.startswith("--- a/"):
            prev_file = line[6:].replace("\\", "/")
            if prev_file in stats and stats[prev_file].status == "D":
                cur_file = prev_file
            continue
        if cur_file is None or cur_file not in stats:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            code = line[1:]
            st = stats[cur_file]
            st.added += 1
            if _is_test_file(cur_file):
                if ASSERT_RE.match(code):
                    st.assertions_added += 1
                if TEST_DEF_RE.match(code):
                    st.test_defs_added += 1
        elif line.startswith("-") and not line.startswith("---"):
            code = line[1:]
            st = stats[cur_file]
            st.removed += 1
            if _is_test_file(cur_file):
                if ASSERT_RE.match(code):
                    st.assertions_removed += 1
                    if st.removed_assert_samples is not None and len(st.removed_assert_samples) < 5:
                        st.removed_assert_samples.append(code.strip()[:100])
                if TEST_DEF_RE.match(code):
                    st.test_defs_removed += 1
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check git diff discipline and emit machine Test-Diff Audit.")
    parser.add_argument("--config", default="harness/config.json", help="Path to harness config.json")
    parser.add_argument("--staged", action="store_true", help="Inspect staged diff (for pre-commit)")
    parser.add_argument("--base", help="Inspect branch diff against base ref (e.g., main)")
    parser.add_argument("--profile", choices=["lean", "standard", "strict"], help="Override profile")
    parser.add_argument("--repo", help="Override git repository directory")
    parser.add_argument("--allow-no-tests", action="store_true", help="Bypass DIFF-TEST-01 intentionally")
    args = parser.parse_args(argv)

    cwd = Path(args.repo).resolve() if args.repo else Path.cwd()
    cfg_path = cwd / args.config if not Path(args.config).is_absolute() else Path(args.config)
    full_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    profile = args.profile or full_cfg.get("profile", "standard")
    diff_cfg = full_cfg.get("diff_discipline", {})

    stats = parse_diff(cwd, staged=args.staged, base=args.base)
    if not stats:
        print(f"OK [diff-discipline:{profile}]: no tracked diff to audit.")
        return 0

    prod_files = [s for s in stats.values() if _is_prod_code(s.path)]
    test_files = [s for s in stats.values() if _is_test_file(s.path)]
    prod_changed_lines = sum(s.added + s.removed for s in prod_files)
    total_files = len(stats)
    total_lines = sum(s.added + s.removed for s in stats.values())

    errors: list[tuple[str, str, str]] = []
    warns: list[tuple[str, str, str]] = []

    # 1. Machine Test-Diff Truth Report (always printed when tests were touched!)
    if test_files:
        print("INFO [test-diff-audit]: Machine-verified test changes:")
        for tf in sorted(test_files, key=lambda x: x.path):
            print(
                f"  [{tf.status}] {tf.path}: tests +{tf.test_defs_added}/-{tf.test_defs_removed}, "
                f"assertions +{tf.assertions_added}/-{tf.assertions_removed}"
            )

    # 2. DIFF-ASSERT-01: Catch deleted test files, deleted test defs, or weakened assertions
    ack_test_change = os.environ.get("HARNESS_ACK_TEST_CHANGE") == "1"
    if not ack_test_change:
        for tf in test_files:
            if tf.status == "D":
                errors.append((
                    "DIFF-ASSERT-01",
                    f"Deleted test file `{tf.path}` (lost {tf.test_defs_removed} test(s), {tf.assertions_removed} assertion(s)).",
                    "Restore the test file or disclose the deletion to the owner and re-run with `HARNESS_ACK_TEST_CHANGE=1`.",
                ))
            elif tf.test_defs_removed > tf.test_defs_added:
                errors.append((
                    "DIFF-ASSERT-01",
                    f"Test file `{tf.path}` removed more tests than it added (-{tf.test_defs_removed} vs +{tf.test_defs_added}).",
                    "Do not delete failing tests to pass CI. Explain any intentional test removal in the Owner Brief and confirm with `HARNESS_ACK_TEST_CHANGE=1`.",
                ))
            elif tf.assertions_removed > tf.assertions_added:
                samples = "; ".join(tf.removed_assert_samples or [])
                errors.append((
                    "DIFF-ASSERT-01",
                    f"Test file `{tf.path}` removed more assertions than it added (-{tf.assertions_removed} vs +{tf.assertions_added}). Removed: {samples}",
                    "Do not weaken test assertions to make failures disappear. Strengthen tests or review with the owner (`HARNESS_ACK_TEST_CHANGE=1`).",
                ))

    # 3. DIFF-TEST-01: Production code changed without any test changes
    min_prod_lines = int(
        diff_cfg.get("strict_min_prod_lines_for_test", 5)
        if profile == "strict"
        else diff_cfg.get("min_prod_lines_for_test", 20)
    )
    skip_no_test = args.allow_no_tests or os.environ.get("HARNESS_ALLOW_NO_TESTS") == "1"
    if profile != "lean" and not skip_no_test and prod_changed_lines >= min_prod_lines and len(test_files) == 0:
        entry = (
            "DIFF-TEST-01",
            f"Changed {prod_changed_lines} line(s) across {len(prod_files)} production file(s) with 0 test file changes.",
            "Add or update a regression/behavior test proving the change works (or pass `--allow-no-tests` / `HARNESS_ALLOW_NO_TESTS=1` for pure non-behavioral refactors).",
        )
        errors.append(entry)

    # 4. DIFF-SIZE-01: Narrow PR size guardrail
    max_files = int(diff_cfg.get("strict_max_files", 20) if profile == "strict" else diff_cfg.get("warn_max_files", 15))
    max_lines = int(diff_cfg.get("strict_max_lines", 800) if profile == "strict" else diff_cfg.get("warn_max_lines", 600))
    if profile != "lean" and (total_files > max_files or total_lines > max_lines):
        entry = (
            "DIFF-SIZE-01",
            f"Large diff ({total_files} files, {total_lines} changed lines; limit {max_files} files / {max_lines} lines) risks whack-a-mole regressions.",
            "Split into narrow PRs (1 bug class or vertical slice per PR) with fast targeted verification.",
        )
        if profile == "strict":
            errors.append(entry)
        else:
            warns.append(entry)

    if warns:
        print(f"WARN [diff-discipline:{profile}]: {len(warns)} advisory notice(s):")
        for rule, msg, rem in warns:
            print(f"  [{rule}] {msg}")
            print(f"    -> Suggestion: {rem}")

    if errors:
        print(f"FAIL [diff-discipline:{profile}]: {len(errors)} violation(s):")
        for rule, msg, rem in errors:
            print(f"  [{rule}] {msg}")
            print(f"    -> Remediation: {rem}")
        return 1

    print(
        f"OK [diff-discipline:{profile}]: {len(prod_files)} prod file(s) ({prod_changed_lines} lines), "
        f"{len(test_files)} test file(s), 0 errors, {len(warns)} warning(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
