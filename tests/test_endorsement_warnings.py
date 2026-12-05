"""AC2: endorsement wording produces warnings and blocks review without a tick."""

from __future__ import annotations

import pytest

ENDORSEMENT_SUMMARY = "听会员企业聊增长，本期推荐购买的两款工具都由会员自述。"


def test_endorsement_wording_returns_warnings_on_create(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload(summary=ENDORSEMENT_SUMMARY))

    assert response.status_code == 201
    body = response.json()
    assert len(body["warnings"]) == 1
    warning = body["warnings"][0]
    assert warning["code"] == "endorsement_wording_detected"
    assert warning["keywords"] == ["推荐购买"]
    assert warning["requires"] == "节目不为任何会员产品质量背书"
    assert body["episode"]["endorsement_keywords"] == ["推荐购买"]


def test_every_default_keyword_is_detected(client, sponsored_payload):
    for word in ("推荐购买", "质量保证", "担保", "官方认证"):
        response = client.post(
            "/api/v1/episodes",
            json=sponsored_payload(summary=f"本期有一段关于{word}的说法。"),
        )
        assert response.status_code == 201, word
        assert response.json()["warnings"][0]["keywords"] == [word], word


def test_clean_summary_has_no_warnings(client, sponsored_payload):
    response = client.post("/api/v1/episodes", json=sponsored_payload())

    assert response.status_code == 201
    assert response.json()["warnings"] == []
    assert response.json()["episode"]["endorsement_keywords"] is None


def test_warnings_are_returned_on_update(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload()).json()["episode"]

    response = client.patch(
        f"/api/v1/episodes/{created['id']}",
        json={"summary": "补充一句官方认证的说法。"},
    )

    assert response.status_code == 200
    assert response.json()["warnings"][0]["keywords"] == ["官方认证"]


def test_submit_review_without_ack_is_rejected(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload(summary=ENDORSEMENT_SUMMARY))
    episode = created.json()["episode"]

    response = client.post(f"/api/v1/episodes/{episode['id']}/submit-review", json={"disclaimer_ack": False})

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "disclaimer_not_acknowledged"
    assert detail["errors"][0]["field"] == "disclaimer_ack"
    assert detail["errors"][0]["code"] == "disclaimer_ack_required"
    assert detail["errors"][0]["keywords"] == ["推荐购买"]


def test_submit_review_without_body_uses_the_same_gate(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload(summary=ENDORSEMENT_SUMMARY))

    response = client.post(f"/api/v1/episodes/{created.json()['episode']['id']}/submit-review")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "disclaimer_not_acknowledged"


def test_submit_review_with_ack_succeeds_and_is_recorded(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload(summary=ENDORSEMENT_SUMMARY))
    episode_id = created.json()["episode"]["id"]

    response = client.post(f"/api/v1/episodes/{episode_id}/submit-review", json={"disclaimer_ack": True})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "in_review"
    assert body["episode"]["disclaimer_ack_at"] is not None
    assert body["disclosure"].startswith("【合作内容】")


def test_clean_episode_submits_without_ack(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload())

    response = client.post(
        f"/api/v1/episodes/{created.json()['episode']['id']}/submit-review",
        json={"disclaimer_ack": False},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "in_review"


def test_editing_the_summary_invalidates_a_previous_ack(client, sponsored_payload):
    created = client.post("/api/v1/episodes", json=sponsored_payload(summary=ENDORSEMENT_SUMMARY))
    episode_id = created.json()["episode"]["id"]
    assert client.post(
        f"/api/v1/episodes/{episode_id}/submit-review", json={"disclaimer_ack": True}
    ).status_code == 200

    edited = client.patch(f"/api/v1/episodes/{episode_id}", json={"summary": "改回中性描述。"})
    assert edited.status_code == 200
    assert edited.json()["episode"]["disclaimer_ack_at"] is None

    blocked = client.post(f"/api/v1/episodes/{episode_id}/submit-review", json={"disclaimer_ack": False})
    assert blocked.status_code == 200, "a neutral summary needs no confirmation"


def test_keyword_list_is_configurable(client, sponsored_payload, monkeypatch):
    monkeypatch.setenv("ENDORSEMENT_KEYWORDS", "包治百病,闭眼入")

    custom = client.post(
        "/api/v1/episodes",
        json=sponsored_payload(summary="有会员说这款产品闭眼入就好。"),
    )
    assert custom.status_code == 201
    assert custom.json()["warnings"][0]["keywords"] == ["闭眼入"]

    default_word = client.post(
        "/api/v1/episodes",
        json=sponsored_payload(summary="本期有一段关于推荐购买的说法。"),
    )
    assert default_word.status_code == 201
    assert default_word.json()["warnings"] == [], "the override replaces the default list"
