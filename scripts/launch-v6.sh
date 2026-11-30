#!/usr/bin/env bash
set -euo pipefail

repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
port="${1:-3037}"
run_dir="$(mktemp -d "${TMPDIR:-/tmp}/munshi-v6.XXXXXXXX")"

unset GROQ_API_KEY SARVAM_API_KEY
export TTS_DISABLED=1 EDGE_TTS_FALLBACK=0 PYTHONDONTWRITEBYTECODE=1 DEMO_TODAY=2026-11-27
export DB_PATH="$run_dir/demo.db" FRONTEND_DIST="$run_dir/dist"

npm --prefix "$repo/frontend" run build -- --outDir "$FRONTEND_DIST"
cd "$repo/backend"
python3 -c 'from app import db; db.init_schema(scenario="v6")'

printf 'Munshi home: http://127.0.0.1:%s/\nDemo data: %s\n' "$port" "$DB_PATH"
exec python3 -m uvicorn app.main:app --host 127.0.0.1 --port "$port"
