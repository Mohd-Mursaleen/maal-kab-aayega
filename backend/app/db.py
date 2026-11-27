"""SQLite storage. One short transaction per operation, serialized in this process."""

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from .speech import to_speech

BACKEND_DIR = Path(__file__).resolve().parent.parent
LOCK = threading.RLock()
TABLES = ("pending", "messages", "po_lines", "pos", "chats", "state")
SCHEMA = """
CREATE TABLE IF NOT EXISTS chats (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pos (
    po_number INTEGER PRIMARY KEY, chat_id TEXT NOT NULL REFERENCES chats(id),
    due_date TEXT NOT NULL, needed_for TEXT
);
CREATE TABLE IF NOT EXISTS po_lines (
    id INTEGER PRIMARY KEY, po_number INTEGER NOT NULL REFERENCES pos(po_number),
    item TEXT NOT NULL, qty REAL NOT NULL, unit TEXT NOT NULL, due_date TEXT NOT NULL,
    dispatch_date TEXT, status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','dispatched','delayed','received')),
    vehicle_number TEXT, invoice_status TEXT NOT NULL DEFAULT 'pending'
        CHECK(invoice_status IN ('pending','sent')),
    invoice_note TEXT, received_qty REAL NOT NULL DEFAULT 0,
    short_qty REAL NOT NULL DEFAULT 0, eta_note TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, chat_id TEXT NOT NULL REFERENCES chats(id),
    sender TEXT NOT NULL CHECK(sender IN ('user','bot')),
    kind TEXT NOT NULL CHECK(kind IN ('voice','text','alert','pinned','system')),
    text TEXT, speech_text TEXT, transcript TEXT, audio_url TEXT, meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_pinned_per_chat ON messages(chat_id) WHERE kind='pinned';
CREATE TABLE IF NOT EXISTS pending (
    chat_id TEXT PRIMARY KEY REFERENCES chats(id),
    kind TEXT NOT NULL CHECK(kind IN ('confirm','missing','which_po')), payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


@contextmanager
def get_conn():
    path = Path(os.getenv("DB_PATH", str(BACKEND_DIR / "data/mka.db")))
    path.parent.mkdir(parents=True, exist_ok=True)
    with LOCK:
        conn = sqlite3.connect(path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()


def query(conn, sql: str, args=()) -> list[dict]:
    return [dict(row) for row in conn.execute(sql, args).fetchall()]


def one(conn, sql: str, args=()) -> dict | None:
    row = conn.execute(sql, args).fetchone()
    return dict(row) if row else None


def today(conn) -> str:
    return one(conn, "SELECT value FROM state WHERE key='demo_today'")["value"]


def board(conn, chat_id: str | None = None, open_only: bool = False) -> list[dict]:
    sql = "SELECT p.*, c.name AS supplier FROM pos p JOIN chats c ON c.id=p.chat_id"
    rows = query(
        conn,
        sql
        + (" WHERE p.chat_id=?" if chat_id else "")
        + " ORDER BY p.due_date,p.po_number",
        (chat_id,) if chat_id else (),
    )
    result = []
    for po in rows:
        po["lines"] = query(
            conn,
            "SELECT * FROM po_lines WHERE po_number=? ORDER BY id",
            (po["po_number"],),
        )
        if not open_only or any(line["status"] != "received" for line in po["lines"]):
            result.append(po)
    return result


def pending(conn, chat_id: str) -> dict | None:
    row = one(conn, "SELECT * FROM pending WHERE chat_id=?", (chat_id,))
    return (
        {"kind": row["kind"], "payload": json.loads(row["payload_json"])}
        if row
        else None
    )


def set_pending(conn, chat_id: str, kind: str, payload: dict):
    conn.execute(
        "INSERT OR REPLACE INTO pending VALUES (?,?,?)",
        (chat_id, kind, json.dumps(payload)),
    )


def clear_pending(conn, chat_id: str):
    conn.execute("DELETE FROM pending WHERE chat_id=?", (chat_id,))


def message(
    conn,
    chat_id: str,
    text: str,
    *,
    kind="text",
    sender="bot",
    transcript=None,
    audio_url=None,
    meta=None,
) -> dict:
    cursor = conn.execute(
        "INSERT INTO messages(chat_id,sender,kind,text,speech_text,transcript,audio_url,meta_json) VALUES (?,?,?,?,?,?,?,?)",
        (chat_id, sender, kind, text, to_speech(text) if sender == "bot" else None,
         transcript, audio_url, json.dumps(meta or {})),
    )
    return one(conn, "SELECT * FROM messages WHERE id=?", (cursor.lastrowid,))


def snapshot(conn) -> dict:
    chats = query(conn, "SELECT * FROM chats ORDER BY rowid")
    for chat in chats:
        chat["last_message"] = one(
            conn,
            "SELECT * FROM messages WHERE chat_id=? ORDER BY id DESC LIMIT 1",
            (chat["id"],),
        )
        # No read-receipt endpoint yet: unread counts non-pinned bot replies.
        chat["unread"] = conn.execute(
            "SELECT count(*) FROM messages WHERE chat_id=? AND sender='bot' AND kind!='pinned'",
            (chat["id"],),
        ).fetchone()[0]
    return {
        "factory": "Shree Auto Components, Pune",
        "demo_today": today(conn),
        "demo_mode": not bool(os.getenv("GROQ_API_KEY", "").strip()),
        "chats": chats,
        "pos": board(conn),
        "pinned": one(
            conn, "SELECT * FROM messages WHERE chat_id='manager' AND kind='pinned'"
        ),
    }


def init_schema(reset: bool = False):
    with get_conn() as conn:
        if reset:
            for table in TABLES:
                conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.executescript(SCHEMA)
        if "speech_text" not in {row[1] for row in conn.execute("PRAGMA table_info(messages)")}:
            conn.execute("ALTER TABLE messages ADD COLUMN speech_text TEXT")
        for row in query(conn, "SELECT id,text FROM messages WHERE sender='bot' AND speech_text IS NULL"):
            conn.execute("UPDATE messages SET speech_text=? WHERE id=?", (to_speech(row["text"] or ""), row["id"]))
        if conn.execute("SELECT count(*) FROM chats").fetchone()[0]:
            return
        business_day = date.fromisoformat(
            os.getenv("DEMO_TODAY", "2026-11-27")
        ).isoformat()
        conn.execute("INSERT INTO state VALUES ('demo_today',?)", (business_day,))
        conn.executemany(
            "INSERT INTO chats VALUES (?,?,?)",
            [
                ("sharma", "Sharma Fasteners", "supplier"),
                ("gupta", "Gupta Steel", "supplier"),
                ("patel", "Patel Packaging", "supplier"),
                ("store", "Maal Kab Aayega", "storekeeper"),
                ("manager", "Purchase Manager", "manager"),
            ],
        )
        seeds = [
            (
                448,
                "sharma",
                "2026-11-28",
                None,
                [("nut 6x6", 5000, "pcs"), ("washer M6", 2000, "pcs")],
            ),
            (451, "gupta", "2026-11-27", "line 2", [("CR coil", 2, "ton")]),
            (452, "gupta", "2026-12-01", None, [("HR sheet", 1, "ton")]),
            (455, "patel", "2026-11-29", None, [("carton", 800, "pcs")]),
            (456, "patel", "2026-12-02", None, [("carton", 300, "pcs")]),
        ]
        for number, chat, due, needed, lines in seeds:
            conn.execute(
                "INSERT INTO pos VALUES (?,?,?,?)", (number, chat, due, needed)
            )
            conn.executemany(
                "INSERT INTO po_lines(po_number,item,qty,unit,due_date) VALUES (?,?,?,?,?)",
                [(number, item, qty, unit, due) for item, qty, unit in lines],
            )
        for chat, number in (("sharma", 448), ("gupta", 451), ("patel", 455)):
            message(
                conn,
                chat,
                f"Namaste {chat.title()} ji, PO {number} ka update voice note se bhej dijiye.",
            )
        # Imported here to avoid a storage/presentation import cycle.
        from .handlers import refresh_summary

        refresh_summary(conn)
