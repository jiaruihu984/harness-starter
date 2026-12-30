#!/usr/bin/env python3
"""Independent verdict gate (LIVE-VERDICT-01): someone who did not write the change ran it (zero deps).

The PR carries a verdict from a fresh agent that ran the base version and the changed version the way
a user would (`/verify-change`). The verdict names a digest of the code diff, so any later code change
voids it, while docs edits and merging the base branch do not. CI cannot prove who ran what; it proves
that a complete, passing verdict exists for exactly this code.

Exit codes: 0 = valid or not needed, 1 = missing, failing or stale, 2 = cannot compare.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from gate_state import GitError, patch_digest

SECTION = "Live Verdict"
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Require an independent live verdict for this exact diff.")
    parser.add_argument("--base", required=True, help="Branch or commit this work will merge into")
    parser.add_argument("--head", default="HEAD")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true", help="Print the section the verifier fills in.")
    mode.add_argument("--check", action="store_true", help="Check the PR description in $PR_BODY.")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        digest, files = patch_digest(Path.cwd(), args.base, args.head)
    except GitError as exc:
        print(f"ERROR [live-verdict]: cannot compare with the base, so no verdict is possible.\n{exc}")
        return 2
    if not files:
        print("OK [live-verdict]: no code changed, nothing to run.")
        return 0
    if args.template:
        print(TEMPLATE.format(digest=digest))
        return 0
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
