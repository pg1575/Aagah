#!/usr/bin/env bash
# Update, build and start Aagah on your computer. Run it from anywhere:  ./run-local.sh
# (from the Aagah folder) or  bash /path/to/Aagah/run-local.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
echo "== Getting the latest code"
# files the build writes for itself must never block an update
git checkout -- web/tsconfig.tsbuildinfo 2>/dev/null || true
if ! git pull --ff-only; then
  echo
  echo "Could not update. 'git status' shows which files you changed on this computer."
  echo "To throw those changes away and update:  git stash && ./run-local.sh"
  exit 1
fi
echo "== Building the web app"
( cd web && npm ci --no-audit --no-fund && npm run build )
echo "== Starting the server"
cd api
if [ ! -d .venv ]; then
  PY="$(command -v python3.12 || command -v /opt/homebrew/bin/python3.12 || command -v python3)"
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt
echo "== Open http://localhost:8000  (version $(git rev-parse --short HEAD) — the same code shows at the bottom of every page)"
exec uvicorn aagah_api.main:app --port 8000
