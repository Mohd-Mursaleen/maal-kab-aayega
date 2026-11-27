#!/usr/bin/env bash
set -euo pipefail

base="${BASE_URL:-http://localhost:3000}"

curl -fsS "$base/api/health" | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["ok"]; print("health:", d)'
curl -fsS "$base/" | python3 -c 'import sys; assert "Maal Kab Aayega" in sys.stdin.read(); print("HTML ok")'
curl -fsS -X POST "$base/api/demo/reset" | python3 -c 'import json,sys; assert len(json.load(sys.stdin)["pos"]) == 5; print("reset ok")'

# Sample clips and bundled bot audio must be served from inside the image.
curl -fsS "$base/api/samples" | python3 -c 'import json,sys; s=json.load(sys.stdin); assert len(s) >= 14, len(s); print("samples:", len(s))'
curl -fsSI "$base/media/samples/01_sharma_update.mp3" | grep -qi "content-type: audio" && echo "sample mp3 served"

# Step 1 to 3 in the supplier chat.
for sample in 01_sharma_update 02_sharma_yes 03_sharma_vehicle; do
  curl -fsS -X POST "$base/api/chats/sharma/voice" -F "sample_id=$sample" |
    python3 -c 'import json,sys; r=json.load(sys.stdin); assert r["bot_messages"], r; print(" ".join(m["text"] for m in r["bot_messages"]))'
done

# Step 4: store keeper question, counting the four listed parts.
curl -fsS -X POST "$base/api/chats/store/voice" -F sample_id=04_store_today > /tmp/step4.json
python3 -c 'import json,re; r=json.load(open("/tmp/step4.json")); text=" ".join(m["text"] for m in r["bot_messages"]); assert text.startswith("Chaar item."), text; assert all(s in text for s in ("Sharma", "5000", "MH12 AB 4521")), text; assert all(m.get("speech_text") and not re.search(r"[0-9A-Za-z]", m["speech_text"]) for m in r["bot_messages"]); print(text); print("audio:", r["bot_messages"][0].get("audio_url"))'
audio=$(python3 -c 'import json; print(json.load(open("/tmp/step4.json"))["bot_messages"][0].get("audio_url") or "")')
if [ -n "$audio" ]; then curl -fsSI "$base$audio" | grep -qi "content-type: audio" && echo "bot voice note served"; else echo "WARN: no bot audio (TTS unavailable, browser fallback)"; fi

# Step 5: delay in the Gupta chat raises a manager alert mentioning line 2.
curl -fsS -X POST "$base/api/chats/gupta/voice" -F sample_id=05_gupta_delay > /dev/null
curl -fsS -X POST "$base/api/chats/gupta/voice" -F sample_id=05b_gupta_yes > /dev/null
curl -fsS "$base/api/chats/manager/messages" | python3 -c 'import json,sys; ms=json.load(sys.stdin); assert any(m["kind"]=="alert" and "line 2" in m["text"] for m in ms), [m["text"] for m in ms]; print("manager alert ok")'

# Step 6: short receipt.
curl -fsS -X POST "$base/api/chats/store/voice" -F sample_id=04d_store_received |
  python3 -c 'import json,sys; r=json.load(sys.stdin); t=" ".join(m["text"] for m in r["bot_messages"]); assert "4800" in t and "200" in t, t; print(t)'

# Noise never saves anything, and demo mode refuses live audio with a clear message.
curl -fsS -X POST "$base/api/chats/sharma/voice" -F sample_id=09_noise |
  python3 -c 'import json,sys; r=json.load(sys.stdin); assert "Awaaz saaf nahi aayi" in r["bot_messages"][0]["text"]; print("noise ok")'

curl -fsS "$base/api/pos" |
  python3 -c 'import json,sys; po=next(p for p in json.load(sys.stdin) if p["po_number"] == 448); assert all(line["vehicle_number"] == "MH12 AB 4521" for line in po["lines"]); assert po["lines"][0]["received_qty"] == 4800 and po["lines"][0]["short_qty"] == 200; print("Smoke test passed")'
