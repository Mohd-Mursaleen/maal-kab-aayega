"""Compare basic unit prices; tax and freight never enter this calculation."""
from decimal import Decimal

from . import db


def compare_rates(po_rate, invoice_rate, invoice_qty, received_qty):
    qty = Decimal(str(received_qty if received_qty is not None else invoice_qty))
    excess = (Decimal(str(invoice_rate)) - Decimal(str(po_rate))) * qty
    return qty, excess


def indian_number(value):
    whole, _, fraction = format(Decimal(str(value)), "f").partition(".")
    tail, head = whole[-3:], whole[:-3]
    while head:
        tail, head = head[-2:] + "," + tail, head[:-2]
    fraction = fraction.rstrip("0")
    return tail + ("." + fraction if fraction else "")


def check_invoice(conn, invoice):
    no, po = invoice["invoice_no"], invoice["po_number"]
    line = db.one(conn, "SELECT * FROM po_lines WHERE po_number=? AND item=?", (po, invoice["item"]))
    received = line["received_qty"] if line["status"] == "received" else None
    qty, excess = compare_rates(line["rate"], invoice["rate"], invoice["qty"], received)
    unit = line["unit"]
    agreed = f"Rs {indian_number(line['rate'])}/{unit}"
    meta = {"invoice_no": no, "po_number": po}
    if invoice["rate"] > line["rate"]:
        status = "under_review"
        text = (f"{invoice['chat_id'].title()} ke bill {no} mein Rs {indian_number(invoice['rate'])}/{unit} hai. "
                f"PO {po} mein {agreed} tha. {indian_number(qty)} {unit} pe Rs {indian_number(excess)} zyada, "
                "GST se pehle.")
        if db.is_v6(conn):
            text = (f"PO {po} mein ₹{indian_number(line['rate'])}/{unit} tay tha. "
                    f"Gupta ke bill {no} mein ₹{indian_number(invoice['rate'])}/{unit} hai. "
                    f"{indian_number(qty)} {unit} par ₹{indian_number(excess)} zyada, GST se pehle.")
    elif invoice["rate"] == line["rate"]:
        status = "matched"
        text = f"Bill {no}: rate PO ke barabar ({agreed})."
    else:
        status = "below_po"
        text = f"Bill {no}: rate PO se kam (Rs {indian_number(invoice['rate'])}/{unit})."
    conn.execute("UPDATE po_lines SET invoice_status=? WHERE id=?", (status, line["id"]))
    messages = [db.owner_event(conn, f"rate:{no}", text, "alert" if status == "under_review" else "text", meta)]
    short_key = f"supply:{no}"
    if received is not None and invoice["qty"] > received:
        short = indian_number(invoice["qty"] - received)
        text = f"Bill {no}: tol mein {short} {unit} kam. Bill ki quantity check karo."
        messages.append(db.owner_event(conn, short_key, text, "alert", meta))
    else:
        conn.execute("DELETE FROM messages WHERE event_key=?", (short_key,))
    return messages
