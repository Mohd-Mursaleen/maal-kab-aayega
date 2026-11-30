"""The replay and its inputs are snapshotted together on seed/reset."""
import json
from pathlib import Path

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "media/fixtures"
SOURCE = "structured upload"
V6 = "v6"
V6_DAY = "2026-11-27"
COIL_PO, NUT_PO = 451, 448
VIKRAM = ("vikram", "Vikram", "vendor")


def load_fixtures(conn):
    def read(path):
        return json.loads((FIXTURES_DIR / path).read_text(encoding="utf-8"))

    fixtures = {
        "invoice:G-118": read("invoices/G-118.json"),
        "challan:G-118": read("challans/G-118-challan.json"),
    }
    conn.execute("INSERT INTO state VALUES ('story_fixtures',?)", (json.dumps(fixtures),))


def fixtures(conn):
    return json.loads(conn.execute("SELECT value FROM state WHERE key='story_fixtures'").fetchone()[0])


def manifest(scenario="v5"):
    def voice(chat, sample_id, step_id=None):
        role = chat if chat in ("owner", "store") else "vendor"
        return dict(id=step_id or sample_id, call=f"{role}_voice", chat=chat, payload={"sample_id": sample_id})

    def document(chat, kind, ref, step_id=None):
        return dict(id=step_id or f"{chat}_{kind}", call="document", chat=chat, payload={"kind": kind, "ref": ref})

    def text(step_id, chat, value):
        return dict(id=step_id, call="text", chat=chat, payload={"text": value})

    if scenario == V6:
        # The voice steps reference the original demo recordings. New dialogue is typed.
        return [
            voice("owner", "owner_ask_status", "delegate"),
            voice("gupta", "gupta_dispatched"),
            document("gupta", "challan", "G-118"),
            text("sharma", "sharma", "Sir, gaadi kharab ho gayi. Nut kal subah niklenge, parso pahunchenge."),
            text("ask-vikram", "owner", "Vikram se poocho, nut aaj bhej sakte hain kya?"),
            text("vikram", "vikram", "Haan sir, nut hain. Aaj shaam bhej dunga."),
            voice("store", "store_received", "gate"),
            document("gupta", "invoice", "G-118", "invoice"),
            voice("owner", "owner_revised_bill", "revise"),
        ]

    return [
        voice("owner", "owner_ask_status"),
        voice("gupta", "gupta_dispatched"),
        document("gupta", "challan", "G-118"),
        voice("sharma", "sharma_tomorrow"),
        voice("owner", "owner_urge_sharma"),
        voice("store", "store_received"),
        document("gupta", "invoice", "G-118"),
        voice("owner", "owner_revised_bill"),
    ]
