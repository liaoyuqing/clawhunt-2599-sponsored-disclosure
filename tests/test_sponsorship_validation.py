"""AC1: a sponsored episode needs a sponsor type and a disclosure body."""

from __future__ import annotations

import pytest

from tests.conftest import VALID_DISCLOSURE


def test_sponsored_without_disclosure_is_rejected(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload(sponsor_disclosure=None))

    assert response.status_code == 422
    body = response.json()["detail"]
    assert body["code"] == "sponsorship_validation_failed"
    assert [item["field"] for item in body["errors"]] == ["sponsor_disclosure"]
    assert body["errors"][0]["code"] == "sponsor_disclosure_required"


def test_sponsored_with_blank_disclosure_is_rejected(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload(sponsor_disclosure="   "))

    assert response.status_code == 422
    assert response.json()["detail"]["errors"][0]["code"] == "sponsor_disclosure_required"


def test_sponsored_without_sponsor_type_is_rejected(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload(sponsor_type=None))

    assert response.status_code == 422
    body = response.json()["detail"]
    assert [item["field"] for item in body["errors"]] == ["sponsor_type"]
    assert body["errors"][0]["code"] == "sponsor_type_required"


def test_unknown_sponsor_type_is_rejected(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload(sponsor_type="spot_buyer"))

    assert response.status_code == 422
    assert response.json()["detail"]["errors"][0]["code"] == "sponsor_type_not_allowed"


def test_both_fields_missing_reports_two_issues(client, sponsored_payload):
    response = client.post(
        "/api/v1/episodes",
        json=sponsored_payload(sponsor_type=None, sponsor_disclosure=None),
    )

    assert response.status_code == 422
    fields = {item["field"] for item in response.json()["detail"]["errors"]}
    assert fields == {"sponsor_type", "sponsor_disclosure"}


def test_disclosure_shorter_than_window_is_rejected(client, sponsored_payload):
    response = client.post(
        "/api/v1/episodes",
        json=sponsored_payload(sponsor_disclosure="合作支持"),  # 4 characters
    )

    assert response.status_code == 422
    error = response.json()["detail"]["errors"][0]
    assert error["code"] == "sponsor_disclosure_length"
    assert "10" in error["message"] and "80" in error["message"]


def test_disclosure_longer_than_window_is_rejected(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload(sponsor_disclosure="合作" * 41))

    assert response.status_code == 422
    assert response.json()["detail"]["errors"][0]["code"] == "sponsor_disclosure_length"


def test_boundary_lengths_are_accepted(client, sponsored_payload):
    shortest = "合" * 10
    longest = "合" * 80

    first = client.post("/api/v1/episodes", json=sponsored_payload(sponsor_disclosure=shortest))
    second = client.post("/api/v1/episodes", json=sponsored_payload(sponsor_disclosure=longest))

    assert first.status_code == 201
    assert second.status_code == 201


def test_valid_sponsored_episode_is_saved(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload())

    assert response.status_code == 201
    episode = response.json()["episode"]
    assert episode["is_sponsored"] is True
    assert episode["sponsor_type"] == "title_sponsor"
    assert episode["sponsor_disclosure"] == VALID_DISCLOSURE


def test_unsponsored_episode_skips_sponsorship_rules(client):
    response = client.post(
        "/api/v1/episodes",
        json={"title": "第 13 期：无赞助", "summary": "普通节目", "is_sponsored": False},
    )

    assert response.status_code == 201
    assert response.json()["episode"]["is_sponsored"] is False


def test_patch_also_enforces_the_rules(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload()).json()["episode"]

    # PATCH treats an omitted key as "keep the stored value"; clearing the body
    # needs an explicit empty string, which the rule rejects.
    omitted = client.patch(f"/api/v1/episodes/{created['id']}", json={"title": "第 12 期（改）"})
    assert omitted.status_code == 200

    cleared = client.patch(f"/api/v1/episodes/{created['id']}", json={"sponsor_disclosure": ""})
    assert cleared.status_code == 422
    assert cleared.json()["detail"]["errors"][0]["code"] == "sponsor_disclosure_required"


def test_window_is_configurable(client, sponsored_payload, monkeypatch):
    # The stored sample body is 21 characters, so a floor of 30 must reject it.
    monkeypatch.setenv("SPONSOR_DISCLOSURE_MIN_LEN", "30")

    response = client.post("/api/v1/episodes", json=sponsored_payload())

    assert response.status_code == 422
    assert response.json()["detail"]["errors"][0]["code"] == "sponsor_disclosure_length"


def test_sponsor_type_list_is_configurable(client, sponsored_payload, monkeypatch):
    monkeypatch.setenv("SPONSOR_TYPES", "episode_partner")

    response = client.post("/api/v1/episodes", json=sponsored_payload())

    assert response.status_code == 422
    assert response.json()["detail"]["errors"][0]["code"] == "sponsor_type_not_allowed"
