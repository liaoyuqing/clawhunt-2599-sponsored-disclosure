"""AC3: one renderer, one prefix, three channels."""

from __future__ import annotations

import importlib

import pytest

from app.services import channels
from app.services.disclosure import render_disclosure
from tests.conftest import VALID_DISCLOSURE

PREFIX = "【合作内容】"


class FakeEpisode:
    """Minimal stand-in so the renderer can be unit tested in isolation."""

    def __init__(self, **overrides):
        self.id = "00000000-0000-4000-8000-000000000000"
        self.title = "第 12 期"
        self.summary = ""
        self.is_sponsored = True
        self.sponsor_type = "title_sponsor"
        self.sponsor_disclosure = VALID_DISCLOSURE
        for key, value in overrides.items():
            setattr(self, key, value)


def test_render_disclosure_starts_with_the_prefix():
    rendered = render_disclosure(FakeEpisode())

    assert rendered.startswith(PREFIX)
    assert rendered == PREFIX + VALID_DISCLOSURE


def test_render_disclosure_does_not_double_the_prefix():
    rendered = render_disclosure(FakeEpisode(sponsor_disclosure=PREFIX + VALID_DISCLOSURE))

    assert rendered == PREFIX + VALID_DISCLOSURE
    assert rendered.count(PREFIX) == 1


def test_render_disclosure_is_empty_for_unsponsored_episode():
    assert render_disclosure(FakeEpisode(is_sponsored=False)) == ""


def test_prefix_is_configurable(monkeypatch):
    monkeypatch.setenv("DISCLOSURE_PREFIX", "[Ad]")
    importlib.reload(importlib.import_module("app.config"))

    assert render_disclosure(FakeEpisode()) == "[Ad]" + VALID_DISCLOSURE


def test_detail_endpoint_uses_the_renderer(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload()).json()["episode"]

    detail = client.get(f"/api/v1/episodes/{created['id']}")

    assert detail.status_code == 200
    assert detail.json()["disclosure"] == PREFIX + VALID_DISCLOSURE


def test_rss_description_uses_the_renderer(client, sponsored_payload):
    client.post("/api/v1/episodes", json=sponsored_payload())

    feed = client.get("/api/v1/feed/rss")
    document = feed.text

    assert "<description>" + PREFIX + VALID_DISCLOSURE + "</description>" in document


def test_platform_metadata_uses_the_renderer(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload()).json()["episode"]

    meta = client.get(f"/api/v1/episodes/{created['id']}/platform-metadata")

    assert meta.status_code == 200
    assert meta.json()["disclosure"] == PREFIX + VALID_DISCLOSURE
    assert meta.json()["sponsor_type_label"] == "栏目冠名"
    assert set(meta.json()) == {
        "episode_id",
        "title",
        "is_sponsored",
        "sponsor_type",
        "sponsor_type_label",
        "disclosure",
        "summary",
    }


def test_the_three_channels_return_the_same_string(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload()).json()["episode"]

    detail = client.get(f"/api/v1/episodes/{created['id']}").json()["disclosure"]
    meta = client.get(f"/api/v1/episodes/{created['id']}/platform-metadata").json()["disclosure"]
    rss = client.get("/api/v1/feed/rss").text

    assert detail == meta
    assert "<description>" + detail + "</description>" in rss


def test_channels_delegate_to_a_single_implementation():
    """The RSS builder and the export must not format the notice themselves."""

    source = importlib.import_module("app.services.channels")
    text = open(source.__file__, encoding="utf-8").read()

    assert text.count("render_disclosure(") >= 2
    # No local copy of the prefix literal is allowed in the channel module.
    assert PREFIX not in text


def test_no_duplicate_renderer_in_the_code_base():
    """A second definition of the notice format would break the single source."""

    import pathlib

    package_root = pathlib.Path(channels.__file__).resolve().parent.parent
    definitions = []
    for path in package_root.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("def render_disclosure"):
                definitions.append(path.name)

    assert definitions == ["disclosure.py"], definitions
