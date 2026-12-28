"""Vercel entry point: the whole API as one function, served under /api."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "core" / "src")]

from app.main import app as backend  # noqa: E402


async def app(scope, receive, send):
    # The routes are written without the prefix; drop it if the request carries it.
    if scope["type"] == "http" and scope["path"].startswith("/api/"):
        scope = {**scope, "root_path": "/api"}
    await backend(scope, receive, send)
