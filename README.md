# Maal Kab Aayega

Factories in India chase purchase orders on WhatsApp through supplier voice notes in Hindi/Hinglish. Maal Kab Aayega listens to those voice notes, updates PO status, confirms back by voice, and answers the store keeper's spoken questions.

The FastAPI backend tracks supplier updates, confirmations, delays, vehicles, invoices and receipts in SQLite. The React UI is still the scaffold. Every sample works without an API key, using deterministic Hindi/Hinglish extraction.

Run: `docker compose up`, then open http://localhost:3000.

`.env` is optional. The app starts without secret keys and runs in demo mode by default. See `.env.example` for available settings.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | Empty | Optional; enables Whisper transcription and LLM extraction. Failed/unclear LLM responses fall back to rules. |
| `DEMO_TODAY` | `2026-11-27` | Initial/reset business day; persisted in SQLite and advanced by simulate-tomorrow. All business logic uses this date. |
| `DB_PATH` | `backend/data/mka.db` | SQLite file; default is resolved from the backend directory, independent of working directory. |
| `GROQ_LLM_MODEL` | `openai/gpt-oss-120b` | Groq JSON extraction model (8-second request timeout). |
| `GROQ_STT_MODEL` | `whisper-large-v3` | Groq Hindi transcription model (60-second request timeout). |
| `TTS_VOICE` | `hi-IN-SwaraNeural` | Lazy edge-tts voice; MP3s cached in `backend/media/tts/`. |
| `TTS_DISABLED` | `0` | Set `1` to skip network speech synthesis; text and browser speech fallback still work. |
| `PORT` | `3000` | Documents the default port for local tooling. Docker serves and exposes port 3000. |
| `FRONTEND_DIST` | `../frontend/dist` | Frontend build directory, resolved relative to `backend/`. Native backend override; Docker uses the default. |

The backend serves a minimal product page if the frontend has not been built yet.

Native backend: `cd backend && .venv/bin/uvicorn app.main:app --port 3000`. Data seeds on first startup. Sample audio files will be generated later; missing MP3s do not prevent sample transcripts from working.

API (JSON errors use `{"error":"message"}`):

| Method / path | Result / input |
| --- | --- |
| `GET /api/health` | `ok`, `demo_mode`, persisted `demo_today`, `version` |
| `GET /api/state` | Factory, demo date/mode, chats with last message/unread count, POs with lines, manager pinned summary |
| `GET /api/pos` | PO board; lines include quantities, dates, status, vehicle, invoice note/status and receipt/shortage quantities |
| `GET /api/chats/{id}/messages` | Messages oldest first; `meta_json` is a JSON-encoded string |
| `POST /api/chats/{id}/voice` | Multipart: `sample_id` **or** `audio`; optional `transcript_override`. Returns `user_message`, `bot_messages`, `extraction`, `pos_changed`, `latency_ms`, `source` |
| `POST /api/chats/{id}/text` | `{"text":"PO 448 ka maal kal niklega"}`; same response, `source=typed` |
| `GET /api/samples` | Manifest with exact transcripts, filenames, steps, chat IDs and voices |
| `POST /api/demo/reset` | Destructively restore the demo seed and clear pending conversations; return state |
| `POST /api/demo/simulate-tomorrow` | Advance the stored business day, mark overdue lines, refresh summary; return state |

Example: `curl -X POST localhost:3000/api/chats/sharma/voice -F sample_id=01_sharma_update`, then confirm with `sample_id=02_sharma_yes`. Only confirmation persists a proposed dispatch (a conflicting date replaces an already confirmed date directly and alerts the manager). `bot_messages` includes replies in the originating chat **and** any generated manager alerts; use each message's `chat_id` to route it. Alert/pinned/system kinds retain their meaning; spoken replies have an optional `audio_url`. Media is served under `/media/`.

Live audio needs a Groq key, is capped at 25 MB and 180 seconds inclusive, and supports webm/ogg/mp4/m4a/mp3/wav. ffprobe/ffmpeg (included in Docker) validate compressed duration and convert recordings to mono 16 kHz WAV. WAV duration also works without ffmpeg. `sample_id` always uses the manifest unless `live=1`, a key and its audio file are all present. `transcript_override` works without a key, including without an attached recording.

The seed contains POs 448, 451, 452, 455 and 456. Delay alerts count calendar days: November 27 → November 30 is **teen din** (three days). Unread is currently a count of non-pinned bot messages; no read-receipt API exists yet. User message timestamps use UTC wall time for display only.

Tests: `cd backend && PYTHONPATH=. .venv/bin/python -m pytest tests -q`. Tests isolate SQLite, disable TTS and remove the API key; provider behavior is tested with mocks. With the server running, `bash scripts/smoke.sh` resets the demo and verifies health, HTML, confirmation, vehicle capture and the storekeeper's answer. No jq required.
