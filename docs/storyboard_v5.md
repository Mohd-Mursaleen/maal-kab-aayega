# Maal Kab Aayega v5: contract for chunks A (backend), B (frontend), C (media)

Written 28 Nov 2026, 11:30 IST by iota (orchestrator). Builds on docs/storyboard_v4.md (v4 contract, still valid for cast, data, PO table, rate check and delay check) with the changes below. Where this file and storyboard_v4.md disagree, THIS file wins.

## 0. What changed and why (Mursaleen's verdict on v4)

- v4 drifted: the owner typed into WhatsApp with a dictation keyboard, so our agent only ever got text. Hackathon rule: end users give input BY VOICE. v5: Verma ji SPEAKS to Maal Kab Aayega (a mic in its chat). Vendors reply with VOICE NOTES. The store keeper too. Our code turns messy Hinglish speech into PO updates.
- Wispr Flow does not appear anywhere: no Flow Bubble, no "Built by voice" slot, no mention in UI, README or story.
- The PO vs bill match fires automatically the moment the bill lands. Bill data stays structured (no OCR). The word "fixture" disappears from every UI surface; the UI label is "structured upload" for bill/challan data and vendor voice notes are just voice notes.
- A deterministic story clock for the video capture (section 5).
- v4 blocker to fix: negated / status-neutral bill text must not flip invoice_status.

## 1. Hard rules

- Hero = Verma ji, factory owner (never "purchase manager"). Simple words. Hindi number words in every spoken line (backend/app/speech.py).
- Honesty: everything shown is real backend code with tests. Vendor voice notes are bundled sample clips when no key is set (and the UI says so once, small, "key not set, using sample"); with GROQ_API_KEY the same clips (or a live mic) go through Groq Whisper for real. Bill and challan fields come from structured JSON ("structured upload", no OCR claim). No real WhatsApp delivery. Never hardcode the punchline: the Rs 12,000 comes from the rate check on data; the rate-flip proof (edit backend/media/fixtures/invoices/G-118.json rate 68 -> 62, reset, replay: no alert; back to 68: alert) must pass.
- Keep every existing test passing or change its expectation deliberately and list it.
- No keys in code, logs or output. No git commit, no push. Never launch a browser on the Mac (B tests with node/vitest/jsdom only; the orchestrator does browser checks on the phone).

## 2. Story the product must support (API steps, in order)

Demo today = Fri 27 Nov 2026. Chats: owner (Maal Kab Aayega), sharma, gupta, patel (vendors), store (Gate, Shankar).

| # | who | input | how | backend result |
|---|---|---|---|---|
| 1 | Verma ji | voice: "Gupta ka coil kab aayega? Sharma ke nut bhi dekh lo." | POST /api/chats/owner/voice (sample_id owner_ask_status, or live audio) | transcript saved as owner message (kind voice, with transcript text); intent ask_status; agent routes one question to gupta and one to sharma (sender agent) |
| 2 | Gupta ji | voice note: "Haan sir, coil nikal gayi. Gaadi MH baarah A B chaar paanch do ek." | POST /api/chats/gupta/voice (sample_id gupta_dispatched) | PO 451 dispatched, vehicle MH12 AB 4521; owner summary updated |
| 3 | Gupta ji | challan G-118 (structured) | POST /api/chats/gupta/document {kind: challan, ref: G-118} | challan stored, image message in gupta chat |
| 4 | Sharma ji | voice note: "Sir, nut kal subah niklenge. Ravivaar ko pahunch jayenge." | POST /api/chats/sharma/voice (sample_id sharma_tomorrow) | PO 448 ETA Sunday 29; delay check: due Sat 28 -> alert in owner chat; summary updated |
| 5 | Verma ji | voice: "Sharma ko bolo aaj hi nikaalo." | POST /api/chats/owner/voice (sample_id owner_urge_sharma) | intent urge_dispatch -> agent to sharma |
| 6 | Shankar | voice: "Chaar sau ikyaavan ki coil aa gayi. Tol mein do hazaar kilo." | POST /api/chats/store/voice (sample_id store_received) | PO 451 received 2000 kg by weight; owner line |
| 7 | Gupta ji | bill G-118 (structured, rate 68) | POST /api/chats/gupta/document {kind: invoice, ref: G-118} | invoice stored; rate check fires AUTOMATICALLY inside this call: owner alert "Gupta ke bill G-118 mein Rs 68/kg hai. PO 451 mein Rs 62/kg tha. 2,000 kg pe Rs 12,000 zyada, GST se pehle." PO line invoice_status under_review |
| 8 | Verma ji | voice: "Gupta se revised bill mangao." | POST /api/chats/owner/voice (sample_id owner_revised_bill) | intent request_revised_bill -> agent to gupta with the numbers from data; owner line "Gupta se naya bill maanga hai." |

GET /api/story/manifest returns exactly these 8 steps in order: {id, call: owner_voice|vendor_voice|store_voice|document, chat, payload: {sample_id} or {kind, ref}}. The frontend replays exactly this manifest and never fakes a reply.

## 3. Voice intake contract (chunk A)

- POST /api/chats/{chat_id}/voice accepts multipart: either `audio` (file) or `sample_id` (string). Response: {message (the saved voice message with .transcript and .duration_s), transcript, source: "whisper" | "sample", key_set: bool, routed: [...], owner_messages: [...], alerts: [...]} (keep whatever field names already exist from v3 where they overlap; document the shape in README).
- With GROQ_API_KEY set: audio bytes (or the sample clip's bytes) go to Groq Whisper (existing stt.py). Without the key: `sample_id` returns the cached transcript from backend/media/samples/manifest.json; `audio` without a key returns 200 with {source: "no_key", transcript: null, hint: "GROQ_API_KEY not set; use a sample clip"} so the UI can show its note and fall back (never a 500).
- Owner intents (ask_status, urge_dispatch, request_revised_bill, question) work on the TRANSCRIPT text, same parser as v4 owner text. Vendor/store transcripts use the existing vendor extractor.
- Vehicle numbers spoken as words ("MH baarah A B chaar paanch do ek", Whisper may return digits or Devanagari numerals) must normalise to "MH12 AB 4521" (reuse backend/app/numbers.py; add tests for at least 4 Whisper-like variants including Devanagari digits "एमएच १२ एबी ४५२१" and "MH 12 AB 4521").
- Sample clips: backend/media/samples/manifest.json lists {id, chat_id, speaker, file, transcript (Devanagari), roman, duration_s}. Chunk C produces the mp3s and the Devanagari transcripts; chunk A writes code against the ids in section 2 and may create placeholder entries with the transcripts in the table above until C's files land (the no-key path must not need the audio file to exist to return the transcript).

## 4. Automatic match and the negation fix (chunk A)

- The rate check already runs inside the document call (v4). Keep it there; add a test that asserts the alert is in the SAME response as the invoice document call (no second call), and that the manifest has no separate "check" step.
- Negation fix (v4 code review blocker): in extractor.py, an invoice status is written only when the text ASSERTS one. "bill not sent", "bill nahi bheja", "bill abhi nahi", "bill nahi gaya" -> invoice_status stays unchanged (never flips pending->sent). A bare mention ("bill number 123", "bill wala dekh lo") with no status word -> invoice_status untouched (never resets sent->pending). Paired tests from both starting states: pending + "PO 451 ki gaadi nahi nikli, bill not sent" -> still pending; sent + "PO 451 ki gaadi nahi nikli, bill number 123" -> still sent. Plus the positive: "bill bhej diya" -> sent.
- Remove the word "fixture" from all API responses, messages and README user-facing text. Use meta.source = "structured upload" for challan/invoice records and meta.sample = true for bundled voice clips. Keep the on-disk folder name backend/media/fixtures (renaming is churn; the judge instructions reference the path).

## 5. Frontend (chunk B)

### 5a. Product UI
- Owner chat (Maal Kab Aayega): a mic button in the composer. Hold to talk (pointer down starts MediaRecorder, pointer up stops and POSTs to /api/chats/owner/voice). While held: a pulsing waveform bar and a timer, like WhatsApp's hold-to-record. Result: the owner's message appears as a voice bubble (play icon, duration, waveform) WITH a transcript chip under it (the transcript text, small, grey) and then the agent's routed/replied messages.
- No key (response source no_key): show a one-line grey note under the composer "Mic needs GROQ_API_KEY. Using a sample clip." and send the matching sample_id instead (pick by a small picker: the 3 owner samples in a sheet). Only once per session.
- Vendor and store chats: incoming voice notes render as WhatsApp voice bubbles (incoming, play icon, waveform, duration) with the transcript chip under them. The PO board / owner summary updates after each.
- Remove every "fixture" word and label from the UI (header status, badges, DocumentView, cards). Replace with "structured upload" for bill/challan sheets, nothing for voice notes.
- Remove the Flow Bubble, the simulated keyboard dictation, the "Built by voice" slot (row 14), and the README note about Flow. Voice replaces them everywhere.
- Keep /play free mode: single phone, mic hold-to-talk in the owner chat, sample picker when no key.

### 5b. Story runner (the video source)
Rewrite frontend/src/story/timeline.js for the v5 story (rows below). Keep the world-left / phone-right layout for the normal /story page. Each row: narration clip (from chunk C manifest), phone actions, SFX cues.

| row | seconds | narration (speaker) | phone |
|---|---|---|---|
| 1 | 5 | Verma ji: "Ab main ek jagah bolta hoon." | open Maal Kab Aayega chat, mic visible |
| 2 | 7 | (owner sample clip plays as the voice note) "Gupta ka coil kab aayega? Sharma ke nut bhi dekh lo." | hold mic (waveform), release, voice bubble + transcript chip, agent "Gupta aur Sharma se pooch raha hoon." |
| 3 | 6 | Verma ji: "Dono ko sawaal gaya." | vendor cards: agent -> Gupta Steel, agent -> Sharma Fasteners |
| 4 | 9 | (Gupta voice note plays) then Verma ji: "Gaadi nikli." | gupta chat: incoming voice note + transcript chip; challan arrives; owner board: 451 dispatched, MH12 AB 4521 |
| 5 | 9 | (Sharma voice note plays) then Verma ji: "Ravivaar? Chahiye kal." | sharma chat: voice note + chip; owner chat: delay alert |
| 6 | 6 | (owner clip) "Sharma ko bolo aaj hi nikaalo." | hold mic, release, bubble + chip, agent -> Sharma card |
| 7 | 8 | (Shankar voice note) "Chaar sau ikyaavan ki coil aa gayi. Tol mein do hazaar kilo." | gate chat: voice note + chip + weigh slip; owner: "Gupta 451: coil aa gayi. Tol ka parcha: 2,000 kg." |
| 8 | 14 | Verma ji: "Gupta ka bill aaya." (beat) "Order baasath. Bill adsath. Do hazaar kilo pe baarah hazaar zyada." | gupta chat: bill G-118 sheet arrives; auto: owner alert appears; compare view: PO Rs 62/kg vs Bill Rs 68/kg, Rs 6/kg x 2,000 kg = Rs 12,000 |
| 9 | 7 | (owner clip) "Gupta se revised bill mangao." | hold mic, release, bubble + chip, agent -> Gupta "451 ka rate 62 tha, bill G-118 mein 68 hai. Revised bill bhej do.", owner "Gupta se naya bill maanga hai." |
| 10 | 6 | Verma ji: "Galat bill, payment se pehle pakda." | owner chat final: summary + alert; title "Maal Kab Aayega" |

Exact per-row seconds come from the measured clip durations in frontend/public/audio/story/manifest.json (chunk C) plus 300 to 400 ms gaps; the numbers above are targets. Build the row length from the manifest at load, never hardcode.

### 5c. Deterministic story clock (capture mode), the key deliverable
- URL /story?capture=1 (optionally &w=1080 for phone-only). In capture mode:
  - NO wall-clock timers: no setTimeout/setInterval/requestAnimationFrame/performance.now/Date.now driving state; framer-motion animations must be disabled or driven by the seek (use `MotionConfig reducedMotion="always"` or `transition={{duration:0}}` in capture mode, so the DOM state at time t is a pure function of t). Audio is NOT played in capture mode (the orchestrator muxes audio from the manifest).
  - On load the runner resets the backend, replays ALL 8 manifest steps against the REAL API, records every response (messages, alerts, routed, pos, invoice) into an in-memory event list with its story time (from the timeline row + cue offset), then sets `window.__storyReady = true` and `window.__storyTimeline = {fps_hint: 30, total_s, rows: [{id, start, end, clip, caption}], events: [{t, kind, chat, text}], sfx: [{t, sound}], captions: [{t_start, t_end, text, speaker}]}`.
  - `window.__seek(t)` (seconds, float) synchronously sets the React state to what the story shows at time t (screen, chat, messages visible so far, mic hold state, doc view, reveal, alert) and returns after React has committed (flushSync). Repeated calls with increasing or decreasing t must give identical DOM for the same t (test it).
  - Phone-only layout (&w=1080): a 1080x1920-ish phone frame centered on a solid #0B0F14 background, no world image, no captions (the orchestrator adds captions in HyperFrames). Default (no w) keeps the 1920x1080 world+phone layout.
- Tests (vitest/jsdom or node): seek idempotence (seek 12.3 twice, DOM equal; seek 30 then 12.3 equals seek 12.3 fresh), timeline JSON shape, every manifest step consumed, no fixture string in any rendered DOM, mic flow with the no-key response.
- scripts: frontend/scripts/check-story.mjs updated for v5 rows; add frontend/scripts/story-timeline.mjs that prints window.__storyTimeline from a jsdom run (no browser) so the orchestrator can read cue times before capture.

## 6. Media (chunk C)

### 6a. Sample voice clips (the product's bundled voice notes), backend/media/samples/
Sarvam bulbul:v3, pace 1.15, Devanagari input via backend/app/speech.py to_speech (zero ASCII digits / Latin in the TTS input; verify). Speakers: Verma ji = kabir, Gupta ji = a second distinct male bulbul:v3 speaker (e.g. hitesh or abhilash; pick, report), Sharma ji = a third (e.g. karun), Shankar = aditya, agent = ritu. Files mp3 mono 48 kbps.

| id | chat | speaker | roman line |
|---|---|---|---|
| owner_ask_status | owner | kabir | Gupta ka coil kab aayega? Sharma ke nut bhi dekh lo. |
| gupta_dispatched | gupta | gupta voice | Haan sir, coil nikal gayi. Gaadi MH baarah A B chaar paanch do ek. |
| sharma_tomorrow | sharma | sharma voice | Sir, nut kal subah niklenge. Ravivaar ko pahunch jayenge. |
| owner_urge_sharma | owner | kabir | Sharma ko bolo aaj hi nikaalo. |
| store_received | store | aditya | Chaar sau ikyaavan ki coil aa gayi. Tol mein do hazaar kilo. |
| owner_revised_bill | owner | kabir | Gupta se revised bill mangao. |

Write backend/media/samples/manifest.json: {id, chat_id, speaker, file, transcript (the Devanagari TTS input), roman, duration_s, whisper_text, whisper_words: [{word, start, end}]} (Groq Whisper verbose_json with timestamp_granularities word). Keep old v3 samples only if the backend still references them; otherwise delete them and say so.

### 6b. Narration clips, frontend/public/audio/story/
Verma ji's narration lines from 5b (rows 1, 3, 4b, 5b, 8, 10), kabir, pace 1.15 to 1.2. SHORT, one breath each. Manifest frontend/public/audio/story/manifest.json: {row, id, speaker, text (roman), speech_text, file, duration_s, whisper_text, whisper_words}. Delete the v4 clips that no longer have a row (list them).

### 6c. Images for the HyperFrames pain intro (do this FIRST, the orchestrator is waiting on them), under frontend/public/img/intro/
Built-in Codex image generation only; style block from storyboard_v4.md section 2 verbatim; same Verma ji / Raju as before. Landscape, widest size.
1. plate_factory.png: wide factory floor plate, EMPTY teal coil rack centre-left, idle machines on the right, warm light, NO characters, NO text.
2. plate_office.png: Verma ji's office from his chair's side, desk, chai glass, window to the floor, NO characters.
3. verma_phone.png: Verma ji waist-up, holding his phone up with one mitt, worried face, on a plain flat #00FF00 green background (for keying) or a transparent background if the tool supports it.
4. raju_trolley.png: Raju side-on pushing the EMPTY yellow trolley, flat green background.
5. bills_pile.png: a stack of paper bills and challans, slightly fanned, flat green background.
6. lorry.png: the orange-and-green Indian lorry, side-on, flat green background.
Then produce cutouts: for each green-background image, make <name>_cut.png with a real alpha channel (pip install rembg or a chroma key with PIL; check that at least 25% of pixels are fully transparent and the subject edges are clean; look at each result). Export webp copies under 400 KB. Write frontend/public/img/intro/intro_images.json with {id, file, cut, width, height, prompt}. As soon as these six are done, write ~/mka-ops/v5/C.images.done (one line) so the orchestrator can pick them up while you continue with audio.

### 6d. SFX and music
Reuse frontend/public/sfx/*.mp3 and frontend/public/music/pad.mp3 from v4 (already in the worktree). Add: notification-ping (WhatsApp-like short double tone, not a copy), swipe (short whoosh 200 ms), counter-tick (fast 20 ms tick), stop-thud (short low stop). Same generator scripts/media/sfx.py.

## 7. Chunk split

- A: ~/code/mka-v5-backend, branch v5-backend. Sections 2, 3, 4. Owns backend/, scripts/smoke.sh, README API sections.
- B: ~/code/mka-v5-frontend, branch v5-frontend. Section 5. Owns frontend/src, frontend/scripts, README product sections. Build against the API shapes in section 3; use a small mock server (node) for tests.
- C: ~/code/mka-v5-media, branch v5-media. Section 6. Owns backend/media/samples, frontend/public/{img/intro,audio/story,sfx,music}, scripts/media.
- Integration (orchestrator): merge into ~/code/mka-v5 (branch v5), run tests, smoke, secret scan, phone browser capture.
