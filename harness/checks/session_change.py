#!/usr/bin/env python3
"""How much product code did this session change, and has someone else verified it? (zero deps)

Process should fit the size of the work without the owner asking for it, so size decides:
small changes hear nothing, medium ones need a plan (existing solutions, slices) before the code, large
ones wait for the owner, and anything above small needs an independent verdict before it is called done.
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path

from check_live_verdict import VERDICT_DIR, problems_in
from check_test_changes import is_test_path
from gate_state import (
    GitError, changed_paths, git, is_product, main_branch, patch_digest, read_record, session_start, worktree_tree, write_record,
)

DATA_SUFFIXES = (".lock", ".json", ".csv", ".tsv", ".svg", ".snap", ".xml", ".txt")
LOCK_FILES = {"pnpm-lock.yaml", "go.sum"}
UNFINISHED = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
GROWTH = 3
VENDORED = re.compile(r"(^|/)(vendor|third_party)/|\.min\.\w+$")
PLAN_PATH = re.compile(r"\.harness/tasks/[^/]+/plan\.md")
PLAN_FIELDS = ("Goal", "Existing solutions", "Slices", "Not doing")
MIN_CHARS = 4

PLAN = """Write `.harness/tasks/<short-name>/plan.md`, a line or two each, in the owner's language:
- **Goal**: <what the owner will be able to do>
- **Existing solutions**: <what you searched for in this repository and on GitHub or the package registry, what you found, what you reuse or why not>
- **Slices**: <small steps, each checked and committed before the next>
- **Not doing**: <what stays out>
Search first, do not answer from memory. Then tell the owner the same in a few plain lines and go on; wait only if you are
unsure what they want or it is hard to undo.
"""
NEEDS_PLAN = f"""BLOCKED [harness:plan-first]: this write makes the uncommitted product code more than a small change, and its
plan is not settled yet, so nothing was written.
{PLAN}Then write the first slice. If a plan for this work exists already, update it with where you are."""
BEFORE_CODING = """[harness:before-coding] Questions, and edits under about {files} product files and {lines} lines: just do them, skip this.
Anything bigger, or a new feature: settle a plan BEFORE writing product code, or the write is refused.
""" + PLAN


def counts_as_product(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return is_product(path) and not is_test_path(path) and not VENDORED.search(path) and name not in LOCK_FILES and not name.endswith(DATA_SUFFIXES)


def _lines(root: Path, old: str, new: str, only: set[str]) -> dict[str, int]:
    """{file: changed lines}. A file that only moved has no changed lines and is left out."""
    found = {}
    rows = iter(git(root, "diff", "--no-ext-diff", "-M", "--numstat", "-z", old, new).split("\0"))
    for row in rows:
        if not row:
            continue
        added, removed, path = row.split("\t", 2)
        if not path:
            next(rows)
            path = next(rows)
        changed = 0 if added == "-" else int(added) + int(removed)
        if changed and path in only and counts_as_product(path):
            found[path] = changed
    return found


def _head(root: Path) -> str:
    """The last commit, or the empty tree in a repository that has none yet."""
    try:
        return git(root, "rev-parse", "--verify", "--quiet", "HEAD")
    except GitError:
        return git(root, "hash-object", "-t", "tree", os.devnull)


def _unfinished(root: Path) -> bool:
    """A merge or rebase is under way, so the files on disk are not only this session's work."""
    return any((root / git(root, "rev-parse", "--git-path", name)).exists() for name in UNFINISHED)


def _settings(root: Path) -> tuple[str, dict]:
    cfg = json.loads((root / "harness/config.json").read_text(encoding="utf-8"))
    return cfg.get("profile", "standard"), cfg.get("diff_discipline", {})


def _due(root: Path, session_id: str, kind: str, size: float) -> bool:
    """True the first time `size` reaches 1, then only after it has grown a lot, so a notice stays rare and never loops."""
    notices = read_record(root, "notices")
    key = f"{session_id}:{kind}"
    last = notices.get(key, 0)
    due = size >= 1 and size >= last * GROWTH
    if due or (size < 1 and last):
        notices.pop(key, None)
        notices[key] = size if due else 0
        write_record(root, "notices", dict(list(notices.items())[-100:]))
    return due


def files_since_last_look(root: Path, session_id: str) -> list[str]:
    """Uncommitted files that changed since the previous call, whatever tool changed them."""
    now = worktree_tree(root)
    seen = read_record(root, "seen")
    if (last := seen.pop(session_id, None) or session_start(root, session_id)) == now:
        return []
    seen[session_id] = now
    write_record(root, "seen", dict(list(seen.items())[-50:]))
    try:
        changed = changed_paths(root, last, now)
    except GitError:
        changed = changed_paths(root, session_start(root, session_id), now)
    try:
        not_committed = set(changed_paths(root, "HEAD", now))
    except GitError:
        not_committed = set(changed)
    if _unfinished(root):
        return []
    return [path for path in changed if path in not_committed and (root / path).is_file()]


def uncommitted(root: Path, session_id: str) -> dict[str, int]:
    """{file: changed lines} of product code this session changed and has not committed."""
    if _unfinished(root):
        return {}
    now = worktree_tree(root)
    try:
        ours = set(changed_paths(root, session_start(root, session_id), now))
        return _lines(root, _head(root), now, ours)
    except GitError:
        return {}


def _plans(root: Path, session_id: str) -> dict[str, list[str]]:
    """{plan: fields it lacks} for each plan written or updated in this session, or on this branch."""
    now = worktree_tree(root)
    base = main_branch(root)
    starts = [session_start(root, session_id), *([git(root, "merge-base", base, "HEAD")] if base else [])]
    changed = {path for start in starts for path in changed_paths(root, start, now)}
    return {
        path: _missing_fields((root / path).read_text(encoding="utf-8", errors="replace"))
        for path in sorted(changed) if PLAN_PATH.fullmatch(path) and (root / path).is_file()
    }


def has_plan(root: Path, session_id: str) -> bool:
    return any(not missing for missing in _plans(root, session_id).values())


def plan_gaps(root: Path, session_id: str) -> list[str]:
    return [f"`{path}` exists but lacks: {', '.join(missing)}. Keep these English names, as `- **Name**: text`."
            for path, missing in _plans(root, session_id).items() if missing]


def _missing_fields(plan: str) -> list[str]:
    fields = re.findall(r"^[-*] \*\*([^*:：]+)[:：]?\*\*[ \t]*[:：]?(.*?)(?=^[-*] \*\*|\Z)", plan, re.MULTILINE | re.DOTALL)
    found = {name.strip(): text for name, text in fields}
    return [name for name in PLAN_FIELDS if len(re.sub(r"<[^>\n]*>", "", found.get(name, "")).strip()) < MIN_CHARS]


def _difference(old: str, new: str) -> int:
    before, after = Counter(old.splitlines()), Counter(new.splitlines())
    return sum(((before - after) + (after - before)).values())


def needs_plan(root: Path, session_id: str, writes: dict[str, str]) -> bool:
    """Whether giving these files this content makes the change more than small, with no plan for it."""
    profile, cfg = _settings(root)
    if profile == "lean":
        return False
    changed: dict[str, int] = {}
    step = 0
    for path, text in writes.items():
        if counts_as_product(path):
            on_disk = (root / path).read_text(encoding="utf-8", errors="replace") if (root / path).is_file() else ""
            step += _difference(on_disk, text)
            try:
                committed = git(root, "show", f"HEAD:{path}")
            except GitError:
                committed = ""
            changed[path] = _difference(committed, text)
    if step < int(cfg.get("medium_lines", 100)) / 4:
        return False
    total = {**uncommitted(root, session_id), **changed}
    return _medium(cfg, len(total), sum(total.values())) >= 1 and not has_plan(root, session_id)


def stage(root: Path, session_id: str) -> tuple[str, int, int] | None:
    """The step this change has just grown into: "medium" (it needs a plan), "large" (the owner decides), or None."""
    profile, cfg = _settings(root)
    if profile == "lean":
        return None
    changed = uncommitted(root, session_id)
    files, lines = len(changed), sum(changed.values())
    prefix, max_files, max_lines = ("strict_max", 20, 800) if profile == "strict" else ("warn_max", 15, 600)
    max_files, max_lines = int(cfg.get(f"{prefix}_files", max_files)), int(cfg.get(f"{prefix}_lines", max_lines))
    large = _due(root, session_id, "large", max(files / (max_files + 1), lines / (max_lines + 1)))
    medium = _due(root, session_id, "medium", _medium(cfg, files, lines))
    if large:
        return "large", files, lines
    if medium and not has_plan(root, session_id):
        return "medium", files, lines
    return None


def _medium(cfg: dict, files: int, lines: int) -> float:
    return max(files / int(cfg.get("medium_files", 4)), lines / int(cfg.get("medium_lines", 100)))


def before_coding(root: Path) -> str:
    """What to settle before the first line of code, sent along with every request of the owner."""
    profile, cfg = _settings(root)
    if profile == "lean":
        return ""
    return BEFORE_CODING.format(files=cfg.get("medium_files", 4), lines=cfg.get("medium_lines", 100))


def _passed(root: Path, digest: str) -> bool:
    verdict = root / VERDICT_DIR / f"{digest}.md"
    return verdict.is_file() and not problems_in(verdict.read_text(encoding="utf-8", errors="replace"), digest)


def missing_verdict(root: Path, session_id: str) -> int:
    """Lines of a more than small product change that nobody else has verified. 0 = nothing to say (now)."""
    profile, cfg = _settings(root)
    if profile == "lean":
        return 0
    now = worktree_tree(root)
    start = session_start(root, session_id)
    base = main_branch(root)
    fork = git(root, "merge-base", base, "HEAD") if base else start
    changed = _lines(root, fork, now, set(changed_paths(root, start, now)))
    size = _medium(cfg, len(changed), sum(changed.values()))
    if size < 1:
        return 0
    if base:
        # A tool may add a lock file after the verdict; with no other uncommitted code, the committed state is what was verified.
        trees = [now] if uncommitted(root, session_id) else [now, "HEAD"]
        if any(_passed(root, patch_digest(root, base, "HEAD", tree=tree)[0]) for tree in trees):
            return 0
    return sum(changed.values()) if _due(root, session_id, "verdict", size) else 0
