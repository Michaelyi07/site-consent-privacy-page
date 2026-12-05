"""AC1: Submitting with an old version number returns 422 (test passed).

Edge cases from the bid: equal-to-current is accepted; a future (not yet
effective) version is also rejected; the check runs BEFORE any DB write, so a
rejected submission leaves site_consent_record untouched.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func as safunc

from app.consent_service import publish_version
from app.models import SiteConsentRecord


def _count(session) -> int:
    return session.execute(
        select(safunc.count()).select_from(SiteConsentRecord)).scalar_one()


def _submit(client, version: str):
    return client.post("/api/site/visit-bookings", json={"version": version})


def test_old_version_returns_422_and_writes_nothing(client, current_v1, session_factory):
    with session_factory() as s:
        before = _count(s)
        resp = _submit(client, "0.9")  # older than the current 1.0
        assert resp.status_code == 422
        detail = resp.json()["detail"]
        assert detail["error"] == "stale_version"
        # the order requires the response to hint at refreshing the page
        assert "刷新页面" in detail["message"]
        assert detail["current_version"] == "1.0"
        after = _count(s)
        assert after == before, "rejected submission must write zero rows"


def test_equal_to_current_version_is_accepted(client, current_v1, session_factory):
    with session_factory() as s:
        before = _count(s)
        resp = _submit(client, "1.0")
        assert resp.status_code == 201
        assert resp.json()["version"] == "1.0"
        assert _count(s) == before + 1


def test_future_version_number_rejected(client, current_v1, session_factory):
    # a version that exists but is not yet effective is NOT the current version
    with session_factory() as s:
        publish_version(
            s, current_v1.org_id, current_v1.site_id,
            version="2.0",
            content="未来版本正文（虚构）",
            effective_at=datetime.now(timezone.utc) + timedelta(days=7),
            summary="尚未生效的未来版本",
        )
        before = _count(s)
        resp = _submit(client, "2.0")
        assert resp.status_code == 422
        assert resp.json()["detail"]["error"] == "stale_version"
        assert _count(s) == before


def test_gate_runs_before_any_write(client, current_v1, session_factory):
    # stale submission on BOTH endpoints leaves zero rows behind
    with session_factory() as s:
        before = _count(s)
        r1 = client.post("/api/site/visit-bookings", json={"version": "0.1"})
        r2 = client.post("/api/site/membership-applications", json={"version": "0.1"})
        assert r1.status_code == 422 and r2.status_code == 422
        assert _count(s) == before


def test_missing_version_is_rejected(client, current_v1):
    resp = client.post("/api/site/visit-bookings", json={})
    assert resp.status_code == 422  # pydantic validation, no version supplied
