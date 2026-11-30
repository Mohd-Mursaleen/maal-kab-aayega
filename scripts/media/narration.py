"""Run with python3 scripts/media/narration.py from the worktree.

--prepare validates the paired Hindi script and Roman captions offline.
Live runs reuse matching takes and store the hash of each transcribed MP3.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "frontend/public/audio/story"
LINES = HERE / "lines.json"
LEDGER = HERE / "sarvam-attempts.json"


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def synth(line, dev, mp3, attempts):
    import requests
    if re.search(r"[A-Za-z\d]", dev):
        raise ValueError("Non-speech characters in input")
    if sum(a["characters"] for a in attempts) + len(dev) >= 3000:
        raise RuntimeError("Sarvam character cap reached")
    attempts.append(dict(id=line["id"], characters=len(dev), speech_text=dev,
                         pace=line.get("pace", 1.0)))
    save(LEDGER, attempts)
    res = requests.post("https://api.sarvam.ai/text-to-speech", timeout=75,
                        headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]},
                        json={"text": dev, "target_language_code": "hi-IN",
                              "model": "bulbul:v3", "speaker": line["speaker"],
                              "pace": line.get("pace", 1.0)})
    if not res.ok:
        raise RuntimeError(f"Sarvam HTTP {res.status_code}: {res.text}")
    wav = base64.b64decode(res.json()["audios"][0], validate=True)
    tmp = mp3.with_suffix(".building.mp3")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", "pipe:0", "-ac", "1",
                    "-c:a", "libmp3lame", "-b:a", "48k", str(tmp)], input=wav, check=True)
    tmp.replace(mp3)


def transcribe(mp3):
    import requests
    with mp3.open("rb") as audio:
        response = requests.post("https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
            data={"model": "whisper-large-v3", "language": "hi",
                  "prompt": "हिंदी बातचीत। संख्याएँ शब्दों में लिखें।"},
            files={"file": (mp3.name, audio, "audio/mpeg")}, timeout=75)
    if not response.ok:
        raise RuntimeError(f"Groq HTTP {response.status_code}: {response.text}")
    return response.json()["text"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / "backend"))
    from app.speech import to_speech

    lines = json.loads(LINES.read_text())
    for line in lines:
        dev = line["speech_text"]
        if not dev.strip() or re.search(r"[A-Za-z\d]", dev):
            raise ValueError(f"Expected Hindi words for {line['id']}")
        # Preserve the storyboard’s PO pause while validating the normalized spoken words.
        if to_speech(dev) != dev.replace(":", ","):
            raise ValueError(f"Unnormalized speech for {line['id']}")
    if args.prepare:
        print("Validated", len(lines), "lines")
        return
    if not os.environ.get("MKA_MEDIA_BOOTSTRAP"):
        os.chdir(ROOT)
        os.execv("/bin/sh", ["sh", "-c",
            'set -a; . ./.env; set +a; export MKA_MEDIA_BOOTSTRAP=1 PYTHONDONTWRITEBYTECODE=1; exec "$@"',
            "media", sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]])
    if not all(os.environ.get(k) for k in ("SARVAM_API_KEY", "GROQ_API_KEY")):
        raise SystemExit("Both Sarvam and Groq credentials are required for a live run")
    OUT.mkdir(exist_ok=True, parents=True)
    manifest = OUT / "manifest.json"
    records = {r["id"]: r for r in json.loads(manifest.read_text())} if manifest.exists() else {}
    attempts = json.loads(LEDGER.read_text()) if LEDGER.exists() else []
    for line in lines:
        ident = line["id"]
        mp3 = OUT / f"{line['row']:02d}_{ident}.mp3"
        rec = records.get(ident, {})
        if (not mp3.exists() or line["speech_text"] != rec.get("speech_text")
                or line["speaker"] != rec.get("speaker")
                or line.get("pace", 1.0) != rec.get("pace", 1.0)):
            synth(line, line["speech_text"], mp3, attempts)
            rec = dict(take=rec.get("take", 0) + 1, whisper_text="", flag="awaiting Whisper")
        rec.update(line, file="/audio/story/" + mp3.name)
        rec["duration_s"] = float(subprocess.check_output(["ffprobe", "-v", "error",
            "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)], text=True))
        records[ident] = rec
        save(manifest, list(records.values()))
        digest = hashlib.sha256(mp3.read_bytes()).hexdigest()
        if rec.get("whisper_sha256") == digest:
            continue
        rec["whisper_text"] = transcribe(mp3)
        rec["whisper_sha256"] = digest
        rec["flag"] = "awaiting semantic review"
        save(manifest, list(records.values()))
        print(ident, rec["whisper_text"], flush=True)


if __name__ == "__main__":
    main()
