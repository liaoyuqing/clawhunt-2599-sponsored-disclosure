"""SQLAlchemy models.

Business tables follow the platform convention: id(UUID), org_id, site_id,
created_at, created_by, updated_at, deleted_at (soft delete). No money column
exists anywhere: the service records whether an episode is sponsored and what
disclosure wording accompanies it, never a price.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, JSON, String, Text, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Episode(Base):
    """A podcast episode of the founder column module."""

    __tablename__ = "podcast_episode"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")

    is_sponsored: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sponsor_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sponsor_disclosure: Mapped[str | None] = mapped_column(String(200), nullable=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")

    # Endorsement wording seen in the summary when the draft was last saved.
    endorsement_keywords: Mapped[list | None] = mapped_column(JSON, nullable=True)
    disclaimer_ack_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    disclaimer_ack_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
