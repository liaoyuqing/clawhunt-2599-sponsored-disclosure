"""Engine and session plumbing.

The engine is not created at import time: the application factory binds it to
app.state so tests can hand in a throw-away SQLite database while production
reads DATABASE_URL (PostgreSQL 16 via psycopg 3).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session as OrmSession

DEFAULT_DATABASE_URL = ("sqlite:///./var/app.db")


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def _prepare_sqlite_path(target: str) -> None:
    """Create the parent directory of a file backed SQLite database."""

    prefix = "sqlite:///"
    if not target.startswith(prefix):
        return
    remainder = target[len(prefix) :]
    if not remainder or remainder == ":memory:":
        return
    parent = Path(remainder).expanduser().resolve().parent
    parent.mkdir(parents=True, exist_ok=True)


def build_engine(url: str | None = None) -> Engine:
    """Build an engine for DATABASE_URL or the given URL."""

    target = url or database_url()
    kwargs: dict = {"future": True, "pool_pre_ping": True}
    if target.startswith("sqlite"):
        _prepare_sqlite_path(target)
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(target, **kwargs)


def get_session(request: Request) -> Iterator[OrmSession]:
    """FastAPI dependency yielding a session bound to the application engine."""

    factory = request.app.state.session_factory
    session = factory()
    try:
        yield session
    finally:
        session.close()
