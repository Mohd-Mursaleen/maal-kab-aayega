"""SQLite storage. One short transaction per operation, serialized in this process."""

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from pathlib import Path

from .speech import to_speech
from . import story

BACKEND_DIR = Path(__file__).resolve().parent.parent
LOCK = threading.RLock()
SESSION_PATH = ContextVar("munshi_session_path", default=None)
TABLES = ("dispatch_requests", "challans", "invoices", "pending", "messages", "po_lines", "pos", "chats", "state")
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
    rate REAL NOT NULL DEFAULT 0, arrival_date TEXT, arrival_reported INTEGER NOT NULL DEFAULT 0, vendor_stage TEXT, reported_qty REAL, pickup_by_owner INTEGER DEFAULT 0,
    dispatch_date TEXT, status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','dispatched','delayed','received')),
    vehicle_number TEXT, invoice_status TEXT NOT NULL DEFAULT 'pending'
        CHECK(invoice_status IN ('pending','sent','matched','under_review','below_po')),
    invoice_note TEXT, received_qty REAL NOT NULL DEFAULT 0,
    short_qty REAL NOT NULL DEFAULT 0, eta_note TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, chat_id TEXT NOT NULL REFERENCES chats(id),
    sender TEXT NOT NULL CHECK(sender IN ('user','bot','agent')),
    kind TEXT NOT NULL CHECK(kind IN ('voice','text','alert','pinned','system','document')),
    event_key TEXT UNIQUE, text TEXT, speech_text TEXT, transcript TEXT, audio_url TEXT, duration_s REAL, meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_pinned_per_chat ON messages(chat_id) WHERE kind='pinned';
CREATE TABLE IF NOT EXISTS dispatch_requests (
    chat_id TEXT NOT NULL REFERENCES chats(id), line_id INTEGER NOT NULL REFERENCES po_lines(id),
    requested_date TEXT NOT NULL, request_message_id INTEGER NOT NULL REFERENCES messages(id),
    promised_date TEXT, eta_note TEXT, promise_message_id INTEGER REFERENCES messages(id),
    PRIMARY KEY (chat_id, line_id)
);
CREATE TABLE IF NOT EXISTS invoices (
    invoice_no TEXT PRIMARY KEY, chat_id TEXT NOT NULL REFERENCES chats(id),
    po_number INTEGER NOT NULL REFERENCES pos(po_number), item TEXT NOT NULL,
    qty REAL NOT NULL, unit TEXT NOT NULL, rate REAL NOT NULL, gst_percent REAL NOT NULL,
    freight REAL NOT NULL, date TEXT NOT NULL, image TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS challans (
    challan_no TEXT PRIMARY KEY, chat_id TEXT NOT NULL REFERENCES chats(id),
    po_number INTEGER NOT NULL REFERENCES pos(po_number), item TEXT NOT NULL,
    qty REAL NOT NULL, unit TEXT NOT NULL, vehicle TEXT NOT NULL, image TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pending (
    chat_id TEXT PRIMARY KEY REFERENCES chats(id),
    kind TEXT NOT NULL CHECK(kind IN ('confirm','missing','which_po')), payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


@contextmanager
def get_conn():
    path = Path(SESSION_PATH.get() or os.getenv("DB_PATH", str(BACKEND_DIR / "data/mka.db")))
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


def _record(row):
    record = dict(row)
    if "meta_json" in record:
        record["meta"] = json.loads(record["meta_json"])
    return record


def query(conn, sql: str, args=()) -> list[dict]:
    return [_record(row) for row in conn.execute(sql, args).fetchall()]


def one(conn, sql: str, args=()) -> dict | None:
    row = conn.execute(sql, args).fetchone()
    return _record(row) if row else None


def today(conn) -> str:
    return one(conn, "SELECT value FROM state WHERE key='demo_today'")["value"]


def is_v6(conn) -> bool:
    return bool(one(conn, "SELECT 1 FROM state WHERE key='scenario' AND value=?", (story.V6,)))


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
    duration_s=None,
    meta=None,
    event_key=None,
    spoken=None,
) -> dict:
    cursor = conn.execute(
        "INSERT INTO messages(chat_id,sender,kind,text,speech_text,transcript,audio_url,duration_s,meta_json,event_key) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (chat_id, sender, kind, text, to_speech(spoken or text, spell_unknown=True) if sender != "user" or chat_id == "owner" else None,
         transcript, audio_url, duration_s, json.dumps(meta or {}), event_key),
    )
    return one(conn, "SELECT * FROM messages WHERE id=?", (cursor.lastrowid,))


def owner_event(conn, key, text, kind, meta, *, spoken=None):
    existing = one(conn, "SELECT * FROM messages WHERE event_key=?", (key,))
    if not existing:
        return message(conn, "owner", text, kind=kind, meta=meta, event_key=key, spoken=spoken)
    if (text, kind, meta) != (existing["text"], existing["kind"], existing["meta"]):
        conn.execute(
            "UPDATE messages SET kind=?,text=?,speech_text=?,meta_json=?,audio_url=NULL WHERE id=?",
            (kind, text, to_speech(spoken or text, spell_unknown=True), json.dumps(meta), existing["id"]),
        )
        return one(conn, "SELECT * FROM messages WHERE id=?", (existing["id"],))
    return existing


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
    v6 = is_v6(conn)
    return {
        "factory": "Steel cupboard workshop, Bihar" if v6 else "Shree Auto Components, Pune",
        "demo_today": today(conn),
        "demo_mode": not bool(os.getenv("GROQ_API_KEY", "").strip()),
        "chats": chats,
        "pos": board(conn),
        "pinned": one(
            conn, "SELECT * FROM messages WHERE chat_id='owner' AND kind='pinned'"
        ),
        **({"scenario": story.V6, "dispatch_requests": query(
            conn, "SELECT r.*, l.po_number, l.item FROM dispatch_requests r "
            "JOIN po_lines l ON l.id=r.line_id ORDER BY r.request_message_id"
        )} if v6 else {}),
    }


CHATS = [
    ("owner", "Maal Kab Aayega", "owner"),
    ("sharma", "Sharma Fasteners", "vendor"),
    ("gupta", "Gupta Steel", "vendor"),
    ("patel", "Patel Packaging", "vendor"),
    ("store", "Gate (Shankar)", "store"),
]
ORDERS = [
    (448, "sharma", "2026-11-28", None, [("nut 6x6", 5000, "pcs", 1.20), ("washer M6", 2000, "pcs", .40)]),
    (451, "gupta", "2026-11-27", "line 2", [("CR coil", 2000, "kg", 62)]),
    (452, "gupta", "2026-12-01", None, [("HR sheet", 1000, "kg", 58)]),
    (455, "patel", "2026-11-29", None, [("carton", 800, "pcs", 18)]),
    (456, "patel", "2026-12-02", None, [("carton", 300, "pcs", 18)]),
]


def _columns(conn, table):
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


def _migrate(conn):
    # Rebuild the two tables whose SQLite CHECK constraints changed.
    for table in ("messages", "po_lines"):
        columns = ",".join(_columns(conn, f"old_{table}"))
        conn.execute(f"INSERT INTO {table} ({columns}) SELECT {columns} FROM old_{table}")
        conn.execute(f"DROP TABLE old_{table}")
    conn.execute("INSERT INTO chats VALUES (?,?,?)", CHATS[0])
    for table in ("messages", "pending"):
        conn.execute(f"UPDATE {table} SET chat_id='owner' WHERE chat_id='manager'")
    conn.execute("DELETE FROM chats WHERE id='manager'")
    for chat_id, name, kind in CHATS[1:]:
        conn.execute("UPDATE chats SET name=?,kind=? WHERE id=?", (name, kind, chat_id))
    for number, _, _, _, lines in ORDERS:
        for item, _, unit, rate in lines:
            conn.execute("UPDATE po_lines SET rate=? WHERE po_number=? AND item=?", (rate, number, item))
            if unit == "kg":
                conn.execute("UPDATE po_lines SET qty=qty*1000,received_qty=received_qty*1000,"
                             "short_qty=short_qty*1000,unit='kg' WHERE po_number=? AND unit='ton'", (number,))
    # Unconfirmed voice proposals also carry quantities in the old PO unit.
    for row in query(conn, "SELECT * FROM pending"):
        payload = json.loads(row["payload_json"])
        def convert(node):
            if isinstance(node, dict):
                if node.get("unit") == "ton" and "qty" in node:
                    node.update(unit="kg", qty=node["qty"] * 1000)
                for child in node.values():
                    convert(child)
            elif isinstance(node, list):
                for child in node:
                    convert(child)
        convert(payload)
        set_pending(conn, row["chat_id"], row["kind"], payload)


def init_schema(reset: bool = False, scenario: str = "v5"):
    from .handlers import refresh_summary

    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if reset:
            for table in TABLES:
                conn.execute(f"DROP TABLE IF EXISTS {table}")
        old_columns = _columns(conn, "po_lines")
        migrate = old_columns and "rate" not in old_columns
        if migrate:
            conn.execute("DROP INDEX IF EXISTS one_pinned_per_chat")
            for table in ("messages", "po_lines"):
                conn.execute(f"ALTER TABLE {table} RENAME TO old_{table}")
        for statement in SCHEMA.split(";"):
            if statement.strip():
                conn.execute(statement)
        if "arrival_reported" not in _columns(conn, "po_lines"):
            conn.execute("ALTER TABLE po_lines ADD COLUMN arrival_reported INTEGER NOT NULL DEFAULT 0")
            conn.execute("UPDATE po_lines SET arrival_reported=1 WHERE vendor_stage='arrival' "
                         "OR arrival_date != date(dispatch_date, '+1 day')")
        if migrate:
            _migrate(conn)
        if "speech_text" not in _columns(conn, "messages"):
            conn.execute("ALTER TABLE messages ADD COLUMN speech_text TEXT")
        for row in query(conn, "SELECT id,text FROM messages WHERE (sender!='user' OR chat_id='owner') AND speech_text IS NULL"):
            conn.execute("UPDATE messages SET speech_text=? WHERE id=?", (to_speech(row["text"] or "", spell_unknown=True), row["id"]))
        needs_duration = "duration_s" not in _columns(conn, "messages")
        if needs_duration:
            conn.execute("ALTER TABLE messages ADD COLUMN duration_s REAL")
        if migrate or needs_duration:
            conn.execute("""UPDATE messages SET meta_json=json_set(meta_json, '$.sample', json('true'))
                            WHERE sender='user' AND kind='voice' AND audio_url LIKE '/media/samples/%'""")
            # Existing v4 messages remain visible after an upgrade without a reset.
            conn.execute("""UPDATE messages SET meta_json=json_remove(meta_json, '$.fixture')
                            WHERE json_type(meta_json, '$.fixture') IS NOT NULL""")
            conn.execute("""UPDATE messages SET meta_json=json_set(meta_json, '$.source', ?)
                            WHERE kind='document' AND json_extract(meta_json, '$.source')='fixture (no OCR)'""",
                         ("structured upload",))
            conn.execute("UPDATE invoices SET source='structured upload' WHERE source='fixture (no OCR)'")
        if not one(conn, "SELECT value FROM state WHERE key='story_fixtures'"):
            story.load_fixtures(conn)
        if conn.execute("SELECT count(*) FROM chats").fetchone()[0]:
            if migrate or is_v6(conn):
                refresh_summary(conn)
            return
        v6 = scenario == story.V6
        business_day = story.V6_DAY if v6 else date.fromisoformat(os.getenv("DEMO_TODAY", "2026-11-27")).isoformat()
        conn.execute("INSERT INTO state VALUES ('demo_today',?)", (business_day,))
        chats = CHATS
        if v6:
            conn.execute("INSERT INTO state VALUES ('scenario',?)", (scenario,))
            chats = [("owner", "Munshi", "owner"), *CHATS[1:], story.VIKRAM]
        conn.executemany("INSERT INTO chats VALUES (?,?,?)", chats)
        for number, chat, due, needed, lines in ORDERS:
            if v6 and number == story.COIL_PO:
                needed = "Factory stock"
            conn.execute("INSERT INTO pos VALUES (?,?,?,?)", (number, chat, due, needed))
            conn.executemany(
                "INSERT INTO po_lines(po_number,item,qty,unit,rate,due_date) VALUES (?,?,?,?,?,?)",
                [(number, *line, due) for line in lines],
            )
        if not v6:
            for chat_id, _, kind in CHATS:
                if kind == "vendor":
                    first = board(conn, chat_id)[0]
                    message(conn, chat_id, f"PO {first['po_number']} ka update bhej dijiye.")
        refresh_summary(conn)
