"""Offline self-check for the sponsored disclosure rules.

The script boots the real application against a throw-away SQLite file and
exercises the real routes, so it proves the behaviour without a network, a
PostgreSQL server or a browser. It covers the three acceptance points and
exits 0 only when every assertion holds.

    python scripts/selfcheck.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PREFIX = "\u3010\u5408\u4f5c\u5185\u5bb9\u3011"
SAMPLE = "本期节目由示例科技有限公司（虚构）合作支持"
ENDORSEMENT_SUMMARY = "听会员企业聊增长，本期推荐购买的两款工具都由会员自述。"

results: list[tuple[str, bool, str]] = []


def check(name: str, passed: bool, detail: str = "") -> None:
    results.append((name, passed, detail))
    mark = "PASS" if passed else "FAIL"
    print(f"[{mark}] {name}" + (f" :: {detail}" if detail else ""))


def main() -> int:
    # The rule settings are read from the environment at call time; keep this
    # run on the shipped defaults.
    for key in (
        "DISCLOSURE_PREFIX",
        "SPONSOR_TYPES",
        "SPONSOR_DISCLOSURE_MIN_LEN",
        "SPONSOR_DISCLOSURE_MAX_LEN",
        "ENDORSEMENT_KEYWORDS",
    ):
        os.environ.pop(key, None)

    from fastapi.testclient import TestClient

    from app.factory import create_app

    workdir = Path(tempfile.mkdtemp(prefix="selfcheck-"))
    database = workdir / "selfcheck.db"
    app = create_app(f"sqlite:///{database.as_posix()}")

    with TestClient(app) as client:
        payload = {
            "title": "第 12 期：会员企业的第二增长曲线",
            "summary": "本期聊一聊会员企业在存量时代的增长路径。",
            "is_sponsored": True,
            "sponsor_type": "title_sponsor",
            "sponsor_disclosure": SAMPLE,
        }

        # ---- AC1 ----
        empty = client.post("/api/v1/episodes", json={**payload, "sponsor_disclosure": ""})
        check(
            "AC1 sponsored with empty disclosure returns 422",
            empty.status_code == 422,
            f"status={empty.status_code} code={empty.json().get('detail', {}).get('code')}",
        )

        missing_type = client.post("/api/v1/episodes", json={**payload, "sponsor_type": None})
        check(
            "AC1 sponsored without sponsor_type returns 422",
            missing_type.status_code == 422,
            f"status={missing_type.status_code}",
        )

        too_short = client.post("/api/v1/episodes", json={**payload, "sponsor_disclosure": "合作支持"})
        check(
            "AC1 disclosure outside the 10-80 window returns 422",
            too_short.status_code == 422,
            f"status={too_short.status_code}",
        )

        created = client.post("/api/v1/episodes", json=payload)
        episode = created.json()["episode"]
        check(
            "AC1 valid sponsored episode is saved",
            created.status_code == 201,
            f"status={created.status_code} id={episode['id']}",
        )

        # ---- AC2 ----
        warned = client.post(
            "/api/v1/episodes",
            json={**payload, "summary": ENDORSEMENT_SUMMARY},
        )
        warnings = warned.json().get("warnings", [])
        check(
            "AC2 endorsement wording returns warnings",
            warned.status_code == 201 and len(warnings) == 1,
            json.dumps(warnings, ensure_ascii=False),
        )
        check(
            "AC2 warning carries the confirmation item",
            bool(warnings) and warnings[0].get("requires") == "节目不为任何会员产品质量背书",
            warnings[0].get("requires", "") if warnings else "no warning",
        )

        warned_id = warned.json()["episode"]["id"]
        blocked = client.post(f"/api/v1/episodes/{warned_id}/submit-review", json={"disclaimer_ack": False})
        check(
            "AC2 submit review without the tick returns 422",
            blocked.status_code == 422,
            f"status={blocked.status_code} code={blocked.json().get('detail', {}).get('code')}",
        )

        allowed = client.post(f"/api/v1/episodes/{warned_id}/submit-review", json={"disclaimer_ack": True})
        check(
            "AC2 submit review with the tick succeeds",
            allowed.status_code == 200 and allowed.json()["status"] == "in_review",
            f"status={allowed.status_code} episode_status={allowed.json().get('status')}",
        )

        # ---- AC3 ----
        detail = client.get(f"/api/v1/episodes/{episode['id']}")
        detail_text = detail.json()["disclosure"]
        check(
            "AC3 detail disclosure starts with the cooperation prefix",
            detail_text.startswith(PREFIX),
            detail_text,
        )

        feed = client.get("/api/v1/feed/rss").text
        check(
            "AC3 RSS item description starts with the same prefix",
            f"<description>{PREFIX}" in feed,
            "rss item description matched" if f"<description>{PREFIX}" in feed else feed[:200],
        )

        meta = client.get(f"/api/v1/episodes/{episode['id']}/platform-metadata").json()
        check(
            "AC3 platform export starts with the same prefix",
            meta["disclosure"].startswith(PREFIX),
            meta["disclosure"],
        )

        check(
            "AC3 the three channels return one identical string",
            detail_text == meta["disclosure"] and f"<description>{detail_text}</description>" in feed,
            f"detail={detail_text}",
        )

        # Same implementation, not three copies.
        from app.services import channels as channel_module

        channel_source = Path(channel_module.__file__).read_text(encoding="utf-8")
        check(
            "AC3 the channel module delegates to render_disclosure",
            channel_source.count("render_disclosure(") >= 2,
            f"call sites in channels.py = {channel_source.count('render_disclosure(')}",
        )
        check(
            "AC3 the channel module holds no copy of the prefix",
            PREFIX not in channel_source,
            "prefix literal absent from channels.py",
        )

        definitions = []
        for path in (ROOT / "app").rglob("*.py"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("def render_disclosure"):
                    definitions.append(path.name)
        check(
            "AC3 exactly one render_disclosure definition exists",
            definitions == ["disclosure.py"],
            f"definitions={definitions}",
        )

        # No price field anywhere: the system records the flag and the wording.
        meta_keys = sorted(meta)
        check(
            "scope no money field is exported",
            not any("price" in key or "amount" in key for key in meta_keys),
            f"keys={meta_keys}",
        )

        # Configurability of the wording list.
        os.environ["ENDORSEMENT_KEYWORDS"] = "闭眼入"
        custom = client.post(
            "/api/v1/episodes",
            json={**payload, "summary": "有会员说这款产品闭眼入就好。"},
        )
        custom_warnings = custom.json().get("warnings", [])
        check(
            "config endorsement keywords are overridable",
            custom.status_code == 201
            and bool(custom_warnings)
            and custom_warnings[0]["keywords"] == ["闭眼入"],
            json.dumps(custom_warnings, ensure_ascii=False),
        )
        os.environ.pop("ENDORSEMENT_KEYWORDS", None)

    app.state.engine.dispose()

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print()
    print(f"checks passed: {passed}/{total}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    try:
        code = main()
    except Exception:  # noqa: BLE001 - the report needs the traceback
        traceback.print_exc()
        code = 2
    print(f"EXIT={code}")
    sys.exit(code)
