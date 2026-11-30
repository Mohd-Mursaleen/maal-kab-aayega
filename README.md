# मुंशी · Munshi

**A voice-first factory clerk for Verma ji’s cupboard workshop.**

Small factories buy raw materials from several suppliers. The owner spends time chasing messages, remembering promises and checking whether a bill matches the order. Munshi puts the owner’s questions, supplier updates, material records and bill alerts in one conversation.

This is a working, bounded web prototype built for **Scaler HackOS × Wispr Flow, Round 2**. It matches the accepted factory scenario and folded-green-paper identity. It is **not a live WhatsApp integration**.

## Run it without keys

Docker Engine / Desktop with Compose v2 is required:

```sh
docker compose up --build -d
python3 scripts/smoke_workshop.py http://127.0.0.1:3000
```

Open **http://127.0.0.1:3000**. The default is loopback-only and does not make the app public. There is no required `.env`, provider account or paid API call. The same FastAPI process serves the built React app and workshop API.

For hosting, HTTPS, persistence and troubleshooting: **[DEPLOY.md](DEPLOY.md)**.

## Two ways to use it

- **Watch guided demo:** advance one visible input at a time through the real backend. This is an interactive walkthrough, not the accepted submission video. Optional demo voice clips are prerecorded performances, not offline speech recognition.
- **Try it yourself:** type Hindi, Hinglish or English, or dictate using Wispr Flow on your keyboard. The optional in-browser microphone needs a configured Groq key, explicit server enablement and HTTPS/localhost. Review the recognised transcript before sending.

Each visitor receives an opaque HttpOnly cookie and a separate SQLite workshop database. Refreshing or reopening **Try it yourself** resumes that workshop. **Reset my demo** asks for confirmation and resets only that visitor. The public server does not expose the historical shared reset/state APIs.

## The demonstrated workflow

1. **Owner:** “कल पाँच अलमारियाँ बनवानी हैं।”
2. **Munshi:** uses this workshop’s prepared nuts-and-coil checklist. These are existing purchase orders, not a generated bill of materials. The 2,000 kg coil order is factory stock, not the quantity needed to make five cupboards.
3. **Permission:** no supplier enquiry is created until the owner approves. Declining or asking another question cancels a stale approval.
4. **Supplier inputs:** Gupta reports a later coil dispatch. Sharma reports the nuts can go tomorrow. These locally simulated replies change the saved records and surface delay information.
5. **Backup:** the owner requests Vikram, then approves contacting him. Vikram’s **evening dispatch promise is not arrival**. Nuts remain unreceived.
6. **A few days later:** the simulated clock advances. A separate gate input records **2,000 kg of coil received**.
7. **Bill:** supplied structured fields are checked automatically. **₹62/kg agreed, ₹68/kg billed, 2,000 kg weighed → ₹12,000 excess before GST**.
8. **Correction:** after the owner asks, a simulated corrected-bill request is recorded. No corrected invoice, payment, refund or recovered saving is assumed.

Use the closed **Try supplier replies and bills** panel in free mode to inject clearly labelled supplier/gate transcripts or change the invoice fields. For example, changing the rate to ₹62/kg removes the rate discrepancy, while unrelated delivery alerts remain. Guided and free inputs go through the same API and extraction/matching logic.

## What is implemented, and what is not

| Capability | Current implementation |
| --- | --- |
| Owner conversation and stored history | Working React UI and session-isolated SQLite records |
| Supplier enquiry permission | Explicit pending approval; separate approval for backup outreach |
| Hindi / Hinglish / English updates | Deterministic, bounded extraction and matching rules for the configured workshop |
| Status and delays | Derived from stored purchase orders, supplier updates, dispatch requests and receipts |
| Bill checking | Supplied numeric fields compared to the order and recorded weight, not arbitrary photo OCR |
| Voice input | Optional Groq Whisper transcription to an editable draft; disabled in the keyless default |
| Wispr Flow | User’s keyboard dictation into the ordinary text field, not a claimed embedded SDK |
| Demo voice | Three bundled, labelled prerecorded owner performances |
| Supplier transport | Local simulation only; no real WhatsApp or outbound messaging |
| General material planning | Not implemented; only the explicitly configured five-cupboard checklist |
| Dynamic spoken replies | Not implemented in the public workshop |
| Pilot results | Not measured; five factories / one month is a proposed pilot, not validation |

The accepted film and deck are separate submission artifacts. This repository does not overwrite or regenerate them. Earlier film/capture components and fixtures are retained for provenance and regression testing, but are **not the public application entry point**. Their historic controls do not establish public capabilities.

## Architecture

```text
Typed / keyboard-dictated message   Optional microphone
                │                         │
                │                  Groq STT, if enabled
                │                  editable review draft
                └─────────────┬───────────┘
                              ▼
                        React workshop
                   guide / free conversation
                              │
                              ▼
             FastAPI /api/workshop + permission workflow
               opaque visitor cookie → scoped database
                              │
                              ▼
              deterministic extraction / PO matching
                status / dispatch / receipt / rate check
                              │
                              ▼
          owner answer + changed record + supplier activity
```

- `frontend/src/Workshop.jsx`: public guided/free UI and microphone lifecycle.
- `frontend/src/workshopApi.js`: request timeout/error boundary and status formatting.
- `backend/app/workshop_api.py`: isolated sessions, CSRF checks, action IDs, limits and public input routes.
- `backend/app/workflow.py`: prepared scenario and explicit outreach approval.
- `backend/app/handlers.py`, `owner.py`, `vendor.py`, `dispatch.py`, `ratecheck.py`: preserved working domain logic.
- `backend/app/db.py`: per-request database context and SQLite records.
- `scripts/smoke_workshop.py`: real HTTP smoke check, two visitor sessions and a full walkthrough.

## Development and verification

Use **Python 3.12** and **Node 22.12+**, not the Android system Python. No production secrets are needed for the tests.

```sh
python3.12 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
(cd backend && .venv/bin/python -m pytest -q)
(cd frontend && npm ci && npm test && npm run build)
```

For a local server after the frontend build:

```sh
cd backend
MUNSHI_PUBLIC=1 TTS_DISABLED=1 EDGE_TTS_FALLBACK=0 .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 3000
```

The historical backend tests deliberately opt into the private legacy API using `MUNSHI_PUBLIC=0`. The production default is `1`. Historical frontend film tests mount `LegacyApp.jsx`; the public-workshop tests mount `App.jsx`. This distinction keeps old coverage without exposing the film’s old shared APIs to visitors.

No test sends real supplier messages. Provider tests use mocks. A keyless pass does not establish fresh paid-provider transcription.

## Demo safety

Do not enter personal/customer data. This is a demonstration, not a production procurement system. It has no user accounts, business authentication, WhatsApp connection or multi-worker coordination. Run one application process with the bounded session store. Cookies last 24 hours; server files remain on the persistent volume until explicitly maintained by the operator. See deployment notes for limits and retention.
