"""Business rules for sponsored episodes and the single disclosure renderer.

Two rules live here and nowhere else:

1. `validate_sponsorship` - a sponsored episode must carry a sponsor_type from
   the configured list and a disclosure body whose length sits inside the
   configured window.
2. `render_disclosure` - the one and only renderer of the cooperation notice.
   The episode detail endpoint, the RSS item description and the external
   platform metadata export all call this exact function; none of them builds
   the string itself.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config import (
    DISCLAIMER_TEXT,
    SPONSOR_TYPE_LABELS,
    Settings,
    load_settings,
)

# Fallback used when a row is flagged as sponsored but carries no body, which
# can only happen for legacy data written before this rule existed. Keeping the
# prefix invariant matters more than the body here.
FALLBACK_DISCLOSURE_BODY = "本期节目含商业合作内容"


@dataclass(frozen=True)
class DisclosureIssue:
    """One rejected input, addressed to a request field."""

    field: str
    code: str
    message: str

    def as_dict(self) -> dict:
        return {"field": self.field, "code": self.code, "message": self.message}


class DisclosureValidationError(ValueError):
    """Raised when a sponsored episode fails the disclosure rules."""

    def __init__(self, issues: list[DisclosureIssue]) -> None:
        self.issues = issues
        super().__init__("; ".join(issue.message for issue in issues))


def _clean(value: str | None) -> str:
    return (value or "").strip()


def validate_sponsorship(
    *,
    is_sponsored: bool,
    sponsor_type: str | None,
    sponsor_disclosure: str | None,
    settings: Settings | None = None,
) -> list[DisclosureIssue]:
    """Return every rule violation for the sponsorship fields.

    An empty list means the episode may be persisted. When the episode is not
    sponsored the sponsorship fields are not constrained: some drafts keep the
    remaining notes after an employee clears the flag.
    """

    resolved = settings or load_settings()
    issues: list[DisclosureIssue] = []

    if not is_sponsored:
        return issues

    sponsor_type_value = _clean(sponsor_type)
    if not sponsor_type_value:
        issues.append(
            DisclosureIssue(
                field="sponsor_type",
                code="sponsor_type_required",
                message="sponsor_type is required when is_sponsored is true",
            )
        )
    elif sponsor_type_value not in resolved.sponsor_types:
        allowed = "/".join(resolved.sponsor_types)
        issues.append(
            DisclosureIssue(
                field="sponsor_type",
                code="sponsor_type_not_allowed",
                message=f"sponsor_type must be one of {allowed}",
            )
        )

    body = _clean(sponsor_disclosure)
    if not body:
        issues.append(
            DisclosureIssue(
                field="sponsor_disclosure",
                code="sponsor_disclosure_required",
                message="sponsor_disclosure is required when is_sponsored is true",
            )
        )
    else:
        length = len(body)
        if length < resolved.disclosure_min_len or length > resolved.disclosure_max_len:
            issues.append(
                DisclosureIssue(
                    field="sponsor_disclosure",
                    code="sponsor_disclosure_length",
                    message=(
                        "sponsor_disclosure length must be between "
                        f"{resolved.disclosure_min_len} and "
                        f"{resolved.disclosure_max_len} characters, got {length}"
                    ),
                )
            )

    return issues


def find_endorsement_keywords(text: str | None, settings: Settings | None = None) -> list[str]:
    """Return the configured endorsement phrases present in the given text.

    Matching is a plain substring scan over the configured list, so operators
    can extend or replace the defaults through the environment without a code
    change.
    """

    resolved = settings or load_settings()
    haystack = text or ""
    if not haystack:
        return []
    return [word for word in resolved.endorsement_keywords if word in haystack]


def build_warnings(
    *,
    summary: str | None,
    settings: Settings | None = None,
) -> list[dict]:
    """Warnings returned next to a successful save."""

    resolved = settings or load_settings()
    hits = find_endorsement_keywords(summary, resolved)
    if not hits:
        return []
    return [
        {
            "code": "endorsement_wording_detected",
            "field": "summary",
            "keywords": hits,
            "message": (
                "The episode summary contains endorsement wording; an employee "
                "must tick the confirmation item before submitting for review"
            ),
            "requires": DISCLAIMER_TEXT,
        }
    ]


def render_disclosure(episode) -> str:
    """Render the cooperation notice for an episode.

    This is the only implementation in the code base. The detail endpoint, the
    RSS builder and the external platform export all delegate here so the three
    channels can never drift apart.
    """

    settings = load_settings()
    if not getattr(episode, "is_sponsored", False):
        return ""

    prefix = settings.disclosure_prefix
    body = _clean(getattr(episode, "sponsor_disclosure", None))
    if body.startswith(prefix):
        body = body[len(prefix) :].strip()
    if not body:
        body = FALLBACK_DISCLOSURE_BODY

    return f"{prefix}{body}"


def sponsor_type_label(sponsor_type: str | None) -> str:
    """Human readable label used by the export and RSS metadata."""

    return SPONSOR_TYPE_LABELS.get(_clean(sponsor_type), "")
