"""Runtime configuration.

Every value is read from the process environment at call time, so operators can
override the rule settings without a code change and tests can prove the
overrides take effect. No credential is read or stored here.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_DISCLOSURE_PREFIX = "【合作内容】"
DEFAULT_ENDORSEMENT_KEYWORDS = ("推荐购买", "质量保证", "担保", "官方认证")
DEFAULT_SPONSOR_TYPES = ("title_sponsor", "episode_partner")
DEFAULT_DISCLOSURE_MIN_LEN = 10
DEFAULT_DISCLOSURE_MAX_LEN = 80

# The confirmation item an employee must tick before an episode that carries
# endorsement wording may be submitted for review.
DISCLAIMER_TEXT = "节目不为任何会员产品质量背书"

SPONSOR_TYPE_LABELS = {
    "title_sponsor": "栏目冠名",
    "episode_partner": "单期合作",
}


def _env_int(name: str, fallback: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return fallback
    try:
        return int(raw.strip())
    except ValueError:
        return fallback


def _env_tuple(name: str, fallback: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.environ.get(name)
    if raw is None:
        return fallback
    parts = tuple(item.strip() for item in raw.replace("，", ",").split(","))
    kept = tuple(item for item in parts if item)
    return kept or fallback


@dataclass(frozen=True)
class Settings:
    """Rule settings resolved from the environment."""

    disclosure_prefix: str
    sponsor_types: tuple[str, ...]
    disclosure_min_len: int
    disclosure_max_len: int
    endorsement_keywords: tuple[str, ...]


def load_settings() -> Settings:
    """Read the rule settings from the environment on every call."""

    prefix = os.environ.get("DISCLOSURE_PREFIX", DEFAULT_DISCLOSURE_PREFIX)
    return Settings(
        disclosure_prefix=prefix or DEFAULT_DISCLOSURE_PREFIX,
        sponsor_types=_env_tuple("SPONSOR_TYPES", DEFAULT_SPONSOR_TYPES),
        disclosure_min_len=_env_int("SPONSOR_DISCLOSURE_MIN_LEN", DEFAULT_DISCLOSURE_MIN_LEN),
        disclosure_max_len=_env_int("SPONSOR_DISCLOSURE_MAX_LEN", DEFAULT_DISCLOSURE_MAX_LEN),
        endorsement_keywords=_env_tuple("ENDORSEMENT_KEYWORDS", DEFAULT_ENDORSEMENT_KEYWORDS),
    )
