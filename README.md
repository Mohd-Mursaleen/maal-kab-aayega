# Maal Kab Aayega

Factory PO tracking from Hindi and Hinglish WhatsApp voice notes. Built for the Wispr x Scaler hackathon (theme: India runs on voice).

Open `/` for the self-playing story: start once, then watch real sample requests become read-backs, confirmed PO updates, manager alerts and a short receipt. Open `/play` for one-phone free play with a chat switcher and a collapsible PO board.

## The problem

Factories chase purchase orders on WhatsApp.\
Suppliers send Hindi and Hinglish voice notes.\
Nobody types those updates into Excel or an ERP, so the store keeper never knows what is coming.

## Why voice

Suppliers are on trucks and shop floors. They will not stop to type a structured update. Voice notes are already how they work.

The factory should be able to speak a question, too. Asking “Sharma ka maal kab aayega?” is faster than opening a dashboard and finding the right order.

## What the demo does

At `/`, click **Start demo**. Auto starts **ON**. The nine chapters show the messy purchase WhatsApp inbox, a supplier update, the bot's read-back, confirmation, vehicle and bill details, the store keeper's question, a confirmed delay and manager alert, the morning summary and short receipt, then all five POs. The closing board holds for five seconds before playback ends.

Every scripted supplier or store message goes to the real voice API using its bundled sample; bot text, audio, alerts and board state come from the API. Decorative inbox messages and photos set the scene. The store answer keeps the backend's “Chaar item” wording and shows its four item lines across three POs, with actual arrival dates.

### Story controls and UI

The fixed 1600×900 presentation has a left narration rail with English and Hinglish chapter captions, extracted detail chips and live rolling subtitles. The right area shows one or two enlarged phones, or a phone and the PO board. The final board shows all five POs. Phone timestamps use the scene's 10:42; `/play` keeps actual message times.

- **Pause / Resume** stops and continues both audio and story waits. **Space** pauses/resumes while Auto is on; with Auto off, Space advances.
- **← / →** go back/next, **A** toggles Auto, and **R** restarts. Shortcuts work after clicking controls; typing fields and the live mic dialog keep their own keys.
- Next finishes accepted API writes before advancing; Back shows a saved chapter without resending a turn. Restart waits for pending writes, then resets the demo.
- **Speak it yourself** needs a configured Groq key, browser microphone permission and localhost or HTTPS. It is available on input chapters. Opening it pauses immediately, before recording or the automatic sample send. Hold to record, release to send; closing cancels an unfinished recording. A live submission uses the same API and leaves Auto off so the presenter reviews the reply before continuing. Without a key, use the bundled samples.
- Live subtitles show a rolling window of up to twelve words with the current word highlighted. Real audio plays first. If a clip fails, an installed `hi-IN` browser voice reads it; transcript timing is used when no Hindi voice is available. Browser voices and autoplay vary by device.

### Manual demo at `/play`

Free play has **one phone**. Tap the back arrow in its chat header to return to the chat list, then choose Sharma Fasteners, Gupta Steel, Maal Kab Aayega (the store keeper's chat) or Purchase Manager. Open **Samples** in a chat to send a clip; use **PO board** to open the board drawer. Reset demo, Simulate tomorrow, sample playback, microphone recording and the keyboard text fallback remain available here.

Press Reset demo first. These are the actual replies from the no-key flow, starting on November 27, 2026. Send the clips in this order. The board changes after confirmation; a later conflicting date updates an already confirmed dispatch directly.

### 1. Hear a supplier update

In `/play`, open Sharma Fasteners. Send Supplier update (`01_sharma_update`). The bot reads back the quantities and dates before saving anything.

> PO 448: 5000 nut kal subah, 2000 washer parso (due 28 se late). Sahi hai?

### 2. Confirm the update

In the same chat, send Confirm (haan) (`02_sharma_yes`).

> Theek hai, save kar diya. Gaadi number aur bill kab bhejoge?

The Purchase Manager chat also gets this alert:

> Sharma Fasteners ka washer ek din late hai. Supplier ko call karun?

### 3. Add the vehicle and bill promise

In Sharma Fasteners, send Vehicle + bill (`03_sharma_vehicle`). Both PO lines now show the vehicle. The bill stays pending because a promise to send it is not an invoice.

> Gaadi MH12 AB 4521 note kar li, bill shaam ko. Dhanyavaad.

### 4. Ask the store keeper's questions

Switch to Maal Kab Aayega (Store keeper). Send Aaj kaunsa maal? (`04_store_today`). This answer includes overdue goods and arrivals through the day after tomorrow.

> Chaar item. Gupta Steel ke 2 ton coil aaj. Sharma Fasteners ke 5000 nut kal subah, gaadi MH12 AB 4521. Sharma Fasteners ke 2000 washer late, parso, gaadi MH12 AB 4521. Patel Packaging ke 800 carton parso.

Send Sharma ka maal? (`04b_store_sharma`).

> Sharma Fasteners: 5000 nut kal subah, gaadi MH12 AB 4521. 2000 washer parso, late.

Send Bill pending? (`04c_store_bill`).

> PO 451 (Gupta), PO 448 (Sharma), PO 455 (Patel), PO 452 (Gupta), PO 456 (Patel) ka bill pending hai.

### 5. Confirm a supplier delay

Switch to Gupta Steel. Send Coil delay (`05_gupta_delay`).

> PO 451: 2 ton coil Monday ko (due 27 se late). Sahi hai?

Send Confirm (haan) (`05b_gupta_yes`).

> Theek hai, save kar diya. Gaadi number aur bill kab bhejoge?

The Purchase Manager gets this alert. November 30 is three calendar days after November 27.

> Gupta Steel ka coil teen din late hai, Monday ko line 2 ruk sakti hai. Supplier ko call karun?

### 6. Record a short receipt

In Maal Kab Aayega (Store keeper), send Maal aa gaya (`04d_store_received`). The board shows 4,800 received and a red “200 short” chip.

> PO 448 ke 4800 nut receive. 200 nut short hai, Sharma ko bata doon?

The Purchase Manager also gets:

> PO 448 (Sharma Fasteners): 200 nut short receive hua.

Press Simulate tomorrow to advance the business date to November 28. The manager's pinned summary changes its due and delayed lists. Its bill line stays `Bill pending: 451, 448, 455, 452, 456`, because nothing has been invoiced. A pending bill remains listed even after the goods arrive.

### Failure cases handled

Use Reset demo before trying an independent case.

| Case | How to try it | What happens |
| --- | --- | --- |
| Unclear audio | Sharma: `09_noise` | “Awaaz saaf nahi aayi, ek baar phir bolna?” No PO change. |
| Quantity correction | Sharma: `01_sharma_update`, then `02b_sharma_no` before confirming | “PO 448: 3000 nut kal subah, 2000 washer parso (due 28 se late). Sahi hai?” Another confirmation is required. |
| Missing PO | Gupta: `07_no_po`, then `07b_gupta_pick` | “Kaunsa wala, 451 ya 452?” The spoken “451 wala.” restores the saved update and reads back “PO 451: 2 ton coil kal (due 27 se late). Sahi hai?” on a fresh demo. If an existing dispatch date conflicts, the conflict path applies. |
| Conflicting date | Sharma: `01_sharma_update`, `02_sharma_yes`, then `10_sharma_conflict` | “Pehle 29 bola tha, ab 30. Note kar liya.” The date changes and the manager gets delay and date-change messages. |
| Off-topic note | Sharma: `06_offtopic` | “Message purchase manager ko bhej diya.” The manager receives “Sharma Fasteners: Sir, payment kab aayega?” |
| Two POs in one note | Patel: `08_two_pos`, then `08b_patel_yes` | “PO 455: 800 carton kal; PO 456: 300 carton parso. Sahi hai?” Confirmation saves both POs with their own dates, vehicle and bill details. |
| Short receipt | Follow the six steps above | The bot records 4,800 against 5,000, shows the 200 shortage and alerts the manager. |
| Microphone blocked | Deny the browser's microphone permission | The chat explains how to allow the mic and keeps sample clips available. The keyboard button offers a text fallback. |

The “call” and “notify” questions are prompts. This demo does not place calls or send supplier notifications outside the web app.

## Quick start

From the repository root:

```sh
docker compose up
```

Open http://localhost:3000 for the story and click **Start demo** (Auto ON), or http://localhost:3000/play for manual one-phone free play. No `.env` or API key is needed. The mode badge reads exactly `demo mode (no API key)`. Bundled sample transcripts make the walkthrough repeatable, and bundled Hindi bot MP3s play the common replies.

For live microphone transcription, copy `.env.example` to `.env`, replace the placeholder with your Groq key, then start Compose again. The badge reads `live: Whisper + LLM` when a key is present. Sample clips still use their saved transcripts; their extraction uses the live LLM when a key is configured.

Microphone recording needs localhost or HTTPS and browser permission. Hold the mic with a mouse and release to send. On touch screens or with the keyboard, tap to start and tap again to send. Recording stops at three minutes.

For native development, install Python 3.12+, Node.js compatible with the pinned Vite version, and ffmpeg with ffprobe. Then run:

```sh
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
cd frontend
npm ci
npm run build
cd ..
backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 3000
```

FastAPI serves `frontend/dist` at http://localhost:3000. In another terminal, `cd frontend && npm run dev` starts Vite with API and media proxies to port 3000.

The native backend reads environment variables, not the `.env` file itself. To use that file in your native shell before starting the backend:

```sh
set -a
. ./.env
set +a
```

## Demo mode vs live mode

| Part | Demo mode, no key | Live mode, key configured |
| --- | --- | --- |
| Sample transcription | Transcript from `manifest.json` | Same saved transcript; the diagnostic API option `live=1` can send sample audio to Whisper. |
| Microphone transcription | The API asks you to use a sample clip. | Groq `whisper-large-v3`, with a Hindi and Roman Hinglish vocabulary prompt. |
| Extraction | Always local rules. | Groq `openai/gpt-oss-120b`; failed, invalid or unclear results fall back to rules. |
| PO updates | SQLite state machine, confirmation and alerts. | Same state machine. |
| Bot speech | Bundled Sarvam MP3s, then edge-tts for other text, then browser speech. | Bundled MP3s first; uncached replies use Sarvam when `SARVAM_API_KEY` is set, then edge-tts, then browser speech. |

Browser autoplay rules can require a tap. Hindi browser speech depends on the voices installed on the device. Replies remain readable if audio is unavailable.

Every text sent to a voice (bundled clips, live Sarvam, edge-tts and the browser fallback) first passes through `backend/app/speech.py`, a deterministic normaliser that rewrites it in Devanagari with numbers spoken the Hindi way: "PO 448" becomes "पी ओ चार सौ अड़तालीस", "5000 nut" becomes "पाँच हज़ार नट", "6x6" becomes "छह बाई छह", vehicle plates are read letter by letter with the digits in pairs ("एम एच बारह, ए बी, पैंतालीस इक्कीस") and dates become ordinals ("अट्ठाईस तारीख"). Chat bubbles and transcripts keep digits so they stay readable; the manifest stores the exact spoken form as `speech_text`. Spoken Hindi numbers coming back from Whisper (Roman or Devanagari, e.g. "chaar sau adtaalis", "चार हजार आठ सौ") are folded back to digits before extraction.

Hindi voice is Sarvam Bulbul v3, with named voices per character: `ritu` for every bot reply and manager alert, `kabir` for Sharma, `amit` for Gupta, `rohan` for Patel and `aditya` for the store keeper. These character-fit choices are provisional and have not been assessed by listening. All demo speech clips are pre-generated and included in the repository; the unclear-audio sample remains a noise clip. Bundled replies work without a key or a speech service. Live microphone replies reuse a bundled clip when the text matches; other replies use Sarvam when its key is set, then edge-tts, then the browser voice. Sarvam is a hosted API with free credits: credit exhaustion, pricing changes, rate limits and outages can affect live synthesis.

## Architecture

```text
Browser WhatsApp-style UI
  -> FastAPI
  -> STT: Groq whisper-large-v3 or bundled sample transcript
  -> Extractor: Groq openai/gpt-oss-120b with rule-based fallback
                always rule-based without a key
  -> PO state machine: SQLite
  -> Reply text
  -> TTS: bundled Sarvam Bulbul v3 MP3 cache
          Sarvam for new text when configured, then edge-tts hi-IN-SwaraNeural
  -> Browser playback, with speechSynthesis fallback
```

TTS runs after the database transaction. Cache misses share a six-second synthesis budget per turn, including turns that produce manager alerts. Cache hits need no speech service request. Sarvam rate limits retry at most twice with backoff within that budget. Generated WAVs become 64 kbps mono MP3s through ffmpeg; without ffmpeg, live Sarvam audio is cached and served as WAV. `/api/health` reports `tts` as `sarvam`, `edge` or `browser` for the configured live synthesis path, independently of bundled clips.

File layout:

- `backend/app/main.py`: API routes, uploads and frontend/media serving.
- `backend/app/stt.py`: recording validation, audio conversion and Groq transcription.
- `backend/app/extractor.py` and `llm.py`: local extraction and optional Groq extraction.
- `backend/app/handlers.py`: confirmations, corrections, questions, receipts and summaries.
- `backend/app/db.py`: SQLite schema, demo seed and persisted business date.
- `backend/app/tts.py`: speech generation, timeout and cache lookup.
- `backend/media/samples/`: bundled clips and ordered manifest.
- `backend/media/tts/`: bundled bot speech and any later cached replies.
- `backend/scripts/prebuild_tts.py`: replays the no-key demo in a temporary database and builds the speech cache.
- `backend/scripts/gen_samples_sarvam.py`: regenerates character voice notes and verifies their duration and volume, preserving the noise clip.
- `backend/tests/`: isolated backend tests with speech generation disabled.
- `frontend/src/`: React phones, sample sheet, recording, audio playback and PO board.
- `scripts/` and `.github/workflows/ci.yml`: smoke checks, manual live checks and CI.

## Environment variables

These are all the variables in `.env.example`. None is required for the bundled demo.

| Variable | Default without an override | Meaning | Required or optional |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | Empty | Enables live microphone transcription and LLM extraction. Replace the example placeholder with a real key. | Optional; required for live mode. |
| `GROQ_LLM_MODEL` | `openai/gpt-oss-120b` | Groq JSON extraction model; requests have an eight-second timeout. | Optional. |
| `GROQ_STT_MODEL` | `whisper-large-v3` | Groq speech-to-text model; requests have a 60-second timeout. | Optional. |
| `SARVAM_API_KEY` | Empty | Enables Sarvam Bulbul v3 for uncached Hindi replies. Bundled demo clips need no key. | Optional; Compose forwards it. |
| `EDGE_TTS_FALLBACK` | `1` | Set to `0` to disable the optional edge-tts fallback (`hi-IN-SwaraNeural`). Bundled clips and configured Sarvam remain available. | Optional native override. |
| `TTS_DISABLED` | `0` | Set to `1` to skip backend TTS, including cache lookup. Browser speech fallback remains available. Tests set this to `1`. | Optional. |
| `DEMO_TODAY` | `2026-11-27` | Business date on initial seed and reset. Simulate tomorrow advances the stored date. | Optional; Compose forwards it. |
| `PORT` | `3000` in the example | Documents the port. The app does not read this setting; Compose exposes 3000 and native uvicorn uses `--port`. | Optional. |
| `FRONTEND_DIST` | `../frontend/dist` | Frontend build path relative to `backend/`. | Optional native override; Compose uses the default. |

## Dependencies and risks

| Dependency | Use | Risk and fallback |
| --- | --- | --- |
| Groq Whisper | Live Hindi and Hinglish transcription. | A free tier is available with request and audio limits. Service outages and rate limits can fail live transcription; the API returns an error and sample clips remain available. See [Groq's limits](https://console.groq.com/docs/rate-limits). |
| Groq LLM | Live structured PO extraction. | The listed free-tier limit for `openai/gpt-oss-120b` is 8,000 tokens per minute. Bursts can exceed it. Rate limits, invalid output and request failures fall back to local rules. Limits can change; check [Groq's current table](https://console.groq.com/docs/rate-limits). |
| Sarvam Bulbul v3 | Hindi bot speech and named voices in bundled samples. | Hosted API with free credits; future cost and availability are not guaranteed. Bundled clips need no API; live failures fall back to edge-tts, then browser speech. |
| edge-tts | Hindi bot speech through a free Microsoft endpoint. | This is an unofficial client, so the endpoint could change or stop working. Prebuilt replies need no endpoint; other failures fall back to browser speech. |
| SQLite | Local PO and conversation state. | One database and short serialized transactions suit this demo. There is no multi-instance coordination or production backup setup. Docker keeps the database in a named volume. |
| React | Phone UI and PO board. | Needs a modern browser. Microphone APIs, codecs, autoplay and installed Hindi voices vary by browser. Samples and visible transcripts keep the walkthrough usable. |
| FastAPI | HTTP API and static files. | Runs as one uvicorn service here. There is no authentication or production deployment hardening. |

## Tests

Frontend story checks:

```sh
cd frontend
npm run build
node scripts/check-story.mjs
node scripts/check-story-api.mjs
```

The API check requires an isolated app on port **3012** with its own temporary `DB_PATH`, no provider keys, `TTS_DISABLED=0` and `EDGE_TTS_FALLBACK=0`; it resets that database. It refuses port 3000. It verifies seven real voice turns, all five POs, the manager alert, 200 short, all four arrival lines, audio URLs and both SPA routes. Do not point it at a presenter's session.

The local runner checks cover next/back, pause/resume, restart ordering, focused-button keyboard shortcuts, live overrides, Hindi browser speech fallback and rolling subtitles. Its timing audit verifies the audio manifest against local file hashes and `ffprobe` durations, then adds all scripted/implicit waits, the final five-second hold, measured isolated API time and a scheduling allowance. Refresh the manifest with `node scripts/check-story-api.mjs --write-timing` after bundled audio changes. This is a deterministic estimate, not browser wall-clock evidence: confirm the full hands-free run is at most 165 seconds and review settled chapters at 1440×900 and 1920×1080 in Chromium.

The backend suite covers PO selection, supplier ETA wording, pending bills across simulated dates, the shared TTS timeout and Sarvam synthesis, caching and fallbacks. Tests isolate SQLite, remove API keys and keep `TTS_DISABLED=1` except for mocked provider checks.

```sh
cd backend
PYTHONPATH=. TTS_DISABLED=1 .venv/bin/python -m pytest tests -q
```

With a native server running on port 3000, run this from the repository root:

```sh
bash scripts/smoke.sh
```

It resets the demo and checks health, product HTML, supplier confirmation, vehicle capture and the store keeper's answer.

The manual live check needs the root `.env` with a real Groq key:

```sh
bash scripts/live_check.sh
```

It starts a temporary server on port 3011, uploads nine real audio clips, prints transcripts and replies, and compares them with a separate no-key replay. It disables TTS and spaces calls to reduce rate-limit pressure. It is not part of CI.

CI runs `docker compose up -d --build` with no `.env` and executes the smoke flow on every push and pull request. A separate job runs pytest.

To rebuild bundled speech from the repository root, load a real `SARVAM_API_KEY` from `.env` and install ffmpeg with ffprobe:

```sh
set -a
. ./.env
set +a
backend/.venv/bin/python backend/scripts/gen_samples_sarvam.py
backend/.venv/bin/python backend/scripts/prebuild_tts.py
```

The sample script overwrites the 16 speech samples with their named Bulbul v3 voices, keeps `09_noise` unchanged, updates the manifest's voice shortnames and checks that all 17 clips have non-silent signal levels and are between 1 and 20 seconds. Speech shorter than one second is padded without changing its transcript. The bot script ignores any Groq key, uses a temporary database, captures the full manifest flow, the six-step presenter flow, corrections, PO selection, seeded introductions, pinned summaries and system texts, then synthesizes each distinct text with `ritu` and a 30-second timeout. Both scripts require Sarvam and ffmpeg; batch generation stops on the first synthesis error without retries. Bot prebuilding needs network access only for missing cache entries, reuses existing MP3s and verifies decoding before reporting success.

## What is not built

There is no real WhatsApp number. The interface is a WhatsApp-style web app, and all chat routing stays inside it.

There is no authentication. The demo serves one factory and seeds its sample data on first start. Reset demo restores that seed; restarting with an existing database keeps its state.
