"""Application factory."""

from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from app.api import episodes, feed
from app.db import build_engine
from app.models import Base


def create_app(database_url: str | None = None) -> FastAPI:
    """Build the application and bind its engine.

    Passing an explicit URL lets the offline self-check drive the real routes
    against a throw-away file database.
    """

    engine = build_engine(database_url)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    app = FastAPI(
        title="Membership Space - Sponsored Episode Disclosure",
        version="1.0.0",
        description=(
            "Records whether a founder column episode is sponsored and renders "
            "one unified cooperation notice for the detail page, the RSS feed "
            "and the external platform export."
        ),
    )
    app.state.engine = engine
    app.state.session_factory = factory

    app.include_router(episodes.router)
    app.include_router(feed.router)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app
