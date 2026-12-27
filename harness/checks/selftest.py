#!/usr/bin/env python3
"""Self-test suite for harness mechanical sensors (positive + negative fixtures).

Proves empirically that:
  1. Every Python AST rule catches deliberate violations AND rejects bare `harness-allow`.
  2. Every TypeScript rule catches deliberate violations AND rejects bare `harness-allow`.
  3. Clean code and justified `harness-allow: <RULE> -- <reason>` pass with 0 false positives.
  4. `check_harness_integrity.py` passes on this repository.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY_CHECK = ROOT / "harness" / "checks" / "check_python_invariants.py"
TS_CHECK = ROOT / "harness" / "checks" / "check_ts_invariants.mjs"
INT_CHECK = ROOT / "harness" / "checks" / "check_harness_integrity.py"


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False)


def test_python_rules() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "store").mkdir()
        (base / "contracts").mkdir()

        bad_store = base / "store" / "bad.py"
        bad_store.write_text(
            "import service.routes\n"
            "import os, subprocess, requests\n"
            "from pathlib import Path\n\n"
            "def f(pool, path):\n"
            "    with pool.connection() as c:\n"
            "        pass\n"
            "    Path(path).write_text('x')\n"
            "    os.system('echo hi')\n"
            "    subprocess.run('dir', shell=True)\n"
            "    subprocess.run(['cmd.exe', '/c', 'dir'])\n"
            "    requests.get('https://example.com')\n"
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
            "[PY-ERR-01]",
            "[PY-FILE-01:BAD-ALLOW]",
        ):
            assert code in res.stdout, f"Missing expected rule {code} in output:\n{res.stdout}"

        good = base / "good.py"
        good.write_text(
            "import subprocess, requests\n"
            "from pathlib import Path\n\n"
            "def f(pinned, pool, path):\n"
            "    with pinned.connection(pool) as c:\n"
            "        pass\n"
            "    subprocess.run(['python', '--version'], shell=False, timeout=5)\n"
            "    requests.get('https://example.com', timeout=10)\n"
            "    Path(path).write_text('ok')  # harness-allow: PY-FILE-01 -- writing test fixture only\n"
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
            "export function render(el: HTMLElement, plugin: any, md: string) {\n"
            "  el.innerHTML = md;\n"
            "  MarkdownRenderer.render(null, md, el);\n"
            "  plugin.saveData({});\n"
            "  ewNotice('hi');\n"
            "  setInterval(() => {}, 1000);\n"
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
            "[TS-XSS-01:BAD-ALLOW]",
        ):
            assert code in res.stdout, f"Missing expected rule {code} in output:\n{res.stdout}"

        good_ts = base / "good.ts"
        good_ts.write_text(
            "// Comments mentioning .innerHTML = or setInterval() must not trigger false positives\n"
            "export function ok(el: HTMLElement, scope: any) {\n"
            "  el.textContent = 'safe';\n"
            "  scope.notice('safe');\n"
            "  const t = setInterval(() => {}, 1000);\n"
            "  clearInterval(t);\n"
            "  el.innerHTML = ''; // harness-allow: TS-XSS-01 -- clearing trusted empty container\n"
            "}\n",
            encoding="utf-8",
        )
        res_ok = _run(["node", str(TS_CHECK), "--roots", str(good_ts)])
        assert res_ok.returncode == 0, f"Expected good.ts to pass, got:\n{res_ok.stdout}\n{res_ok.stderr}"


def test_integrity() -> None:
    res = _run([sys.executable, str(INT_CHECK)])
    assert res.returncode == 0, f"Integrity check failed:\n{res.stdout}\n{res.stderr}"


def main() -> int:
    test_python_rules()
    test_ts_rules()
    test_integrity()
    print("OK [harness-selftest]: all Python AST, TypeScript, escape-hatch, and integrity self-tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
