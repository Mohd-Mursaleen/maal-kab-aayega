from fastapi import HTTPException

from . import db, story
from .ratecheck import check_invoice


def store_document(conn, chat_id, kind, ref):
    fields = story.fixtures(conn).get(f"{kind}:{ref}")
    if fields is None:
        raise HTTPException(404, "Unknown document reference")
    po = db.one(conn, "SELECT * FROM pos WHERE po_number=?", (fields["po_number"],))
    if not po or po["chat_id"] != chat_id or fields.get("vendor", chat_id) != chat_id:
        raise HTTPException(400, "Document belongs to another vendor")
    line = db.one(conn, "SELECT id FROM po_lines WHERE po_number=? AND item=? AND unit=?",
                  (po["po_number"], fields["item"], fields["unit"]))
    if not line:
        raise HTTPException(400, "Document item or unit differs from PO")
    table, pk = ("invoices", "invoice_no") if kind == "invoice" else ("challans", "challan_no")
    # Column names come from our schema, never the editable JSON.
    columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
    record = {**fields, "chat_id": chat_id, "source": story.SOURCE}
    conn.execute(f"INSERT OR REPLACE INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
                 [record[c] for c in columns])
    record = db.one(conn, f"SELECT * FROM {table} WHERE {pk}=?", (fields[pk],))
    record["source"] = story.SOURCE
    key = f"document:{kind}:{fields[pk]}"
    meta = dict(source=story.SOURCE, image=fields["image"], kind=kind, po_number=po["po_number"])
    message = db.one(conn, "SELECT * FROM messages WHERE event_key=?", (key,))
    if not message:
        message = db.message(conn, chat_id, fields[pk], sender="user", kind="document", meta=meta, event_key=key)
    if kind == "challan":
        conn.execute("UPDATE po_lines SET vehicle_number=? WHERE id=?", (record["vehicle"], line["id"]))
    owner_messages = check_invoice(conn, record) if kind == "invoice" else []
    return dict(message=message, record=record, owner_messages=owner_messages,
                alerts=[m for m in owner_messages if m["kind"] == "alert"])
