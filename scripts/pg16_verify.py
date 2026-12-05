"""Optional PostgreSQL 16 verification.

The script connects to whatever DATABASE_URL points at, creates the episode
table from the SQLAlchemy metadata, drives the real routes, and drops the table
again so the database is left as it was found. Connection details are never
hard coded: they come from the environment.

    set DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:PORT/DBNAME
    python scripts/pg16_verify.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PREFIX = "\u3010\u5408\u4f5c\u5185\u5bb9\u3011"
SAMPLE = "本期节目由示例科技有限公司（虚构）合作支持"
ENDORSEMENT = "听会员企业聊增长，本期推荐购买的两款工具都由会员自述。"

failures = 0


def report(name: str, ok: bool, detail: str = "") -> None:
    global failures
    if not ok:
        failures += 1
    mark = "PASS" if ok else "FAIL"
    line = "[" + mark + "] " + name
    if detail:
        line = line + " :: " + detail
    print(line)


def main() -> int:
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("postgresql"):
        print("DATABASE_URL must point at PostgreSQL; nothing to verify")
        return 2

    # Never print the URL: it may carry credentials.
    print("target dialect: postgresql")

    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from app.factory import create_app
    from app.models import Base

    app = create_app(url)
    engine = app.state.engine

    with engine.connect() as connection:
        version = connection.execute(text("select version()")).scalar_one()
    print("server: " + version.split(" on ")[0])

    payload = {
        "title": "第 12 期：会员企业的第二增长曲线",
        "summary": "本期聊一聊会员企业在存量时代的增长路径。",
        "is_sponsored": True,
        "sponsor_type": "title_sponsor",
        "sponsor_disclosure": SAMPLE,
    }

    with TestClient(app) as client:
        empty = client.post("/api/v1/episodes", json={**payload, "sponsor_disclosure": ""})
        report("AC1 empty disclosure returns 422", empty.status_code == 422, "status=" + str(empty.status_code))

        created = client.post("/api/v1/episodes", json=payload)
        episode_id = created.json()["episode"]["id"]
        report("AC1 valid episode is saved on postgresql", created.status_code == 201, "status=" + str(created.status_code))

        warned = client.post("/api/v1/episodes", json={**payload, "summary": ENDORSEMENT})
        has_warning = bool(warned.json().get("warnings"))
        report("AC2 endorsement wording returns warnings", has_warning, "warnings=" + str(len(warned.json().get("warnings", []))))

        blocked = client.post("/api/v1/episodes/" + episode_id + "/submit-review", json={"disclaimer_ack": False})
        report("AC2 clean summary submits without the tick", blocked.status_code == 200, "status=" + str(blocked.status_code))

        warned_id = warned.json()["episode"]["id"]
        gate = client.post("/api/v1/episodes/" + warned_id + "/submit-review", json={"disclaimer_ack": False})
        report("AC2 endorsement summary without tick returns 422", gate.status_code == 422, "status=" + str(gate.status_code))

        detail = client.get("/api/v1/episodes/" + episode_id).json()["disclosure"]
        meta = client.get("/api/v1/episodes/" + episode_id + "/platform-metadata").json()["disclosure"]
        feed = client.get("/api/v1/feed/rss").text
        same = detail == meta and ("<description>" + detail + "</description>") in feed
        report("AC3 three channels share one string", detail.startswith(PREFIX) and same, detail)

    # Leave the database as found.
    Base.metadata.drop_all(engine)
    with engine.connect() as connection:
        remaining = connection.execute(
            text("select count(*) from information_schema.tables where table_name = 'podcast_episode'")
        ).scalar_one()
    report("cleanup removed the test table", remaining == 0, "remaining=" + str(remaining))
    engine.dispose()

    print()
    print("failures: " + str(failures))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
