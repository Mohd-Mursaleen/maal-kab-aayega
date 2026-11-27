# Maal Kab Aayega

Factories in India chase purchase orders on WhatsApp through supplier voice notes in Hindi/Hinglish. Maal Kab Aayega listens to those voice notes, updates PO status, confirms back by voice, and answers the store keeper's spoken questions.

This scaffold contains the app shell, health endpoint, and build setup. Product logic comes in later chunks.

Run: `docker compose up`, then open http://localhost:3000.

`.env` is optional. The app starts without secret keys and runs in demo mode by default. See `.env.example` for available settings.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | Empty | Optional; enables live speech-to-text and LLM when product logic is added. Without it, the app runs in demo mode. |
| `DEMO_TODAY` | `2026-11-27` | Fixed date for demo scenarios. |
| `PORT` | `3000` | Documents the default port for local tooling. Docker serves and exposes port 3000. |
| `FRONTEND_DIST` | `../frontend/dist` | Frontend build directory, resolved relative to `backend/`. Native backend override; Docker uses the default. |

The backend serves a minimal product page if the frontend has not been built yet.
