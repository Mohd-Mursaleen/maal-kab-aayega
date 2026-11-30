# Deploying the Munshi Round 2 prototype

This file describes the deployable build. It is not a receipt that a public deployment has happened. Repository publication, a hosting destination, exposure and provider spending need separate approval.

## Default: a keyless local build

Requirements: Docker Engine/Desktop running, Compose v2, a free local port and internet access for the first dependency/image download. No provider key is required.

```sh
docker compose up --build -d
docker compose ps
curl --fail http://127.0.0.1:3000/api/health
python3 scripts/smoke_workshop.py http://127.0.0.1:3000
```

Windows PowerShell uses the same Compose commands; use `curl.exe` and `py scripts/smoke_workshop.py http://127.0.0.1:3000`. Open the address in a browser and choose **Watch guided demo** or **Try it yourself**.

For a spare port, set `PORT=3017` in a task-local `.env` or your shell before starting Compose. `BIND_ADDRESS=127.0.0.1` intentionally binds only to localhost. `docker compose stop` preserves visitor data. Never use `down --volumes` unless you intend to destroy the workshop histories and have approval.

The image runs as a non-root user, with a read-only root filesystem, a temporary `/tmp`, a persistent data volume and no added Linux capabilities. The build excludes historical film audio/art and test fixtures from the production context. Only the active app, its brand assets and optional owner clips are needed by visitors.

## Public HTTPS deployment, after approval

1. Pick the approved host and budget. This prototype uses one process and a persistent local SQLite volume. Do not put it on ephemeral storage or add multiple workers/replicas.
2. Put an HTTPS reverse proxy in front of the loopback service. Preserve the original `Host` header and forward HTTPS correctly. Keep the internal app port closed to the internet.
3. Set `COOKIE_SECURE=1` for HTTPS. An HTTP-only preview must leave it `0` or the browser will not send its cookie. `SameSite=Strict`, HttpOnly and same-origin/custom-header checks protect the workshop requests.
4. Leave `MUNSHI_PUBLIC=1`. Legacy shared state, message, capture-reset and upload APIs must remain inaccessible.
5. Keep `ALLOW_LIVE_STT=0` for the keyless submission build. Supplier messages are always local simulations, regardless of keys.
6. Run the smoke script against the real HTTPS address. Then exercise the guide and a typed free input on desktop and mobile. Check the request/permission, supplier update, dispatch promise, receipt, bill discrepancy and corrected-bill request separately.
7. Confirm the final URL and the evidence before adding it to the submission. No submission is performed by these commands.

Do not enter real customer or supplier data. There is no business login/authentication. Visitors sharing a browser profile share that browser’s workshop cookie. A leaked session cookie grants access to that workshop until the browser expires it.

## Optional live microphone

Only enable this after an approved provider budget and HTTPS setup. Store `GROQ_API_KEY` in a private, gitignored `.env` or host secret store. Set `ALLOW_LIVE_STT=1`, then restart only this app. No key is ever bundled into the browser.

- Model default: Groq Whisper `whisper-large-v3`; recognition is separate from deterministic extraction.
- Client recording stops after one minute; public upload limit is 4 MB.
- The underlying media validator also enforces readable audio and at most 180 seconds.
- Ten transcription attempts per visitor session, with a persistent global ceiling of `DAILY_VOICE_LIMIT=50` attempts per UTC day. Failed attempts count. Do not raise limits without approval.
- Low-confidence recognition does not send a message. A usable recognition result is still an editable draft requiring Send.
- The provider can fail, time out, exhaust quota or be unavailable. Typing and labelled guide steps remain available. No prerecorded clip is passed off as live STT.
- No public dynamic TTS. Demo clips are prerecorded and opt-in.

A successful keyless test does not verify live microphone capture, paid transcription or provider accuracy. Report those separately.

## Data and limits

- `mka_data` mounts `/app/backend/data`. Visitor databases are in `sessions/`, with opaque filenames and restrictive permissions.
- Cookie lifetime: 24 hours. The cookie is a bearer capability, not a business account.
- Server files are **not automatically deleted when a cookie expires**. Retention/cleanup needs an explicit operator decision. Back up the volume if you need to retain anything.
- Default maximum: 500 visitor databases, then new visitors receive a readable full-demo error. Existing visitors can continue. A visitor reset does not delete anyone else’s file.
- Each session allows 300 actions between resets. Retried action IDs are deduplicated in the running application; a conflicting payload is rejected. This is not an exactly-once guarantee across a process crash during a write.
- The app serializes local writes in one process. It is designed for a bounded contest demo, not hostile high-volume production traffic. Apply proxy upload/rate/connection limits and a retention policy before a wider launch.
- The app intentionally exposes no arbitrary file uploads or invoice-photo OCR in its public UI.

## Troubleshooting

- **Cannot connect to Docker daemon:** start the approved Docker runtime and check `docker info`. A successful Compose config parse is not a working container.
- **Port already allocated:** choose an unused `PORT`. Do not kill unrelated services.
- **Only “The API is running” appears:** frontend assets are missing. Rebuild the image; the smoke script rejects this fallback page.
- **401 after refreshing:** the cookie is missing, expired or secure-on-HTTP. Return home and start/resume a workshop; never guess a session token.
- **403 cross-origin:** serve React and API from the same origin; preserve the public Host header through the reverse proxy.
- **Session capacity reached:** inspect retention and storage. Do not silently raise the cap or delete visitor files.
- **Permission denied writing SQLite:** verify the named volume is writable by the image’s `app` user; never work around it by exposing the old shared API.
- **Groq unavailable / 429:** leave typed mode available, inspect the configured quota and logs, and do not raise spend limits automatically.

## Verification commands

```sh
(cd backend && .venv/bin/python -m pytest -q)
(cd frontend && npm ci && npm test && npm run build)
docker compose config --quiet
docker compose up --build -d
python3 scripts/smoke_workshop.py http://127.0.0.1:3000
```

Tests cover deterministic backend behavior, session separation, permissions, input validation, request replay, bill recomputation, voice provider boundaries and both public/archived frontend contracts. Browser review and exact-image smoke tests supplement unit tests; neither can be replaced with a fabricated transcript.
