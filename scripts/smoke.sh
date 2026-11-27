#!/usr/bin/env bash
set -euo pipefail

base="${BASE_URL:-http://localhost:3000}"

curl -fsS "$base/api/health" | python3 -c 'import json,sys; assert json.load(sys.stdin)["ok"]'
curl -fsS "$base/" | python3 -c 'import sys; assert "Maal Kab Aayega" in sys.stdin.read()'
curl -fsS -X POST "$base/api/demo/reset" | python3 -c 'import json,sys; assert len(json.load(sys.stdin)["pos"]) == 5'

for sample in 01_sharma_update 02_sharma_yes 03_sharma_vehicle; do
  curl -fsS -X POST "$base/api/chats/sharma/voice" -F "sample_id=$sample" |
    python3 -c 'import json,sys; result=json.load(sys.stdin); assert result["bot_messages"], result'
done

curl -fsS -X POST "$base/api/chats/store/voice" -F sample_id=04_store_today |
  python3 -c 'import json,sys; result=json.load(sys.stdin); text=" ".join(m["text"] for m in result["bot_messages"]); assert all(s in text for s in ("Sharma", "5000", "MH12 AB 4521")), text; print(text)'

curl -fsS "$base/api/pos" |
  python3 -c 'import json,sys; po=next(p for p in json.load(sys.stdin) if p["po_number"] == 448); assert all(line["vehicle_number"] == "MH12 AB 4521" for line in po["lines"]); print("Smoke test passed")'
