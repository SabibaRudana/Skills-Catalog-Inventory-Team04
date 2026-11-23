#!/usr/bin/env bash
# run.sh — starts the server. Run ./setup.sh once before this.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/backend"
source .venv/bin/activate

echo "Open http://127.0.0.1:8000"
# --reload-dir restricts auto-reload to app/, so changes inside .venv/
# (pip installs, bytecode cache files, etc.) never trigger a reload loop.
uvicorn app.main:app --reload --reload-dir app
