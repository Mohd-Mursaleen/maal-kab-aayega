#!/usr/bin/env bash
# Manual integration check: real Whisper uploads + Groq extraction. Never run in CI.
set +x
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
if [[ -f ./.env ]]; then
  set -a; . ./.env; set +a
fi
if [[ -z "${GROQ_API_KEY:-}" ]]; then
  echo 'GROQ_API_KEY is required for this manual live check.' >&2
  exit 1
fi

python="$repo_root/backend/.venv/bin/python"
scratch="$(mktemp -d "${TMPDIR:-/tmp}/mka-live.XXXXXX")"
server_pid=''
cleanup() {
  if [[ -n "$server_pid" ]]; then
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
  fi
  rm -rf "$scratch"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

export DB_PATH="$scratch/live.db" TTS_DISABLED=1 DEMO_TODAY=2026-11-27
export PYTHONPATH="$repo_root/backend"
"$python" - <<'PY'
import socket
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 3011))
PY
"$python" -m uvicorn app.main:app --host 127.0.0.1 --port 3011 >"$scratch/server.log" 2>&1 &
server_pid=$!
"$python" - "$server_pid" <<'PY'
import os
import sys
import time
import httpx

for attempt in range(100):
    os.kill(int(sys.argv[1]), 0)
    try:
        response = httpx.get('http://127.0.0.1:3011/api/health', timeout=1)
        response.raise_for_status()
        assert response.json()['demo_mode'] is False
        break
    except httpx.HTTPError:
        time.sleep(0.1)
else:
    raise SystemExit('Live server did not become ready on port 3011.')
PY

failed=0
step=0
while IFS=: read -r chat sample expected; do
  if (( step > 0 )); then sleep 8; fi
  step=$((step + 1))
  curl -fsS --max-time 90 -X POST "http://127.0.0.1:3011/api/chats/$chat/voice" \
    -F "audio=@backend/media/samples/$sample.mp3;type=audio/mpeg" >"$scratch/result.json"
  if ! "$python" - "$scratch/result.json" "$chat" "$sample" "$expected" <<'PY'
import json
import os
import sys
from pathlib import Path
from app import db, handlers, samples

with open(sys.argv[1]) as stream:
    result = json.load(stream)
extraction = result['extraction']
stt_confidence = json.loads(result['user_message']['meta_json'])['stt_confidence']
transcripts_file = os.getenv('MKA_WHISPER_TRANSCRIPTS')
if transcripts_file:
    target = Path(transcripts_file).expanduser()
    entries = json.loads(target.read_text()) if target.exists() else []
    entries.append({
        'iteration': int(os.getenv('MKA_LIVE_ITERATION', '1')),
        'chat_id': sys.argv[2], 'sample_id': sys.argv[3],
        'transcript': result['user_message']['transcript'],
        'source': result['source'], 'stt_confidence': stt_confidence,
        'extraction': extraction,
        'replies': [message['text'] for message in result['bot_messages']],
    })
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + '\n')
print(f'{sys.argv[2]}/{sys.argv[3]}')
print(f"  transcript: {result['user_message']['transcript']}")
print(f"  source={result['source']} intent={extraction['intent']} "
      f"confidence={extraction['confidence']:.2f} stt_confidence={stt_confidence:.2f} "
      f"latency_ms={result['latency_ms']}")
for message in result['bot_messages']:
    print(f"  {message['chat_id']}: {message['text']}")
# Replay manifest transcripts into a separate, keyless DB to verify reply parity.
os.environ['GROQ_API_KEY'] = ''
os.environ['DB_PATH'] = os.path.join(os.path.dirname(sys.argv[1]), 'demo.db')
db.init_schema()
reference = handlers.handle_turn(sys.argv[2], samples.get_sample(sys.argv[3])['transcript'])
assert result['source'] == 'whisper', 'Audio did not go through Whisper'
assert extraction['intent'] == sys.argv[4], (
    f"Expected intent {sys.argv[4]}; actual={extraction['intent']}"
)
actual_replies = [message['text'] for message in result['bot_messages']]
expected_replies = [message['text'] for message in reference['bot_messages']]
assert actual_replies == expected_replies, (
    f'Live replies differ from the no-key manifest path: '
    f'actual={actual_replies!r}; expected={expected_replies!r}'
)
PY
  then failed=1; fi
done <<'STEPS'
sharma:01_sharma_update:supplier_update
sharma:02_sharma_yes:confirm_yes
sharma:03_sharma_vehicle:missing_info
store:04_store_today:question_today
gupta:05_gupta_delay:delay
gupta:02_sharma_yes:confirm_yes
store:04d_store_received:received
sharma:09_noise:unclear
patel:08_two_pos:supplier_update
STEPS

if (( failed )); then
  echo 'Live check failed: intent or reply parity check failed.'
  exit 1
fi
echo 'Live check passed (9 real audio uploads; replies match the no-key path).'
