"""Episode endpoints: save, detail, submit for review."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.config import DISCLAIMER_TEXT, load_settings
from app.db import get_session
from app.models import Episode, utcnow
from app.schemas import (
    EpisodeCreate,
    EpisodeDetailResponse,
    EpisodeSaveResponse,
    EpisodeUpdate,
    SubmitReviewRequest,
    SubmitReviewResponse,
)
from app.services.channels import platform_metadata
from app.services.disclosure import (
    DisclosureValidationError,
    build_warnings,
    find_endorsement_keywords,
    render_disclosure,
    validate_sponsorship,
)

router = APIRouter(prefix="/api/v1", tags=["episodes"])

# A single-tenant demo keeps the default org/site so the snippets stay readable.
DEFAULT_ORG_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
DEFAULT_SITE_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")


def _violation(issues) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": "sponsorship_validation_failed",
            "errors": [issue.as_dict() for issue in issues],
        },
    )


def _load(session: OrmSession, episode_id: uuid.UUID) -> Episode:
    stmt = select(Episode).where(Episode.id == episode_id, Episode.deleted_at.is_(None))
    episode = session.execute(stmt).scalar_one_or_none()
    if episode is None:
        raise HTTPException(status_code=404, detail={"code": "episode_not_found"})
    return episode


def _apply(episode: Episode, payload) -> None:
    for field in ("title", "summary", "is_sponsored", "sponsor_type", "sponsor_disclosure"):
        value = getattr(payload, field, None)
        if value is not None:
            setattr(episode, field, value)


@router.post("/episodes", response_model=EpisodeSaveResponse, status_code=201)
def create_episode(payload: EpisodeCreate, session: OrmSession = Depends(get_session)):
    settings = load_settings()
    issues = validate_sponsorship(
        is_sponsored=payload.is_sponsored,
        sponsor_type=payload.sponsor_type,
        sponsor_disclosure=payload.sponsor_disclosure,
        settings=settings,
    )
    if issues:
        raise _violation(issues)

    episode = Episode(
        org_id=DEFAULT_ORG_ID,
        site_id=DEFAULT_SITE_ID,
        title=payload.title,
        summary=payload.summary,
        is_sponsored=payload.is_sponsored,
        sponsor_type=payload.sponsor_type if payload.is_sponsored else None,
        sponsor_disclosure=payload.sponsor_disclosure if payload.is_sponsored else None,
        endorsement_keywords=find_endorsement_keywords(payload.summary, settings) or None,
    )
    session.add(episode)
    session.commit()
    session.refresh(episode)

    return EpisodeSaveResponse(
        episode=episode,
        warnings=build_warnings(summary=episode.summary, settings=settings),
    )


@router.patch("/episodes/{episode_id}", response_model=EpisodeSaveResponse)
def update_episode(
    episode_id: uuid.UUID,
    payload: EpisodeUpdate,
    session: OrmSession = Depends(get_session),
):
    settings = load_settings()
    episode = _load(session, episode_id)

    target_sponsored = payload.is_sponsored if payload.is_sponsored is not None else episode.is_sponsored
    target_type = payload.sponsor_type if payload.sponsor_type is not None else episode.sponsor_type
    target_body = (
        payload.sponsor_disclosure
        if payload.sponsor_disclosure is not None
        else episode.sponsor_disclosure
    )

    issues = validate_sponsorship(
        is_sponsored=target_sponsored,
        sponsor_type=target_type,
        sponsor_disclosure=target_body,
        settings=settings,
    )
    if issues:
        raise _violation(issues)

    _apply(episode, payload)
    if not episode.is_sponsored:
        episode.sponsor_type = None
        episode.sponsor_disclosure = None

    # Any edit to the summary invalidates a previous confirmation.
    if payload.summary is not None:
        hits = find_endorsement_keywords(payload.summary, settings)
        episode.endorsement_keywords = hits or None
        episode.disclaimer_ack_at = None
        episode.disclaimer_ack_by = None

    session.commit()
    session.refresh(episode)

    return EpisodeSaveResponse(
        episode=episode,
        warnings=build_warnings(summary=episode.summary, settings=settings),
    )


@router.get("/episodes/{episode_id}", response_model=EpisodeDetailResponse)
def episode_detail(episode_id: uuid.UUID, session: OrmSession = Depends(get_session)):
    settings = load_settings()
    episode = _load(session, episode_id)
    return EpisodeDetailResponse(
        episode=episode,
        warnings=build_warnings(summary=episode.summary, settings=settings),
        # Channel 1 of 3: the detail endpoint.
        disclosure=render_disclosure(episode),
    )


@router.post("/episodes/{episode_id}/submit-review", response_model=SubmitReviewResponse)
def submit_review(
    episode_id: uuid.UUID,
    payload: SubmitReviewRequest | None = None,
    session: OrmSession = Depends(get_session),
):
    settings = load_settings()
    episode = _load(session, episode_id)
    acknowledged = bool(payload.disclaimer_ack) if payload is not None else False

    hits = find_endorsement_keywords(episode.summary, settings)
    if hits and not acknowledged:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "disclaimer_not_acknowledged",
                "errors": [
                    {
                        "field": "disclaimer_ack",
                        "code": "disclaimer_ack_required",
                        "message": (
                            "The summary contains endorsement wording; the "
                            f"confirmation item is required: {DISCLAIMER_TEXT}"
                        ),
                        "keywords": hits,
                    }
                ],
            },
        )

    if hits:
        episode.endorsement_keywords = hits
        episode.disclaimer_ack_at = utcnow()

    episode.status = "in_review"
    session.commit()
    session.refresh(episode)

    return SubmitReviewResponse(
        episode=episode,
        status=episode.status,
        disclosure=render_disclosure(episode),
    )


@router.get("/episodes/{episode_id}/platform-metadata")
def episode_platform_metadata(episode_id: uuid.UUID, session: OrmSession = Depends(get_session)):
    episode = _load(session, episode_id)
    # Channel 3 of 3: the external platform export.
    return platform_metadata(episode)
