"""AC2: Each successful submission adds 1 new record in site_consent_record
with the correct version number (test passed).

Edge cases from the bid: two submissions produce two rows (append-only, no
upsert); a failed/stale submission produces none; records for
membership_application carry the verbatim enum value; publishing a new version
leaves existing consent records unchanged.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func as safunc

from app.consent_service import publish_version
from app.models import SiteConsentRecord, SUBJECT_TYPES


def _rows(session, org_id, site_id):
    return list(session.execute(
        select(SiteConsentRecord)
        .where(SiteConsentRecord.org_id == org_id,
               SiteConsentRecord.site_id == site_id)
        .order_by(SiteConsentRecord.consented_at)
    ).scalars())


def test_one_submit_adds_exactly_one_row_with_current_version(
        client, current_v1, session_factory):
    with session_factory() as s:
        before = _rows(s, current_v1.org_id, current_v1.site_id)
        resp = client.post("/api/site/visit-bookings", json={"version": "1.0"})
        assert resp.status_code == 201
        after = _rows(s, current_v1.org_id, current_v1.site_id)
        assert len(after) == len(before) + 1
        new = after[-1]
        assert new.version == "1.0" == current_v1.version  # correct version number
        assert new.subject_type == "visit_booking"
        assert new.consented_at is not None
        assert len(new.ip_hash) == 64 and len(new.user_agent_hash) == 64
        # uniform business fields present on the inserted row
        assert new.id is not None and new.org_id and new.site_id
        assert new.created_at is not None and new.created_by
        assert new.updated_at is None and new.deleted_at is None  # append-only


def test_two_submits_produce_two_rows_append_only(client, current_v1, session_factory):
    with session_factory() as s:
        r1 = client.post("/api/site/visit-bookings", json={"version": "1.0"})
        r2 = client.post("/api/site/membership-applications", json={"version": "1.0"})
        assert r1.status_code == 201 and r2.status_code == 201
        rows = _rows(s, current_v1.org_id, current_v1.site_id)
        assert len(rows) == 2  # two rows, no upsert
        assert len({str(r.id) for r in rows}) == 2
        assert all(r.version == "1.0" for r in rows)
        assert {r.subject_type for r in rows} == set(SUBJECT_TYPES)


def test_failed_submission_produces_no_record(client, current_v1, session_factory):
    with session_factory() as s:
        before = len(_rows(s, current_v1.org_id, current_v1.site_id))
        resp = client.post("/api/site/visit-bookings", json={"version": "0.9"})
        assert resp.status_code == 422
        assert len(_rows(s, current_v1.org_id, current_v1.site_id)) == before


def test_publishing_new_version_keeps_old_records_unchanged(
        client, current_v1, session_factory):
    with session_factory() as s:
        resp1 = client.post("/api/site/visit-bookings", json={"version": "1.0"})
        assert resp1.status_code == 201
        old_rows = _rows(s, current_v1.org_id, current_v1.site_id)
        snapshot = [(str(r.id), r.subject_type, str(r.subject_id), r.version,
                     r.consented_at, r.ip_hash, r.user_agent_hash, r.updated_at,
                     r.deleted_at) for r in old_rows]

        # publish version 2.0, effective now
        publish_version(
            s, current_v1.org_id, current_v1.site_id,
            version="2.0",
            content="第二版隐私政策正文（虚构）",
            effective_at=datetime.now(timezone.utc) + timedelta(seconds=2),
            summary="更新版隐私政策",
        )
    # wait until 2.0 is effective, then submit again
    import time
    time.sleep(2.2)
    with session_factory() as s:
        resp2 = client.post("/api/site/visit-bookings", json={"version": "2.0"})
        assert resp2.status_code == 201
        rows = _rows(s, current_v1.org_id, current_v1.site_id)
        assert len(rows) == 2
        assert rows[0].version == "1.0" and rows[1].version == "2.0"
        # old consent record untouched after the new version was published
        snapshot2 = [(str(r.id), r.subject_type, str(r.subject_id), r.version,
                      r.consented_at, r.ip_hash, r.user_agent_hash, r.updated_at,
                      r.deleted_at) for r in rows[:1]]
        assert snapshot2 == snapshot, "old records must stay exactly as they were"
