import os
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from . import db, handlers, samples, stt, tts

BACKEND_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = (BACKEND_DIR / os.getenv("FRONTEND_DIST", "../frontend/dist")).resolve()
MEDIA_DIR = BACKEND_DIR / "media"

FALLBACK_HTML = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Maal Kab Aayega</title>
  </head>
  <body>
    <main>
      <h1>Maal Kab Aayega</h1>
      <p>Factory PO tracking from WhatsApp voice notes</p>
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
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
    return handlers.handle_turn(chat_id, body.text, source="typed")


@app.post("/api/chats/{chat_id}/voice")
async def voice_message(
    chat_id: str,
    audio: UploadFile | None = File(None),
    sample_id: str | None = Form(None),
    transcript_override: str | None = Form(None),
    live: str | None = Form(None),
):
    start = perf_counter()
    await run_in_threadpool(require_chat, chat_id)
    if sample_id and audio:
        raise HTTPException(400, "Send either audio or sample_id")
    if transcript_override is not None and len(transcript_override) > 10000:
        raise HTTPException(400, "Transcript must be at most 10000 characters")
    transcript, confidence, source, audio_url = "", 1.0, "typed", None
    data, filename, mime = None, None, None
    if audio:
        data = await audio.read(stt.MAX_BYTES + 1)
        if len(data) > stt.MAX_BYTES:
            raise HTTPException(413, "Audio must be at most 25 MB")
        filename, mime = (
            audio.filename or "audio.webm",
            audio.content_type or "application/octet-stream",
        )
    if sample_id:
        sample = samples.get_sample(sample_id)
        if not sample:
            raise HTTPException(404, "Unknown sample")
        if sample["chat_id"] != chat_id:
            raise HTTPException(400, "Sample belongs to another chat")
        transcript, source = sample["transcript"], "sample"
        audio_url = f"/media/samples/{sample['file']}"
        path = samples.SAMPLES_DIR / sample["file"]
        if (
            live == "1"
            and os.getenv("GROQ_API_KEY", "").strip()
            and path.is_file()
            and transcript_override is None
        ):
            data, filename, mime = path.read_bytes(), sample["file"], "audio/mpeg"
    if transcript_override is not None:
        transcript, source = transcript_override, "typed"
        if audio:
            try:
                await run_in_threadpool(stt.validate_audio, data, filename)
            except stt.AudioError as exc:
                raise HTTPException(400, str(exc)) from exc
    elif data is not None:
        if not os.getenv("GROQ_API_KEY", "").strip():
            raise HTTPException(
                400, "demo mode: live audio needs GROQ_API_KEY; use a sample clip"
            )
        try:
            result = await run_in_threadpool(stt.transcribe, data, filename, mime)
            transcript, confidence, source = (
                result["text"],
                result["confidence"],
                result["source"],
            )
        except stt.AudioError as exc:
            raise HTTPException(400, str(exc)) from exc
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Transcription failed (%s)", type(exc).__name__
            )
            raise HTTPException(
                502, "Transcription unavailable; retry or use transcript_override"
            ) from exc
    elif not sample_id:
        raise HTTPException(400, "Send audio, sample_id or transcript_override")
    if audio and data is not None:
        uploads = MEDIA_DIR / "uploads"
        uploads.mkdir(parents=True, exist_ok=True)
        name = uuid4().hex + Path(filename).suffix.lower()
        (uploads / name).write_bytes(data)
        audio_url = f"/media/uploads/{name}"
    result = await run_in_threadpool(
        handlers.handle_turn, chat_id, transcript, confidence, source, audio_url
    )
    result["latency_ms"] = round((perf_counter() - start) * 1000)
    return result


@app.post("/api/demo/reset")
def reset():
    db.init_schema(reset=True)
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
