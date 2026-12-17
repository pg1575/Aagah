#!/usr/bin/env bash
# Run every browser check against a running Aagah (see qa/README.md). Stops at the first script that fails.
set -euo pipefail
cd "$(dirname "$0")/browser"
export QA_BASE="${QA_BASE:-http://localhost:8000}" QA_OUT="${QA_OUT:-$(pwd)/../../qa-out}"
for s in gl_contexts map_and_plan map_clicks map_switch journey alerts safety admin_reports csp hindi photos; do
  echo "== $s"
  out=$(python3 "$s.py" 2>&1) || { echo "$out"; echo "FAILED: $s"; exit 1; }
  echo "$out" | tail -4
  if echo "$out" | grep -q '^FAIL'; then echo "$out" | grep '^FAIL'; echo "FAILED: $s"; exit 1; fi
done
echo "All browser checks passed."
