import os
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from typing import Literal

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from . import db, documents, handlers, samples, story, stt, tts

BACKEND_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = (BACKEND_DIR / os.getenv("FRONTEND_DIST", "../frontend/dist")).resolve()
MEDIA_DIR = BACKEND_DIR / "media"

FALLBACK_HTML = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Munshi | Bihar cupboard workshop</title>
  </head>
  <body>
    <main>
      <h1>Munshi</h1>
      <p>The API is running. Build the frontend to open the Bihar cupboard workshop demo.</p>
    </main>
  </body>
</html>
"""


class SPAStaticFiles(StaticFiles):
    """Serve frontend assets, client routes, or a page before the first build."""

    async def check_config(self) -> None:
        # A missing build is expected during backend-only development and tests.
        if Path(self.directory).exists():
            await super().check_config()

    async def get_response(self, path: str, scope: Scope) -> Response:
        # Unknown API and media URLs must keep their normal 404 responses.
        if path in {"api", "media"} or path.startswith(("api/", "media/")):
            raise HTTPException(status_code=404)

        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404:
                raise

        index = Path(self.directory) / "index.html"
        if index.is_file():
            return FileResponse(index)
        return HTMLResponse(FALLBACK_HTML)


VERSION = "0.2.0"


@asynccontextmanager
async def lifespan(app):
    db.init_schema()
    yield


app = FastAPI(
    title="Maal Kab Aayega",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
from .workshop_api import router as workshop_router
from .bodylimit import BodyLimitMiddleware
app.include_router(workshop_router)
app.add_middleware(BodyLimitMiddleware)


@app.middleware("http")
async def public_boundary(request, call_next):
    public = os.getenv("MUNSHI_PUBLIC", "1") == "1"
    path = request.url.path
    if public and (path.startswith("/api/") and not path.startswith("/api/workshop/") and path != "/api/health"):
        return JSONResponse({"error": "Use the isolated workshop API"}, status_code=404)
    if public and path.startswith("/media/uploads"):
        return JSONResponse({"error": "Private audio is not published"}, status_code=404)
    response = await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    details = "; ".join(
        f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in exc.errors()
    )
    return JSONResponse({"error": details}, status_code=400)


def require_chat(chat_id):
    with db.get_conn() as conn:
        if not db.one(conn, "SELECT id FROM chats WHERE id=?", (chat_id,)):
            raise HTTPException(404, "Unknown chat")


@app.get("/api/health")
def health() -> dict:
    with db.get_conn() as conn:
        return {
            "ok": True,
            "demo_mode": not bool(os.getenv("GROQ_API_KEY", "").strip()),
            "demo_today": db.today(conn),
            "version": VERSION,
            "tts": tts.live_provider(),
        }


@app.get("/api/state")
def state():
    with db.get_conn() as conn:
        return db.snapshot(conn)


@app.get("/api/pos")
def pos():
    with db.get_conn() as conn:
        return db.board(conn)


@app.get("/api/samples")
def sample_manifest():
    return samples.all_samples()


@app.get("/api/chats/{chat_id}/messages")
def messages(chat_id: str):
    require_chat(chat_id)
    with db.get_conn() as conn:
        return db.query(
            conn, "SELECT * FROM messages WHERE chat_id=? ORDER BY id", (chat_id,)
        )


class TextBody(BaseModel):
    text: str = Field(max_length=10000)


@app.post("/api/chats/{chat_id}/text")
def text_message(chat_id: str, body: TextBody):
    require_chat(chat_id)
    return handlers.handle_turn(chat_id, body.text, source="typed", direct=True)


class DocumentBody(BaseModel):
    kind: Literal["challan", "invoice"]
    ref: str


@app.post("/api/chats/{chat_id}/document")
def document_message(chat_id: str, body: DocumentBody):
    require_chat(chat_id)
    with db.get_conn() as conn:
        result = documents.store_document(conn, chat_id, body.kind, body.ref)
        handlers.refresh_summary(conn)
        v6 = db.is_v6(conn)
    if not v6:
        handlers.attach_audio(result["owner_messages"])
    return result


@app.get("/api/story/manifest")
def story_manifest(scenario: Literal["v5", "v6"] = "v5"):
    return story.manifest(scenario)


@app.post("/api/chats/{chat_id}/voice")
async def voice_message(
    chat_id: str,
    audio: UploadFile | None = File(None),
    sample_id: str | None = Form(None),
    transcript_override: str | None = Form(None),
):
    start = perf_counter()
    await run_in_threadpool(require_chat, chat_id)
    key_set = bool(os.getenv("GROQ_API_KEY", "").strip())
    if sum((audio is not None, bool(sample_id), transcript_override is not None)) != 1:
        raise HTTPException(400, "Send either audio, sample_id or transcript_override")

    data = audio_url = duration_s = None
    confidence = 1.0
    legacy = False
    if transcript_override is not None:
        if len(transcript_override) > 10000:
            raise HTTPException(400, "Transcript must be at most 10000 characters")
        transcript, source = transcript_override, "typed"
    elif sample_id:
        sample = samples.get_sample(sample_id)
        if not sample:
            raise HTTPException(404, "Unknown sample")
        if sample["chat_id"] != chat_id:
            raise HTTPException(400, "Sample belongs to another chat")
        legacy = sample.get("legacy", False)
        filename, mime = sample["file"], "audio/mpeg"
        audio_url = f"/media/samples/{filename}"
        transcript, source = sample["transcript"], "sample"
        duration_s = sample.get("duration_s")
        if key_set:
            try:
                data = (samples.SAMPLES_DIR / filename).read_bytes()
            except FileNotFoundError as exc:
                raise HTTPException(404, "Sample audio unavailable") from exc
    else:
        if not key_set:
            return {"source": "no_key", "key_set": False, "transcript": None,
                    "hint": "GROQ_API_KEY not set; use a sample clip"}
        data = await audio.read(stt.MAX_BYTES + 1)
        if len(data) > stt.MAX_BYTES:
            raise HTTPException(413, "Audio must be at most 25 MB")
        filename = audio.filename or "audio.webm"
        mime = audio.content_type or "application/octet-stream"

    if data is not None:
        try:
            result = await run_in_threadpool(stt.transcribe, data, filename, mime)
            transcript, confidence = result["text"], result["confidence"]
            source, duration_s = result["source"], result["duration_s"]
        except stt.AudioError as exc:
            raise HTTPException(400, str(exc)) from exc
        except Exception as exc:
            logging.getLogger(__name__).warning("Transcription failed (%s)", type(exc).__name__)
            raise HTTPException(502, "Transcription unavailable; retry the recording") from exc
    if audio and data is not None:
        uploads = MEDIA_DIR / "uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        name = uuid4().hex + Path(filename).suffix.lower()
        (uploads / name).write_bytes(data)
        audio_url = f"/media/uploads/{name}"
    result = await run_in_threadpool(
        handlers.handle_turn, chat_id, transcript, confidence, source, audio_url,
        direct=not legacy, sample=bool(sample_id), duration_s=duration_s,
    )
    result.update(message=result["user_message"], transcript=transcript, key_set=key_set,
                  alerts=[m for m in result["owner_messages"] if m["kind"] == "alert"])
    result["latency_ms"] = round((perf_counter() - start) * 1000)
    return result


@app.get("/api/demo/replay-preview")
def replay_preview():
    with db.get_conn() as conn:
        return db.one(conn, "SELECT (SELECT count(*) FROM messages) AS message_count, "
                      "(SELECT count(*) FROM pos) AS po_count")


@app.post("/api/demo/reset")
def reset(scenario: Literal["v5", "v6"] = "v5"):
    db.init_schema(reset=True, scenario=scenario)
    return state()


@app.post("/api/demo/simulate-tomorrow")
def tomorrow():
    return handlers.simulate_tomorrow()


app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")
app.mount(
    "/",
    SPAStaticFiles(directory=FRONTEND_DIST, html=True, check_dir=False),
    name="frontend",
)
