"""Session-isolated public demo surface. No external message transport."""
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import db, handlers, ratecheck, stt, workflow

router = APIRouter(prefix="/api/workshop")
COOKIE = "munshi_workshop"


def root():
    return Path(os.getenv("SESSION_DIR", str(Path(os.getenv("DB_PATH", str(db.BACKEND_DIR / "data/mka.db"))).parent / "sessions")))


def csrf(request: Request):
    if request.method != "GET" and request.headers.get("x-munshi-request") != "1":
        raise HTTPException(403, "Use the workshop application to send requests")
    origin = request.headers.get("origin")
    if origin:
        from urllib.parse import urlsplit
        if urlsplit(origin).netloc != request.url.netloc:
            raise HTTPException(403, "Cross-origin workshop requests are not allowed")


async def session(request: Request):
    csrf(request)
    token = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[a-f0-9]{64}", token) or not (root() / (token + ".db")).is_file():
        raise HTTPException(401, "Start your own workshop session first")
    scope = db.SESSION_PATH.set(str(root() / (token + ".db")))
    try:
        yield
    finally:
        db.SESSION_PATH.reset(scope)


@router.post("/session")
async def create_session(request: Request, response: Response):
    csrf(request)
    root().mkdir(parents=True, exist_ok=True, mode=0o700)
    existing = request.cookies.get(COOKIE, "")
    with db.LOCK:
        valid = re.fullmatch(r"[a-f0-9]{64}", existing) and (root() / (existing + ".db")).is_file()
        if not valid and len(list(root().glob("*.db"))) >= int(os.getenv("MAX_DEMO_SESSIONS", "500")):
            raise HTTPException(503, "Demo is full. Please try again later.")
        token = existing if valid else secrets.token_hex(32)
        scope = db.SESSION_PATH.set(str(root() / (token + ".db")))
        try:
            workflow.seed()
            os.chmod(root() / (token + ".db"), 0o600)
            result = workshop_state()
        finally:
            db.SESSION_PATH.reset(scope)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=os.getenv("COOKIE_SECURE", "0") == "1", max_age=86400)
    response.headers["Cache-Control"] = "no-store"
    return result


def workshop_state():
    result = workflow.snapshot()
    result["live_voice"] = os.getenv("ALLOW_LIVE_STT", "0") == "1" and bool(os.getenv("GROQ_API_KEY", "").strip())
    return result


@router.get("/state", dependencies=[Depends(session)])
def state():
    return workshop_state()


@router.get("/guide")
def guide():
    return workflow.GUIDE


class Turn(BaseModel):
    actor: Literal["owner", "gupta", "sharma", "vikram", "store"] = "owner"
    text: str = Field(min_length=1, max_length=2000)
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,80}$")


def once(request_id, payload, action):
    signature = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    with db.LOCK:
        with db.get_conn() as conn:
            prior = workflow.get(conn, "request:" + request_id)
            if prior:
                if prior != signature:
                    raise HTTPException(409, "Request identifier already used for a different action")
                return {**workshop_state(), "replayed": True}
            count = workflow.get(conn, "request_count", 0)
            if count >= 300:
                raise HTTPException(429, "Session limit reached. Start a new demo with Reset.")
        action()
        with db.get_conn() as conn:
            workflow.put(conn, "request:" + request_id, signature)
            workflow.put(conn, "request_count", count + 1)
        return workshop_state()


@router.post("/turn", dependencies=[Depends(session)])
def turn(body: Turn):
    def apply():
        if body.actor in ("gupta", "sharma", "vikram"):
            with db.get_conn() as conn:
                if not db.one(conn, "SELECT id FROM messages WHERE chat_id=? AND sender='agent'", (body.actor,)):
                    raise HTTPException(409, "Approve an enquiry to this supplier before simulating a reply")
        handlers.handle_turn(body.actor, body.text, source="typed", direct=True)
    return once(body.request_id, body.model_dump(exclude={"request_id"}), apply)


class Invoice(BaseModel):
    rate: float = Field(gt=0, le=10000, allow_inf_nan=False)
    qty: float = Field(gt=0, le=100000, allow_inf_nan=False)
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,80}$")


@router.post("/invoice", dependencies=[Depends(session)])
def invoice(body: Invoice):
    def apply():
        with db.get_conn() as conn:
            fields = {"invoice_no": "G-118", "chat_id": "gupta", "po_number": 451, "item": "CR coil", "qty": body.qty, "unit": "kg", "rate": body.rate, "gst_percent": 18, "freight": 0, "date": db.today(conn), "image": "", "source": "supplied structured fields (not OCR)"}
            columns = list(fields)
            conn.execute(f"INSERT OR REPLACE INTO invoices ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", list(fields.values()))
            db.owner_event(conn, "workshop-invoice", f"Bill G-118: {body.qty:g} kg × ₹{body.rate:g}/kg. diye gaye bill fields, photo OCR nahi.", "document", {"source": fields["source"], "rate": body.rate, "qty": body.qty})
            ratecheck.check_invoice(conn, fields)
            handlers.refresh_summary(conn)
    return once(body.request_id, body.model_dump(exclude={"request_id"}), apply)


class Action(BaseModel):
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,80}$")


@router.post("/later", dependencies=[Depends(session)])
def later(body: Action):
    def apply():
        handlers.simulate_tomorrow()
        handlers.simulate_tomorrow()
    return once(body.request_id, {"action": "later"}, apply)


@router.post("/reset", dependencies=[Depends(session)])
def reset():
    db.init_schema(reset=True, scenario="v6")
    workflow.seed()
    return workshop_state()


@router.post("/voice", dependencies=[Depends(session)])
async def voice(request: Request, audio: UploadFile = File(...)):
    if os.getenv("ALLOW_LIVE_STT", "0") != "1" or not os.getenv("GROQ_API_KEY", "").strip():
        raise HTTPException(503, "Live transcription is off. Type your message or use a labelled demo step.")
    # Smaller public upload limit than the provider's 25MB limit. No recordings are persisted.
    data = await audio.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024:
        raise HTTPException(413, "Recording is too large. Keep it under one minute and 4MB.")
    with db.get_conn() as conn:
        attempts = workflow.get(conn, "voice_attempts", 0)
        if attempts >= 10:
            raise HTTPException(429, "Voice limit reached for this session. You can still type.")
        workflow.put(conn, "voice_attempts", attempts + 1)
    # Global persistent daily cap also bounds new-session abuse and concurrent requests.
    budget_scope = db.SESSION_PATH.set(str(root() / "voice-budget.sqlite"))
    try:
        with db.get_conn() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS budget (day TEXT PRIMARY KEY, used INTEGER NOT NULL)")
            day = time.strftime("%Y-%m-%d", time.gmtime())
            conn.execute("INSERT OR IGNORE INTO budget VALUES (?,0)", (day,))
            used = conn.execute("SELECT used FROM budget WHERE day=?", (day,)).fetchone()[0]
            if used >= int(os.getenv("DAILY_VOICE_LIMIT", "50")):
                raise HTTPException(429, "Daily voice limit reached. You can still type.")
            conn.execute("UPDATE budget SET used=used+1 WHERE day=?", (day,))
    finally:
        db.SESSION_PATH.reset(budget_scope)
    try:
        result = await run_in_threadpool(stt.transcribe, data, audio.filename or "voice.webm", audio.content_type or "audio/webm")
    except stt.AudioError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, "Transcription unavailable. Your message was not sent; retry or type it.") from exc
    if not result or not result.get("text"):
        raise HTTPException(502, "No speech recognised. Please record again or type your message.")
    # Return an editable draft only. The owner reviews recognition before a normal /turn.
    return {"text": result["text"], "confidence": result["confidence"], "source": result["source"], "sent": False}
