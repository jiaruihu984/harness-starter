#!/usr/bin/env python3
"""Independent verdict gate (LIVE-VERDICT-01): someone who did not write the change ran it (zero deps).

The PR, or a direct push to the main branch, carries a verdict from a fresh agent that ran the base version and the changed version the way
a user would (`/verify-change`). The verdict names a digest of the code diff, so any later code change
voids it, while docs edits and merging the base branch do not. CI cannot prove who ran what; it proves
that a complete, passing verdict exists for exactly this code.

Exit codes: 0 = valid or not needed, 1 = missing, failing or stale, 2 = cannot compare.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from gate_state import GitError, git, main_branch, patch_digest

SECTION = "Live Verdict"
VERDICT_DIR = ".harness/verdicts"
FIELDS = ("Ran", "Before", "After", "Evidence")
MIN_CHARS = 10
TEMPLATE = """## Live Verdict

- **Verdict**: PASS | PASS+NOTES | FAIL
- **Diff**: `{digest}`
- **Ran**: <the user steps that were really performed>
- **Before**: <what the base version did>
- **After**: <what the changed version did>
- **Evidence**: <screenshot, output, or file that shows it>
- **Notes**: <anything odd the owner should know, or None>"""


def _section(body: str) -> dict[str, str]:
    visible = re.sub(r"<!--.*?(-->|\Z)", "", body.replace("\r\n", "\n"), flags=re.DOTALL)
    sections = re.findall(rf"^##\s+{SECTION}\b.*?$(.*?)(?=^##\s|\Z)", visible, re.MULTILINE | re.DOTALL)
    if len(sections) != 1:
        return {}
    pairs = re.findall(r"^[-*] \*\*([^*]+)\*\*:(.*?)(?=^[-*] \*\*|\Z)", sections[0], re.MULTILINE | re.DOTALL)
    return {name.strip(): value.strip() for name, value in pairs}


def problems_in(body: str, digest: str) -> list[str]:
    fields = _section(body)
    if not fields:
        return [f"the PR description must have exactly one `## {SECTION}` section"]
    problems = []
    verdict = fields.get("Verdict", "").strip("` ")
    if verdict not in {"PASS", "PASS+NOTES"}:
        problems.append(f"the verdict is `{verdict or 'empty'}`, not PASS or PASS+NOTES")
    if verdict == "PASS+NOTES" and len(fields.get("Notes", "")) < MIN_CHARS:
        problems.append("PASS+NOTES needs the notes")
    stated = fields.get("Diff", "").strip("` ")
    if stated != digest:
        problems.append(f"the verdict is for diff `{stated or 'empty'}`, but the code is now `{digest}`: verify again")
    for name in FIELDS:
        value = re.sub(r"<[^>\n]*>", "", fields.get(name, "")).strip("` ")
        if len(value) < MIN_CHARS:
            problems.append(f"**{name}** is not filled in")
    return problems


def _check_pushed(base: str, head: str, digest: str) -> int:
    rel = f"{VERDICT_DIR}/{digest}.md"
    try:
        problems = problems_in(git(Path.cwd(), "show", f"{head}:{rel}"), digest)
    except GitError:
        problems = [f"`{rel}` is not in the pushed commits"]
    if not problems:
        print(f"OK [live-verdict]: independent verdict matches this code (`{rel}`).")
        return 0
    try:
        lean = json.loads(git(Path.cwd(), "show", f"{head}:harness/config.json")).get("profile") == "lean"
    except (GitError, ValueError):
        lean = False
    print(f"{'WARN' if lean else 'FAIL'} [live-verdict]: [LIVE-VERDICT-01] code goes straight to the main branch unverified:")
    print("\n".join(f"  - {p}" for p in problems))
    print("    -> Remediation: push it to a branch and open a PR, or have a fresh agent that did not write the code")
    print(f"       run `/verify-change`, commit its section as `{rel}`, and push again.")
    print(f"       Section to fill in: python3 harness/checks/check_live_verdict.py --base {base[:12]} --template")
    print("       Several verified changes? Push them one at a time. Never fill in a verdict yourself.")
    return 0 if lean else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Require an independent live verdict for this exact diff.")
    parser.add_argument("--base", help="Branch or commit this work will merge into (default: the main branch)")
    parser.add_argument("--head", default="HEAD")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true", help="Print the section the verifier fills in.")
    mode.add_argument("--check", action="store_true", help="Check the PR description in $PR_BODY.")
    mode.add_argument("--pushed", action="store_true", help="Check the verdict file inside --head (.githooks/pre-push).")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        base = args.base or main_branch(Path.cwd())
        if not base:
            raise GitError("the main branch is unknown here; name it with `--base origin/<main branch>`, or without a remote `--base <last commit before this work>`")
        digest, files = patch_digest(Path.cwd(), base, args.head)
    except GitError as exc:
        print(f"ERROR [live-verdict]: cannot compare with the base, so no verdict is possible.\n{exc}")
        return 2
    if not files:
        print("OK [live-verdict]: no code changed, nothing to run.")
        return 0
    if args.template:
        print(TEMPLATE.format(digest=digest))
        return 0
    if args.pushed:
        return _check_pushed(base, args.head, digest)
    if problems := problems_in(os.environ.get("PR_BODY", ""), digest):
        print("FAIL [live-verdict]: [LIVE-VERDICT-01] no valid independent verdict for this code:")
        print("\n".join(f"  - {p}" for p in problems))
        print("    -> Remediation: have a fresh agent that did not write the code run `/verify-change`,")
        print("       then paste its section into the PR description. Never fill in a verdict yourself.")
        return 1
    print(f"OK [live-verdict]: independent verdict matches this code (`{digest}`, {len(files)} file(s)).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
