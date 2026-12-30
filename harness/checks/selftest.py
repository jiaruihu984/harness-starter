#!/usr/bin/env python3
"""Self-test suite for all harness mechanical sensors (positive + negative fixtures).

Proves empirically ("a check you've never seen fail proves nothing"):
  1. Every Python AST rule (including PY-TIME-01) catches deliberate violations & bad allows.
  2. Every TypeScript rule (including TS-TYPE-01, TS-LOG-01) catches deliberate violations & bad allows.
  3. Path-based architecture checker catches ARCH-NAME-01, ARCH-SIZE-01, ARCH-INTERNAL-01,
     ARCH-BOUNDARY-01 (client<->server), ARCH-PURE-01, and ARCH-LAYER-01.
  4. Comment/hygiene checker catches HYG-CMT-01, HYG-SUP-01, HYG-ANY-01, HYG-DEAD-01,
     and expired/missing-expiry HYG-EXP-01.
  5. Ratchet blocks new debt, never raises its baseline silently, and fails closed when a checker crashes.
  6. pre-push runs the gate under a POSIX `sh`; the gate never claims tests passed when none ran.
  7. Clean starter skeletons (`templates/python-skeleton`, `templates/ts-skeleton`) pass ALL sensors.
  8. The danger guard blocks destructive commands and `.env` reads without false alarms, and
     pre-push refuses remote history rewrites and branch deletions.
  9. Changed, removed, or disabled tests are blocked until the PR explains them.
  10. `check_harness_integrity.py` passes on this repository.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY_CHECK = ROOT / "harness" / "checks" / "check_python_invariants.py"
TS_CHECK = ROOT / "harness" / "checks" / "check_ts_invariants.mjs"
ARCH_CHECK = ROOT / "harness" / "checks" / "check_architecture.py"
HYG_CHECK = ROOT / "harness" / "checks" / "check_comments_and_hygiene.py"
STACK_CHECK = ROOT / "harness" / "checks" / "check_stack_freshness.py"
TEST_INT_CHECK = ROOT / "harness" / "checks" / "check_test_integrity.py"
RATCHET_CHECK = ROOT / "harness" / "checks" / "ratchet.py"
DIFF_CHECK = ROOT / "harness" / "checks" / "check_diff_discipline.py"
POST_EDIT_HOOK = ROOT / "harness" / "checks" / "post_edit_hook.py"
INT_CHECK = ROOT / "harness" / "checks" / "check_harness_integrity.py"


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False)


def test_python_rules() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "store").mkdir()

        bad_store = base / "store" / "bad.py"
        bad_store.write_text(
            "import service.routes\n"
            "import os, subprocess, requests, re\n"
            "from datetime import datetime\n"
            "from pathlib import Path\n\n"
            "BAD_RE = re.compile(r'(\\s+)+<tag>')\n"
            "def f(pool, path):\n"
            "    with pool.connection() as c:\n"
            "        pass\n"
            "    Path(path).write_text('x')\n"
            "    os.system('echo hi')\n"
            "    subprocess.run('dir', shell=True)\n"
            "    subprocess.run(['cmd.exe', '/c', 'dir'])\n"
            "    requests.get('https://example.com')\n"
            "    _t = datetime.now()\n"
            "    try:\n"
            "        1 / 0\n"
            "    except Exception:\n"
            "        pass\n"
            "    Path(path).write_bytes(b'y')  # harness-allow: PY-FILE-01\n",
            encoding="utf-8",
        )
        res = _run([sys.executable, str(PY_CHECK), "--roots", str(bad_store)])
        assert res.returncode == 1, f"Expected bad_store to fail, got:\n{res.stdout}\n{res.stderr}"
        for code in (
            "[PY-LAYER-01]",
            "[PY-DB-01]",
            "[PY-FILE-01]",
            "[PY-SEC-01]",
            "[PY-NET-01]",
            "[PY-TIME-01]",
            "[PY-REGEX-01]",
            "[PY-ERR-01]",
            "[PY-FILE-01:BAD-ALLOW]",
        ):
            assert code in res.stdout, f"Missing expected rule {code} in output:\n{res.stdout}"

        good = base / "good.py"
        good.write_text(
            "import subprocess, requests\n"
            "from datetime import datetime, timezone\n"
            "from pathlib import Path\n\n"
            "def f(pinned, pool, path):\n"
            "    with pinned.connection(pool) as c:\n"
            "        pass\n"
            "    subprocess.run(['python', '--version'], shell=False, timeout=5)\n"
            "    requests.get('https://example.com', timeout=10)\n"
            "    _t = datetime.now(timezone.utc)\n"
            "    Path(path).write_text('ok')  # harness-allow: PY-FILE-01 until:2099-12-31 -- writing test fixture only\n"
            "    try:\n"
            "        1 / 0\n"
            "    except ZeroDivisionError:\n"
            "        return 0\n",
            encoding="utf-8",
        )
        res_ok = _run([sys.executable, str(PY_CHECK), "--roots", str(good)])
        assert res_ok.returncode == 0, f"Expected good.py to pass, got:\n{res_ok.stdout}\n{res_ok.stderr}"


def test_ts_rules() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "domain").mkdir()

        bad_ts = base / "domain" / "bad.ts"
        bad_ts.write_text(
            "import { Modal } from 'obsidian';\n"
            "export function render(el: HTMLElement, plugin: unknown, md: string) {\n"
            "  el.innerHTML = md;\n"
            "  MarkdownRenderer.render(null, md, el);\n"
            "  plugin.saveData({});\n"
            "  ewNotice('hi');\n"
            "  setInterval(() => {}, 1000);\n"
            "  const parsed = JSON.parse(md) as { ok: boolean };\n"
            "  console.log(parsed);\n"
            "  const redos = /(\\s+)+<img/;\n"
            "  el.outerHTML = 'x'; // harness-allow: TS-XSS-01\n"
            "}\n",
            encoding="utf-8",
        )
        res = _run(["node", str(TS_CHECK), "--roots", str(bad_ts)])
        assert res.returncode == 1, f"Expected bad.ts to fail, got:\n{res.stdout}\n{res.stderr}"
        for code in (
            "[TS-LAYER-01]",
            "[TS-XSS-01]",
            "[TS-XSS-02]",
            "[TS-STORE-01]",
            "[TS-UI-01]",
            "[TS-ASYNC-01]",
            "[TS-TYPE-01]",
            "[TS-LOG-01]",
            "[TS-REGEX-01]",
            "[TS-XSS-01:BAD-ALLOW]",
        ):
            assert code in res.stdout, f"Missing expected rule {code} in output:\n{res.stdout}"

        good_ts = base / "good.ts"
        good_ts.write_text(
            "// Comments mentioning .innerHTML = or setInterval() or console.log() must not trigger\n"
            "export function ok(el: HTMLElement, scope: { notice: (m: string) => void }, raw: string) {\n"
            "  el.textContent = 'safe';\n"
            "  scope.notice('safe');\n"
            "  const parsed: unknown = JSON.parse(raw);\n"
            "  const t = setInterval(() => { void parsed; }, 1000);\n"
            "  clearInterval(t);\n"
            "  el.innerHTML = ''; // harness-allow: TS-XSS-01 until:2099-12-31 -- clearing trusted empty container\n"
            "}\n",
            encoding="utf-8",
        )
        res_ok = _run(["node", str(TS_CHECK), "--roots", str(good_ts)])
        assert res_ok.returncode == 0, f"Expected good.ts to pass, got:\n{res_ok.stdout}\n{res_ok.stderr}"


def test_architecture_rules() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for rel in (
            "src/features/billing",
            "src/features/auth/internal",
            "src/entrypoints",
            "src/domain",
            "src/store",
        ):
            (base / rel).mkdir(parents=True)

        # 1. ARCH-NAME-01 junk drawer
        (base / "src" / "utils.py").write_text("X = 1\n", encoding="utf-8")
        # 2. ARCH-SIZE-01 god file (>400 lines)
        (base / "src" / "huge_module.py").write_text("\n".join(f"X_{i} = {i}" for i in range(420)) + "\n", encoding="utf-8")
        # 3. ARCH-INTERNAL-01 cross-feature internal import
        (base / "src" / "features" / "billing" / "charge.py").write_text(
            "from src.features.auth.internal.secret import token\n", encoding="utf-8"
        )
        # 4. ARCH-BOUNDARY-01 client importing server + node:fs
        (base / "src" / "entrypoints" / "panel.client.ts").write_text(
            "import fs from 'node:fs';\nimport { db } from './handler.server';\nexport const x = [fs, db];\n",
            encoding="utf-8",
        )
        # 5. ARCH-PURE-01 pure domain importing requests/os
        (base / "src" / "domain" / "calc_pure.py").write_text(
            "import requests\nimport os\n", encoding="utf-8"
        )
        # 6. ARCH-LAYER-01 store importing entrypoints
        (base / "src" / "store" / "repo.py").write_text(
            "from src.entrypoints.cli import handle\n", encoding="utf-8"
        )

        res = _run([sys.executable, str(ARCH_CHECK), "--profile", "strict", "--roots", str(base / "src")])
        assert res.returncode == 1, f"Expected bad architecture fixtures to fail in strict, got:\n{res.stdout}\n{res.stderr}"
        for code in (
            "[ARCH-NAME-01]",
            "[ARCH-SIZE-01]",
            "[ARCH-INTERNAL-01]",
            "[ARCH-BOUNDARY-01]",
            "[ARCH-PURE-01]",
            "[ARCH-LAYER-01]",
        ):
            assert code in res.stdout, f"Missing expected rule {code} in output:\n{res.stdout}"

        # In default `standard` profile, junk-drawer name & 420-line file must WARN only (not block)
        soft_only = base / "soft"
        soft_only.mkdir()
        (soft_only / "utils.py").write_text("\n".join(f"X_{i} = {i}" for i in range(520)) + "\n", encoding="utf-8")
        res_std = _run([sys.executable, str(ARCH_CHECK), "--profile", "standard", "--roots", str(soft_only)])
        assert res_std.returncode == 0, f"Standard profile should warn (not fail) on soft rules:\n{res_std.stdout}"
        assert "WARN [architecture:standard]" in res_std.stdout, f"Expected advisory WARN:\n{res_std.stdout}"


def test_hygiene_rules() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        bad_py = base / "bad.py"
        bad_py.write_text(
            "# TODO: workaround for now\n"
            "x = 1  # noqa\n"
            "y = 2  # type: ignore\n"
            "# def old_impl():\n"
            "#     return 123\n"
            "#     x = 456\n"
            "bad_path = 'C:/Users/alice/secret/data.json'\n"
            "z = 3  # harness-allow: PY-FILE-01 until:2020-01-01 -- expired exception\n"
            "w = 4  # harness-allow: PY-FILE-01 -- missing expiry date\n",
            encoding="utf-8",
        )
        bad_ts = base / "bad.ts"
        bad_ts.write_text(
            "// @ts-ignore\n"
            "// eslint-disable-next-line\n"
            "export function f(x: any) { return x as any; }\n",
            encoding="utf-8",
        )
        res = _run([
            sys.executable, str(HYG_CHECK),
            "--profile", "strict",
            "--today", "2026-12-27",
            "--roots", str(bad_py), str(bad_ts),
        ])
        assert res.returncode == 1, f"Expected hygiene fixtures to fail in strict, got:\n{res.stdout}\n{res.stderr}"
        for code in (
            "[HYG-CMT-01]",
            "[HYG-SUP-01]",
            "[HYG-DEAD-01]",
            "[HYG-PATH-01]",
            "[HYG-EXP-01]",
            "[HYG-ANY-01]",
        ):
            assert code in res.stdout, f"Missing expected rule {code} in output:\n{res.stdout}"

        # In default `standard` profile, an unlinked WIP TODO warns without blocking
        wip_py = base / "wip.py"
        wip_py.write_text("# TODO: wire pagination next\nval = 1\n", encoding="utf-8")
        res_wip = _run([
            sys.executable, str(HYG_CHECK),
            "--profile", "standard",
            "--today", "2026-12-27",
            "--roots", str(wip_py),
        ])
        assert res_wip.returncode == 0, f"Standard profile should warn (not block) on WIP TODO:\n{res_wip.stdout}"
        assert "WARN [comments-hygiene:standard]" in res_wip.stdout, f"Expected advisory WARN:\n{res_wip.stdout}"

        good_py = base / "good.py"
        good_py.write_text(
            "# Tracked external protocol quirk (#42)\n"
            "msg = 'TODO: # noqa and # type: ignore inside a string literal must not trigger'\n"
            "val = 1  # harness-allow: PY-FILE-01 until:2099-12-31 -- verified safe fixture\n",
            encoding="utf-8",
        )
        res_ok = _run([
            sys.executable, str(HYG_CHECK),
            "--today", "2026-12-27",
            "--roots", str(good_py),
        ])
        assert res_ok.returncode == 0, f"Expected good hygiene file to pass, got:\n{res_ok.stdout}\n{res_ok.stderr}"


def test_stack_freshness_rules() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "package.json").write_text(
            '{"dependencies": {"moment": "^2.30.0", "react-scripts": "5.0.1"}}\n',
            encoding="utf-8",
        )
        (base / ".eslintrc.json").write_text("{}\n", encoding="utf-8")
        (base / "requirements.txt").write_text("python-jose==3.3.0\nnose>=1.3\n", encoding="utf-8")
        (base / "legacy_mod.py").write_text("import distutils\nimport optparse\n", encoding="utf-8")

        res = _run([sys.executable, str(STACK_CHECK), "--roots", str(base)])
        assert res.returncode == 1, f"Expected obsolete stack fixtures to fail, got:\n{res.stdout}\n{res.stderr}"
        assert "[STACK-OBS-01]" in res.stdout, f"Missing STACK-OBS-01:\n{res.stdout}"
        assert "[STACK-OBS-02]" in res.stdout, f"Missing STACK-OBS-02:\n{res.stdout}"

        clean_dir = base / "clean"
        clean_dir.mkdir()
        (clean_dir / "package.json").write_text('{"dependencies": {"vite": "^6.0.0"}}\n', encoding="utf-8")
        (clean_dir / "modern.py").write_text("import argparse\nimport importlib.metadata\n", encoding="utf-8")
        res_ok = _run([sys.executable, str(STACK_CHECK), "--roots", str(clean_dir)])
        assert res_ok.returncode == 0, f"Expected modern stack dir to pass, got:\n{res_ok.stdout}\n{res_ok.stderr}"


def test_test_integrity_rules() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        tests_dir = base / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_bad.py").write_text(
            "import pytest\n\n"
            "@pytest.mark.skip(reason='broken after refactor')\n"
            "def test_skipped():\n"
            "    assert True\n",
            encoding="utf-8",
        )
        (tests_dir / "bad.test.ts").write_text(
            "it.skip('broken test', () => { expect(true).toBe(true); });\n",
            encoding="utf-8",
        )
        res = _run([sys.executable, str(TEST_INT_CHECK), "--roots", str(tests_dir)])
        assert res.returncode == 1, f"Expected bad test cheats to fail:\n{res.stdout}\n{res.stderr}"
        assert "[TEST-CHEAT-01]" in res.stdout, f"Missing TEST-CHEAT-01:\n{res.stdout}"
        assert "[TEST-CHEAT-02]" in res.stdout, f"Missing TEST-CHEAT-02:\n{res.stdout}"

        good_dir = base / "clean_tests"
        good_dir.mkdir()
        (good_dir / "test_good.py").write_text(
            "import pytest\n\n"
            "@pytest.mark.skip(reason='Upstream API outage tracked in #104')\n"
            "def test_external_dep():\n"
            "    assert 1 + 1 == 2\n",
            encoding="utf-8",
        )
        res_ok = _run([sys.executable, str(TEST_INT_CHECK), "--roots", str(good_dir)])
        assert res_ok.returncode == 0, f"Expected tracked clean test to pass:\n{res_ok.stdout}\n{res_ok.stderr}"


def test_ratchet_baseline() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        src = base / "src"
        src.mkdir()
        legacy = src / "legacy.py"
        legacy.write_text("import os\nos.system('echo legacy')\n", encoding="utf-8")
        bl = base / "baseline.json"

        # 1. Stop the bleeding: record existing debt
        r_rec = _run([sys.executable, str(RATCHET_CHECK), "--record", "--allow-increase", "--baseline", str(bl), "--roots", str(src)])
        assert r_rec.returncode == 0, f"Ratchet record failed:\n{r_rec.stdout}\n{r_rec.stderr}"

        # 2. Check passes when no new violations are added
        r_ok = _run([sys.executable, str(RATCHET_CHECK), "--check", "--baseline", str(bl), "--roots", str(src)])
        assert r_ok.returncode == 0, f"Ratchet check should pass at baseline:\n{r_ok.stdout}\n{r_ok.stderr}"

        # 3. Adding ONE new violation must FAIL loudly
        legacy.write_text("import os\nos.system('echo legacy')\nos.system('echo new')\n", encoding="utf-8")
        r_fail = _run([sys.executable, str(RATCHET_CHECK), "--check", "--baseline", str(bl), "--roots", str(src)])
        assert r_fail.returncode == 1, f"Ratchet check must fail on +1 violation:\n{r_fail.stdout}"
        assert "FAIL [ratchet]" in r_fail.stdout, f"Missing ratchet failure banner:\n{r_fail.stdout}"

        assert "Remediation" in r_fail.stdout, f"Ratchet failure must show how to fix it:\n{r_fail.stdout}"
        r_raise = _run([sys.executable, str(RATCHET_CHECK), "--record", "--baseline", str(bl), "--roots", str(src)])
        assert r_raise.returncode == 1, f"--record must refuse to raise the baseline:\n{r_raise.stdout}"

        # 4. Pulling the weed reports improvement
        legacy.write_text("import subprocess\nsubprocess.run(['echo', 'ok'], shell=False, timeout=5)\n", encoding="utf-8")
        r_imp = _run([sys.executable, str(RATCHET_CHECK), "--check", "--baseline", str(bl), "--roots", str(src)])
        assert r_imp.returncode == 0 and "GREAT [ratchet]" in r_imp.stdout, f"Expected improvement notice:\n{r_imp.stdout}"


def _copy_harness(dst: Path) -> None:
    ignore = shutil.ignore_patterns("__pycache__")
    for rel in ("harness", "scripts", ".githooks"):
        shutil.copytree(ROOT / rel, dst / rel, ignore=ignore)


def test_ratchet_fails_closed_on_checker_crash() -> None:
    for crash in ("raise SystemExit('boom')\n", "raise RuntimeError('boom')\n", "raise SystemExit(3)\n"):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _copy_harness(repo)
            (repo / "harness" / "checks" / "check_python_invariants.py").write_text(crash, encoding="utf-8")
            for mode in ("--check", "--record"):
                res = subprocess.run(
                    [sys.executable, "harness/checks/ratchet.py", mode],
                    cwd=repo, capture_output=True, text=True, encoding="utf-8", check=False,
                )
                assert res.returncode == 2, f"Crashed checker must fail closed ({mode}):\n{res.stdout}\n{res.stderr}"


def test_ratchet_ignores_advisory_warnings() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        src.mkdir()
        (src / "utils.py").write_text("X = 1\n", encoding="utf-8")
        cmd = [sys.executable, str(RATCHET_CHECK), "--check", "--baseline", str(Path(tmp) / "b.json"), "--roots", str(src)]
        res = _run([*cmd, "--profile", "standard"])
        assert res.returncode == 0 and "ARCH-NAME-01" in res.stdout, f"WARN must print but not block:\n{res.stdout}"
        assert _run([*cmd, "--profile", "strict"]).returncode == 1, "Strict profile must block ARCH-NAME-01"


def test_gate_and_pre_push() -> None:
    if not shutil.which("sh") or not shutil.which("bash") or not shutil.which("git"):
        return
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        _copy_harness(repo)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        # Stubbed: this fixture proves gate wiring and must not recurse into the self-tests.
        for name in ("selftest.py", "check_harness_integrity.py"):
            (repo / "harness" / "checks" / name).write_text("", encoding="utf-8")

        def push() -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                ["sh", ".githooks/pre-push"], cwd=repo, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, encoding="utf-8", check=False,
            )

        res = push()
        assert res.returncode == 0, f"pre-push must run under POSIX sh:\n{res.stdout}\n{res.stderr}"
        assert "NO PROJECT TESTS RAN" in res.stdout, f"Gate must disclose that no tests ran:\n{res.stdout}"
        assert "ALL LOCAL GATES PASSED" not in res.stdout, f"Gate overclaimed:\n{res.stdout}"

        (repo / "src").mkdir()
        (repo / "src" / "legacy.py").write_text("import os\nos.system('echo legacy')\n", encoding="utf-8")
        assert push().returncode != 0, "Unrecorded debt must block the push"
        subprocess.run(
            [sys.executable, "harness/checks/ratchet.py", "--record", "--allow-increase"],
            cwd=repo, check=True, capture_output=True,
        )
        res = push()
        assert res.returncode == 0, f"Recorded legacy debt must not block the push:\n{res.stdout}\n{res.stderr}"


def test_test_change_audit() -> None:
    res = _run([sys.executable, str(ROOT / "harness" / "checks" / "selftest_test_changes.py")])
    assert res.returncode == 0, f"Test-change audit self-test failed:\n{res.stdout}\n{res.stderr}"


def test_danger_guard() -> None:
    res = _run(["node", str(ROOT / "harness" / "guards" / "danger_guard.selftest.mjs")])
    assert res.returncode == 0, f"Danger guard self-test failed:\n{res.stdout}\n{res.stderr}"
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    (entry,) = settings["hooks"]["PreToolUse"]
    assert set(entry["matcher"].split("|")) >= {"Bash", "PowerShell", "Read", "Edit", "Write", "Grep"}
    script = entry["hooks"][0]["args"][0].replace("${CLAUDE_PROJECT_DIR}", str(ROOT))
    assert Path(script).is_file(), f"PreToolUse points at a missing guard: {script}"


def test_pre_push_refuses_history_rewrites() -> None:
    if not shutil.which("sh") or not shutil.which("git"):
        return
    with tempfile.TemporaryDirectory() as tmp:
        repo, remote = Path(tmp) / "repo", Path(tmp) / "remote.git"

        def git(*args: str, override: str = "0") -> subprocess.CompletedProcess[str]:
            env = {**os.environ, "HARNESS_ALLOW_FORCE_PUSH": override}
            cmd = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args]
            return subprocess.run(cmd, cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8", check=False)

        repo.mkdir()
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        git("init", "-q")
        (repo / ".githooks").mkdir()
        shutil.copy2(ROOT / ".githooks" / "pre-push", repo / ".githooks" / "pre-push")
        git("config", "core.hooksPath", ".githooks")
        git("remote", "add", "origin", str(remote))
        for name in ("one", "two"):
            git("commit", "-q", "--allow-empty", "-m", name)
            res = git("push", "origin", "HEAD:topic")
            assert res.returncode == 0, f"Normal push must pass:\n{res.stderr}"
        git("commit", "-q", "--amend", "--allow-empty", "-m", "rewritten")
        for args in (("--force", "origin", "HEAD:topic"), ("origin", "+HEAD:topic"), ("origin", ":topic")):
            res = git("push", *args)
            assert res.returncode != 0 and "BLOCKED [pre-push]" in res.stderr, f"{args} must be refused:\n{res.stderr}"
        res = git("push", "--force", "origin", "HEAD:topic", override="1")
        assert res.returncode == 0, f"Owner override must work:\n{res.stderr}"


def test_post_edit_and_diff_discipline() -> None:
    # 1. post_edit_hook catches bad single-file edit immediately (rc=2), silent on clean file (rc=0)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        bad_f = base / "bad_edit.py"
        bad_f.write_text("import os\nos.system('whoami')\n", encoding="utf-8")
        r_bad = _run([sys.executable, str(POST_EDIT_HOOK), "--file", str(bad_f)])
        assert r_bad.returncode == 2 and "PY-SEC-01" in r_bad.stderr, f"Expected post_edit_hook rc=2:\n{r_bad.stderr}"

        good_f = base / "good_edit.py"
        good_f.write_text("import re\nSAFE = re.compile(r'^[a-z0-9_+-]+$')\n", encoding="utf-8")
        r_ok = _run([sys.executable, str(POST_EDIT_HOOK), "--file", str(good_f)])
        assert r_ok.returncode == 0, f"Expected post_edit_hook rc=0:\n{r_ok.stderr}"

    # 2. check_diff_discipline catches prod-without-tests (DIFF-TEST-01) & deleted assertions (DIFF-ASSERT-01)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
        (repo / "src").mkdir()
        (repo / "tests").mkdir()
        (repo / "src" / "core.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        (repo / "tests" / "test_core.py").write_text(
            "from src.core import add\n\n"
            "def test_add():\n"
            "    assert add(1, 2) == 3\n"
            "    assert add(0, 0) == 0\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

        # Case A: 26 lines of prod code changed with 0 test changes -> DIFF-TEST-01
        (repo / "src" / "core.py").write_text(
            "\n".join(f"def fn_{i}(x):\n    return x + {i}" for i in range(13)) + "\n",
            encoding="utf-8",
        )
        r_notest = _run([sys.executable, str(DIFF_CHECK), "--repo", str(repo), "--profile", "standard"])
        assert r_notest.returncode == 1 and "[DIFF-TEST-01]" in r_notest.stdout, f"Expected DIFF-TEST-01:\n{r_notest.stdout}"

        # Case B: Weakening test assertions -> DIFF-ASSERT-01
        (repo / "tests" / "test_core.py").write_text(
            "from src.core import add\n\n"
            "def test_add():\n"
            "    assert add(1, 2) == 3\n",
            encoding="utf-8",
        )
        r_weak = _run([sys.executable, str(DIFF_CHECK), "--repo", str(repo), "--profile", "standard"])
        assert r_weak.returncode == 1 and "[DIFF-ASSERT-01]" in r_weak.stdout, f"Expected DIFF-ASSERT-01:\n{r_weak.stdout}"

        # Case C: Narrow change with strengthened test -> PASS
        (repo / "tests" / "test_core.py").write_text(
            "from src.core import add\n\n"
            "def test_add():\n"
            "    assert add(1, 2) == 3\n"
            "    assert add(0, 0) == 0\n"
            "    assert add(-1, 1) == 0\n",
            encoding="utf-8",
        )
        r_pass = _run([sys.executable, str(DIFF_CHECK), "--repo", str(repo), "--profile", "standard"])
        assert r_pass.returncode == 0 and "INFO [test-diff-audit]" in r_pass.stdout, f"Expected pass with audit:\n{r_pass.stdout}"


def test_clean_skeletons() -> None:
    py_skel = ROOT / "templates" / "python-skeleton" / "src"
    ts_skel = ROOT / "templates" / "ts-skeleton" / "src"
    for cmd in (
        [sys.executable, str(ARCH_CHECK), "--roots", str(py_skel), str(ts_skel)],
        [sys.executable, str(HYG_CHECK), "--roots", str(py_skel), str(ts_skel)],
        [sys.executable, str(PY_CHECK), "--roots", str(py_skel)],
        ["node", str(TS_CHECK), "--roots", str(ts_skel)],
    ):
        res = _run(cmd)
        assert res.returncode == 0, f"Clean skeleton failed {cmd}:\n{res.stdout}\n{res.stderr}"


def test_integrity() -> None:
    res = _run([sys.executable, str(INT_CHECK)])
    assert res.returncode == 0, f"Integrity check failed:\n{res.stdout}\n{res.stderr}"


def main() -> int:
    test_python_rules()
    test_ts_rules()
    test_architecture_rules()
    test_hygiene_rules()
    test_stack_freshness_rules()
    test_test_integrity_rules()
    test_ratchet_baseline()
    test_ratchet_fails_closed_on_checker_crash()
    test_ratchet_ignores_advisory_warnings()
    test_gate_and_pre_push()
    test_test_change_audit()
    test_danger_guard()
    test_pre_push_refuses_history_rewrites()
    test_post_edit_and_diff_discipline()
    test_clean_skeletons()
    test_integrity()
    print("OK [harness-selftest]: all Python, TS, ReDoS, live-hooks, diff-discipline, path-isolation, comment/hygiene, stack-freshness, test-integrity, ratchet, test-change, danger-guard, skeleton, and integrity self-tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
