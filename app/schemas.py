"""Request and response models."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EpisodeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    is_sponsored: bool = False
    sponsor_type: str | None = None
    sponsor_disclosure: str | None = None


class EpisodeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = None
    is_sponsored: bool | None = None
    sponsor_type: str | None = None
    sponsor_disclosure: str | None = None


class SubmitReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The confirmation item the employee ticks; the server enforces it.
    disclaimer_ack: bool = False


class EpisodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    title: str
    summary: str
    is_sponsored: bool
    sponsor_type: str | None
    sponsor_disclosure: str | None
    status: str
    endorsement_keywords: list[str] | None
    disclaimer_ack_at: datetime | None
    created_at: datetime
    updated_at: datetime


class EpisodeSaveResponse(BaseModel):
    episode: EpisodeOut
    warnings: list[dict] = Field(default_factory=list)


class EpisodeDetailResponse(EpisodeSaveResponse):
    disclosure: str


class SubmitReviewResponse(BaseModel):
    episode: EpisodeOut
    status: str
    disclosure: str
