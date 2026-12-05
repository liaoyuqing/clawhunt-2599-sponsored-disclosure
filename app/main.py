"""ASGI entry point.

The factory lives in `app.factory` so tests can build an application bound to a
throw-away database without touching the default one.

Run locally:

    uvicorn app.main:app --reload
"""

from __future__ import annotations

from app.factory import create_app

app = create_app()

__all__ = ["app"]
