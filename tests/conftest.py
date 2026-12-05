"""Test fixtures: a throw-away file database behind the real app."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.factory import create_app

VALID_DISCLOSURE = "本期节目由示例科技有限公司（虚构）合作支持"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Application bound to a fresh SQLite file, with clean rule settings."""

    for name in (
        "DISCLOSURE_PREFIX",
        "SPONSOR_TYPES",
        "SPONSOR_DISCLOSURE_MIN_LEN",
        "SPONSOR_DISCLOSURE_MAX_LEN",
        "ENDORSEMENT_KEYWORDS",
    ):
        monkeypatch.delenv(name, raising=False)

    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    app = create_app(url)
    with TestClient(app) as test_client:
        yield test_client
    app.state.engine.dispose()


@pytest.fixture()
def sponsored_payload():
    def build(**overrides):
        payload = {
            "title": "第 12 期：会员企业的第二增长曲线",
            "summary": "本期聊一聊会员企业在存量时代的增长路径。",
            "is_sponsored": True,
            "sponsor_type": "title_sponsor",
            "sponsor_disclosure": VALID_DISCLOSURE,
        }
        payload.update(overrides)
        return payload

    return build


@pytest.fixture()
def new_id():
    return str(uuid.uuid4())
