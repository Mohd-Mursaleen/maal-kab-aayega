import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, HTMLResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

BACKEND_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = (
    BACKEND_DIR / os.getenv("FRONTEND_DIST", "../frontend/dist")
).resolve()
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


app = FastAPI(
    title="Maal Kab Aayega", docs_url=None, redoc_url=None, openapi_url=None
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "demo_mode": not os.getenv("GROQ_API_KEY", "").strip(),
        "demo_today": os.getenv("DEMO_TODAY", "2026-11-27"),
    }


app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")
app.mount(
    "/",
    SPAStaticFiles(directory=FRONTEND_DIST, html=True, check_dir=False),
    name="frontend",
)
