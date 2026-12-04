"""Vercel Python serverless entrypoint exposing FastAPI API + static frontend."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.staticfiles import StaticFiles

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402

# Remove root JSON endpoint and Swagger /docs routes on Vercel so frontend/index.html
# and frontend/docs/ serve the web UI & documentation site without shadowing /api/*.
_SHADOWED_PATHS = {"/", "/docs", "/docs/oauth2-redirect"}
app.router.routes[:] = [
    route
    for route in app.router.routes
    if getattr(route, "path", None) not in _SHADOWED_PATHS
]

if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
