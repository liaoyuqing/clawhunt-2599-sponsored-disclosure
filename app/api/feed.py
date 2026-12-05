"""RSS feed endpoint for the founder column module."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.db import get_session
from app.models import Episode
from app.services.channels import build_rss

router = APIRouter(prefix="/api/v1", tags=["feed"])


@router.get("/feed/rss")
def rss_feed(request: Request, session: OrmSession = Depends(get_session)):
    stmt = (
        select(Episode)
        .where(Episode.deleted_at.is_(None))
        .order_by(Episode.created_at.desc())
    )
    episodes = list(session.execute(stmt).scalars())
    channel_link = str(request.base_url).rstrip("/")
    # Channel 2 of 3: the RSS item description, built inside build_rss.
    document = build_rss(
        episodes,
        channel_title="Founder Column",
        channel_link=channel_link,
        channel_description="Founder column podcast feed",
    )
    return Response(content=document, media_type="application/rss+xml; charset=utf-8")
