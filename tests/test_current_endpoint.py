"""GET /api/site/consent/current returns the currently effective version."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.consent_service import publish_version


def test_current_endpoint_returns_effective_version(client, current_v1):
    from datetime import datetime
    resp = client.get("/api/site/consent/current")
    assert resp.status_code == 200
    data = resp.json()
    assert data["version"] == "1.0"
    # same instant (tz representation may differ between DB session and JSON)
    returned = datetime.fromisoformat(data["effective_at"])
    assert returned == current_v1.effective_at
    assert data["summary"] == current_v1.summary
    assert len(data["content_hash"]) == 64


def test_current_endpoint_follows_newly_published_version(client, current_v1,
                                                          session_factory):
    with session_factory() as s:
        publish_version(
            s, current_v1.org_id, current_v1.site_id,
            version="1.1",
            content="更新后的政策正文（虚构）",
            effective_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            summary="当前生效的新版本",
        )
    resp = client.get("/api/site/consent/current")
    assert resp.status_code == 200
    assert resp.json()["version"] == "1.1"
