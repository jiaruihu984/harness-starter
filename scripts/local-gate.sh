#!/usr/bin/env bash
# Local verification gate. `--fast` before saying "done", no flag before pushing.
# All logic lives in harness/checks/gate.py so every platform runs the same gate.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
exec "$PY" "$REPO_ROOT/harness/checks/gate.py" "$@"
