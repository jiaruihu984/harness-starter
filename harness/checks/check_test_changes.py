#!/usr/bin/env python3
"""Test-change audit (TEST-CHEAT-03): existing tests cannot change silently (zero dependencies).

Compares the branch with its base and lists every existing test file that lost or changed lines,
plus new skip/only markers and test-runner settings. It does not judge intent. It demands that the
PR's **Test Integrity Audit** section names each file (and each removed test) with a reason, so an
owner who never opens the diff still sees it. Adding tests or moving a file unchanged needs nothing.

Exit codes: 0 = nothing to disclose or all disclosed, 1 = undisclosed, 2 = cannot compare.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import PurePosixPath

TEST_DIRS = {"tests", "test", "__tests__", "__snapshots__", "spec", "e2e"}
TEST_NAME_RE = re.compile(
    r"^(test_.*|conftest\.py|.*selftest.*|.*_test\.\w+|.*Tests?\.(java|kt|cs|swift)|.*\.(test|spec)\.\w+|.*\.snap"
    r"|pytest\.ini|tox\.ini|(vitest|jest|playwright|cypress)\.config\.\w+)$"
)
TEST_CASE_RE = re.compile(
    r"""^\s*(?:async\s+)?def\s+(test\w*)|\b(?:it|test)(?:\.\w+)*\s*\(\s*(["'`])(.+?)\2""", re.MULTILINE
)
MARKER_RE = re.compile(
    r"pytest\.mark\.(?:skipif|skip|xfail)|pytest\.(?:skip|xfail)\b|unittest\.(?:skip\w*|expectedFailure)|skipTest"
    r"|\b(?:it|test|describe)\.(?:skipIf|skip|only|todo|fails|fixme)\b|\b(?:xit|xtest|xdescribe|fit|fdescribe)\s*\("
)
MIN_REASON_CHARS = 10
MAX_LINES_SHOWN = 5


class CompareError(RuntimeError):
    """Git could not produce the comparison, so nothing can be concluded."""


@dataclass
class Change:
    path: str
    summary: str
    removed_tests: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)


def _git(*args: str) -> str:
    proc = subprocess.run(["git", *args], capture_output=True, check=False)
    if proc.returncode != 0:
        raise CompareError(f"git {' '.join(args)}: {proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout.decode("utf-8", "replace")


def is_test_path(path: str) -> bool:
    pure = PurePosixPath(path)
    return bool(TEST_DIRS & set(pure.parts[:-1])) or TEST_NAME_RE.match(pure.name) is not None


def _test_names(source: str) -> Counter[str]:
    return Counter(m.group(1) or m.group(3) for m in TEST_CASE_RE.finditer(source))


def _removed_lines(base: str, head: str, old: str, new: str) -> list[str]:
    diff = _git("diff", "--no-ext-diff", "--no-color", "-w", "--ignore-blank-lines", "-U0", f"{base}:{old}", f"{head}:{new}")
    body = diff.split("\n@@", 1)
    if len(body) == 1:
        return [f"(binary) {old}"] if diff.strip() else []
    return [line[1:].strip() for line in body[1].splitlines() if line.startswith("-") and line[1:].strip()]


def _runner_settings(path: str, source: str) -> object:
    """Return only the part of a manifest that decides which tests run."""
    try:
        if path.endswith("package.json"):
            data = json.loads(source)
            scripts = {k: v for k, v in data.get("scripts", {}).items() if "test" in k}
            return [scripts, data.get("jest"), data.get("vitest")]
        return tomllib.loads(source).get("tool", {}).get("pytest")
    except (ValueError, AttributeError):
        return source


def _compare_file(base: str, head: str, old: str, new: str) -> Change | None:
    before, after = _git("show", f"{base}:{old}"), _git("show", f"{head}:{new}")
    removed_lines = _removed_lines(base, head, old, new)
    removed_tests = sorted((_test_names(before) - _test_names(after)).elements())
    markers = Counter(MARKER_RE.findall(after)) - Counter(MARKER_RE.findall(before))
    if not removed_lines and not removed_tests and not markers:
        return None
    facts = [f"{len(removed_lines)} existing line(s) changed or removed"]
    if removed_tests:
        facts.append(f"{len(removed_tests)} test(s) removed or renamed")
    if markers:
        facts.append(f"now disables or narrows tests with {', '.join(sorted(markers))}")
    # Assertions first: they are what an owner most needs to see.
    evidence = sorted(removed_lines, key=lambda line: not re.search(r"\b(assert|expect|raises)", line))
    return Change(old, "; ".join(facts), removed_tests, evidence[:MAX_LINES_SHOWN])


def find_changes(base_ref: str, head: str) -> list[Change]:
    base = _git("merge-base", base_ref, head).strip()
    fields = _git("diff", "--name-status", "-M", "-z", base, head).split("\0")
    changes: list[Change] = []
    i = 0
    while i < len(fields) - 1:
        status, old = fields[i], fields[i + 1]
        renamed = status[0] in "RC"
        new = fields[i + 2] if renamed else old
        i += 3 if renamed else 2
        if status[0] in "AC":
            continue
        if PurePosixPath(old).name in {"package.json", "pyproject.toml"}:
            before = _runner_settings(old, _git("show", f"{base}:{old}"))
            after = None if status[0] == "D" else _runner_settings(new, _git("show", f"{head}:{new}"))
            if before not in (None, [{}, None, None]) and before != after:
                changes.append(Change(old, "settings that decide which tests run have changed"))
        elif is_test_path(old):
            if status[0] == "D" or not is_test_path(new):
                count = sum(_test_names(_git("show", f"{base}:{old}")).values())
                where = "" if status[0] == "D" else f" (now `{new}`, which test runners will not find)"
                changes.append(Change(old, f"test file deleted{where}, with {count} test(s) inside"))
            elif change := _compare_file(base, head, old, new):
                changes.append(change)
    return changes


def _audit_section(body: str) -> list[str]:
    """Lines of the PR's Test Integrity Audit: up to the next heading or top-level bold bullet."""
    visible = re.sub(r"<!--.*?(-->|\Z)", "", body.replace("\r\n", "\n"), flags=re.DOTALL)
    lines = visible.splitlines()
    start = next((n for n, line in enumerate(lines) if "Test Integrity Audit" in line), None)
    if start is None:
        return []
    section = [lines[start]]
    for line in lines[start + 1 :]:
        if re.match(r"#|[-*] \*\*", line):
            break
        section.append(line)
    return section


def _mentions(line: str, name: str) -> bool:
    return re.search(rf"(?<![\w./-]){re.escape(name)}(?![\w/-]|\.\w)", line) is not None


def missing_disclosure(change: Change, section: list[str]) -> str | None:
    lines = [line for line in section if _mentions(line, change.path)]
    if not lines:
        return "not mentioned in the Test Integrity Audit"
    reasons = (re.sub(r"<[^>]*>|[`*]", "", line.replace(change.path, "")) for line in lines)
    if not any(len(re.sub(r"[\W_]", "", reason)) >= MIN_REASON_CHARS for reason in reasons):
        return "mentioned without a reason"
    unnamed = [name for name in dict.fromkeys(change.removed_tests) if not any(_mentions(line, name) for line in section)]
    return f"does not name the removed test(s): {', '.join(unnamed)}" if unnamed else None


def _print_change(change: Change) -> None:
    print(f"  {change.path} [TEST-CHEAT-03] {change.summary}")
    for name in change.removed_tests:
        print(f"      test gone: {name}")
    for line in change.evidence:
        print(f"      was: {line[:140]}")


def _paste_line(change: Change) -> str:
    names = ", ".join(f"`{name}`" for name in dict.fromkeys(change.removed_tests))
    return f"  - `{change.path}`: {f'removed {names}; ' if names else ''}<why this change is right>"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Require disclosure of every change to an existing test.")
    parser.add_argument("--base", required=True, help="Branch or commit this work will merge into")
    parser.add_argument("--head", default="HEAD")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--require-disclosure", action="store_true", help="Check the PR description in $PR_BODY.")
    mode.add_argument("--warn-only", action="store_true", help="List changes to disclose later; never blocks.")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    try:
        changes = find_changes(args.base, args.head)
    except CompareError as exc:
        print(f"ERROR [test-changes]: cannot compare with the base, so no verdict is possible.\n{exc}")
        return 2
    if not changes:
        print("OK [test-changes]: no existing test was changed, removed, or disabled.")
        return 0

    if args.warn_only:
        print(f"WARN [test-changes]: {len(changes)} existing test file(s) changed. Tell the owner, and list them in the PR:")
        for change in changes:
            _print_change(change)
        print("\nPaste under **Test Integrity Audit**:")
        print("\n".join(map(_paste_line, changes)))
        return 0

    section = _audit_section(os.environ.get("PR_BODY", ""))
    problems = [(change, why) for change in changes if (why := missing_disclosure(change, section))]
    if not problems:
        print(f"OK [test-changes]: {len(changes)} changed test file(s), all disclosed:")
        for change in changes:
            _print_change(change)
        return 0

    print(f"FAIL [test-changes]: {len(problems)} change(s) to existing tests are not explained to the owner:\n")
    for change, why in problems:
        _print_change(change)
        print(f"    -> {why}\n")
    print("If a test was changed only to get green, restore it and fix the code. Otherwise add to the PR")
    print("description under **Test Integrity Audit**, replacing each <...> with the real reason:")
    print("\n".join(_paste_line(change) for change, _ in problems))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
