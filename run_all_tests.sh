#!/usr/bin/env bash
# Runs every test layer of AgriSetu AI. Usage:  ./run_all_tests.sh [--slow] [--postgres URL]
# (--postgres needs an existing, EMPTY database, e.g. createdb agrisetu_test)
# Needs: python deps (ml/requirements.txt, backend/requirements.txt), node deps (mobile: npm install),
#        playwright chromium for the e2e step (python -m playwright install chromium), poppler-utils (pdftotext).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
SLOW=0; PG_URL=""
while [[ $# -gt 0 ]]; do case "$1" in --slow) SLOW=1; shift;; --postgres) PG_URL="$2"; shift 2;; *) shift;; esac; done

echo "== 1. AI engine (ml) =="
cd "$ROOT/ml" && python -m pytest -q
[[ $SLOW == 1 ]] && python -m pytest -q -m slow -o addopts=""        # retrains both models (~4 min)

echo "== 2. Backend (SQLite) =="
cd "$ROOT/backend" && python -m pytest -q
if [[ -n "$PG_URL" ]]; then echo "== 2b. Backend (PostgreSQL) =="; TEST_DATABASE_URL="$PG_URL" python -m pytest -q; fi

echo "== 3. Mobile static checks =="
cd "$ROOT/mobile" && npx tsc --noEmit && npx eslint src
EXPO_PUBLIC_API_URL=http://localhost:8030 npx expo export --platform web --output-dir dist >/dev/null

echo "== 4. End-to-end (browser) =="
TMP="$(mktemp -d)"
( cd "$ROOT/backend" && DATABASE_URL="sqlite:///$TMP/e2e.db" JWT_SECRET="e2e-secret-key-long-enough-for-hs256-xx" \
  UPLOAD_DIR="$TMP/up" uvicorn app.main:app --port 8030 >"$TMP/be.log" 2>&1 & echo $! > "$TMP/be.pid" )
python "$ROOT/mobile/e2e/spa_server.py" "$ROOT/mobile/dist" 8081 >"$TMP/spa.log" 2>&1 & echo $! > "$TMP/spa.pid"
sleep 10
python "$ROOT/mobile/e2e/app.e2e.py" "$TMP" || { kill "$(cat "$TMP/be.pid")" "$(cat "$TMP/spa.pid")"; exit 1; }
kill "$(cat "$TMP/be.pid")" "$(cat "$TMP/spa.pid")"
echo "ALL TEST LAYERS PASSED"
