#!/usr/bin/env python3
"""Diff-scoped mechanical discipline & machine-audited Test-Diff Truth Report (zero deps).

Closes the real-world gap where "bug fixes must add tests / never weaken assertions /
keep PRs narrow" existed only as prose. Inspects `git diff` directly so zero-code-reading
owners NEVER have to rely solely on an agent's self-report.

Rules:
  DIFF-TEST-01    Production source changed >= threshold lines without adding a test or assertion.
  DIFF-ASSERT-01  Test file deleted, test function deleted, or net assertions decreased
                  (`removed > added`) — catches silent test weakening / reward hacking.
  DIFF-SIZE-01    Oversized mega-diff (>15 files or >600 lines in standard = WARN;
                  >20 files or >800 lines in strict = FAIL) encouraging narrow PRs.

On a PR (`--base`) both exits are visible to the owner in the PR description:
  DIFF-TEST-01    accepts a `**No New Tests Because**: <reason>` line.
  DIFF-ASSERT-01  is only reported, because TEST-CHEAT-03 already demands a reason for each file.

Local overrides for a commit (must be intentional, and disclosed in the PR):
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

from gate_state import GitError, git, is_product, worktree_tree

CODE_EXTS = (
    ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte",
    ".go", ".rs", ".java", ".kt", ".swift", ".rb", ".php", ".cs",
)
TOOLING_RE = re.compile(r"(^|/)(scripts|verify|docs|examples|migrations|node_modules|dist|build)/|\.config\.\w+$|\.d\.ts$")

ASSERT_RE = re.compile(r"^(?!\s*(?:#|//|\*|/\*|import\b|from\b)).*(?:\bassert\w*\b|\bexpect\w*\s*[(.!]|\braises\s*\(|\.should\b)")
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
    return is_product(norm) and not TOOLING_RE.search(norm)


def _adds_a_check(stats: FileDiffStats) -> bool:
    """A comment or import in a test file proves nothing; test data (golden files) may."""
    if stats.path.endswith(CODE_EXTS):
        return stats.assertions_added + stats.test_defs_added > 0
    return stats.added > 0


def _no_tests_reason() -> str:
    """The owner-visible reason in the PR description, if there is one."""
    body = re.sub(r"<!--.*?(-->|\Z)", "", os.environ.get("PR_BODY", ""), flags=re.DOTALL)
    match = re.search(r"\*\*No New Tests Because\*\*:[ \t]*(.+)", body)
    reason = match.group(1).strip("`* \r") if match else ""
    return reason if len(reason) >= 15 else ""


def _diff_range(cwd: Path, staged: bool, base: str | None) -> list[str] | None:
    """Two trees to compare; None when the repository has no commit to compare with."""
    if base:
        return [git(cwd, "merge-base", base, "HEAD"), "HEAD"]
    try:
        head = git(cwd, "rev-parse", "--verify", "--quiet", "HEAD^{tree}")
    except GitError:
        return None
    return [head, git(cwd, "write-tree") if staged else worktree_tree(cwd)]


def parse_diff(cwd: Path, staged: bool, base: str | None) -> dict[str, FileDiffStats]:
    trees = _diff_range(cwd, staged, base)
    if trees is None:
        return {}
    stats: dict[str, FileDiffStats] = {}
    for line in git(cwd, "diff", "--name-status", "-M", *trees).splitlines():
        parts = line.split("\t")
        stats[parts[-1]] = FileDiffStats(path=parts[-1], status=parts[0][:1], removed_assert_samples=[])
    df_out = git(cwd, "diff", "--no-ext-diff", "--no-color", "-M", "--unified=0", *trees)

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

    try:
        stats = parse_diff(cwd, staged=args.staged, base=args.base)
    except GitError as exc:
        print(f"ERROR [diff-discipline]: cannot read the diff, so no verdict is possible.\n{exc}")
        return 2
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
    if not ack_test_change and not args.base:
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
    if args.base and (reason := _no_tests_reason()):
        print(f"INFO [diff-discipline]: no new tests, reason given to the owner: {reason}")
        skip_no_test = True
    if profile != "lean" and not skip_no_test and prod_changed_lines >= min_prod_lines and not any(map(_adds_a_check, test_files)):
        entry = (
            "DIFF-TEST-01",
            f"Changed {prod_changed_lines} line(s) across {len(prod_files)} production file(s) without adding a test or assertion.",
            "Add a regression/behavior test proving the change works. For a pure refactor covered by existing tests, "
            "commit with `HARNESS_ALLOW_NO_TESTS=1` and write `**No New Tests Because**: <reason>` in the PR.",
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
