#!/usr/bin/env python3
"""Decision log audit (TASK-LOG-01): long-run logs must be checkable, not just plausible (zero deps).

For every `.harness/tasks/**/decisions.tsv`:
  - each row has 6 filled columns and a UTC time that never goes backwards;
  - each evidence pointer resolves: `commit:<sha>`, `file:<committed path>`, `url:<https link>`,
    or `none:<why nothing can be shown>`;
  - committed rows were never edited or removed. A wrong row is corrected by appending a new one.
Whether a row's words match its evidence still needs a fresh reader: see the `autonomous-run` playbook.
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from pathlib import Path

from gate_state import GitError, find_root, git

COLUMNS = ["timestamp", "phase", "decision", "reason", "evidence", "outcome"]
MIN_REASON_CHARS = 10


def _evidence_problem(root: Path, pointer: str) -> str | None:
    kind, _, value = pointer.partition(":")
    value = value.strip()
    if kind == "commit" and re.fullmatch(r"[0-9a-f]{7,40}", value):
        try:
            git(root, "cat-file", "-e", f"{value}^{{commit}}")
        except GitError:
            return f"commit `{value}` does not exist"
        return None
    if kind == "file" and value:
        path = value.split("#")[0]
        if not (root / path).is_file():
            return f"file `{path}` does not exist"
        try:
            git(root, "check-ignore", "-q", "--no-index", path)
        except GitError:
            return None
        return f"file `{path}` is git-ignored, so nobody else can see it"
    if kind == "url" and re.match(r"https?://\S+\.\S+", value):
        return None
    if kind == "none" and len(value) >= MIN_REASON_CHARS:
        return None
    return f"evidence `{pointer}` is not commit:<sha>, file:<path>, url:<link> or none:<reason>"


def _row_problems(root: Path, lines: list[str]) -> list[str]:
    if not lines or lines[0].split("\t") != COLUMNS:
        return [f"line 1: header must be {' '.join(COLUMNS)}, separated by tabs"]
    problems = []
    previous = None
    for number, line in enumerate(lines[1:], start=2):
        cells = line.split("\t")
        if len(cells) != len(COLUMNS) or not all(c.strip() for c in cells):
            problems.append(f"line {number}: needs {len(COLUMNS)} filled columns")
            continue
        try:
            when = dt.datetime.strptime(cells[0], "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            problems.append(f"line {number}: time `{cells[0]}` is not UTC like 2026-01-31T09:00:00Z")
        else:
            if previous and when < previous:
                problems.append(f"line {number}: time goes backwards, so the row was inserted or invented later")
            previous = when
        if problem := _evidence_problem(root, cells[4].strip()):
            problems.append(f"line {number}: {problem}")
    return problems


def _rewritten(root: Path, rel: str, now: str) -> list[str]:
    try:
        commits = git(root, "log", "--format=%H", "--", rel).split()
    except GitError:
        return []
    later = now.splitlines()
    for commit in commits:
        try:
            earlier = git(root, "show", f"{commit}:{rel}").splitlines()
        except GitError:
            continue
        if later[: len(earlier)] != earlier:
            return [f"rows committed in {commit[:9]} were edited or removed; restore them and append a correction"]
    return []


def main() -> int:
    root = find_root(Path.cwd())
    logs = sorted((root / ".harness" / "tasks").rglob("decisions.tsv"))
    failed = False
    for log in logs:
        rel = log.relative_to(root).as_posix()
        text = log.read_text(encoding="utf-8")
        for problem in _row_problems(root, text.splitlines()) + _rewritten(root, rel, text):
            failed = True
            print(f"FAIL [decision-log]: [TASK-LOG-01] {rel}: {problem}")
    if failed:
        print("    -> Remediation: never invent evidence. If something was not done, append a row that says so.")
        return 1
    print(f"OK [decision-log]: {len(logs)} log(s), every evidence pointer resolves and no row was rewritten.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
