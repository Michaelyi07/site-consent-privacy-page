"""Consent versioning service: current-version lookup, stale-version gate,
append-only consent recording, version publishing.

Framework-free: raises domain exceptions; routes map them to HTTP responses.
"""
from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .models import SiteConsentRecord, SiteConsentVersion


class ConsentError(Exception):
    """Domain error mapped by routes to HTTP 422."""

    def __init__(self, code: str, message: str, current_version: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.current_version = current_version


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def keyed_hash(value: str) -> str:
    """ip_hash / user_agent_hash: HMAC-SHA256 keyed with a per-deployment salt
    (env-only). Raw IP/UA are never stored."""
    return hmac.new(config.hash_salt().encode("utf-8"), value.encode("utf-8"),
                    hashlib.sha256).hexdigest()


def current_version(session: Session, org_id: uuid.UUID,
                    site_id: uuid.UUID) -> SiteConsentVersion | None:
    """The currently effective policy version: latest effective_at <= now,
    soft-deleted rows excluded."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(SiteConsentVersion)
        .where(
            SiteConsentVersion.org_id == org_id,
            SiteConsentVersion.site_id == site_id,
            SiteConsentVersion.deleted_at.is_(None),
            SiteConsentVersion.effective_at <= now,
        )
        .order_by(SiteConsentVersion.effective_at.desc(), SiteConsentVersion.id.desc())
        .limit(1)
    )
    return session.execute(stmt).scalar_one_or_none()


def assert_current_version(session: Session, org_id: uuid.UUID, site_id: uuid.UUID,
                           submitted_version: str) -> SiteConsentVersion:
    """Stale-version gate. Runs BEFORE any database write: a submission whose
    version is not the currently effective one is rejected with a refresh hint
    (old versions and not-yet-effective future versions both fail)."""
    cur = current_version(session, org_id, site_id)
    if cur is None:
        raise ConsentError("no_active_version", "暂无生效的隐私政策版本，请稍后重试")
    if submitted_version != cur.version:
        raise ConsentError(
            "stale_version",
            "隐私政策已更新，请刷新页面后重新勾选同意",
            current_version=cur.version,
        )
    return cur


def record_consent(session: Session, org_id: uuid.UUID, site_id: uuid.UUID,
                   cur: SiteConsentVersion, subject_type: str, subject_id: uuid.UUID,
                   ip: str, user_agent: str,
                   created_by: str = "site-public-form") -> SiteConsentRecord:
    """Append exactly one consent row. INSERT-only: site_consent_record rows are
    never updated (audit trail stays intact when new versions are published)."""
    record = SiteConsentRecord(
        org_id=org_id,
        site_id=site_id,
        subject_type=subject_type,
        subject_id=subject_id,
        version=cur.version,
        consented_at=datetime.now(timezone.utc),
        ip_hash=keyed_hash(ip),
        user_agent_hash=keyed_hash(user_agent),
        created_by=created_by,
    )
    session.add(record)
    session.commit()
    return record


def publish_version(session: Session, org_id: uuid.UUID, site_id: uuid.UUID,
                    version: str, content: str, effective_at: datetime,
                    summary: str, created_by: str = "admin-stub") -> SiteConsentVersion:
    """Publish a policy version (insert-only). Existing consent records are not
    touched. Publishing a future-dated row does not change the current version
    until effective_at is reached."""
    row = SiteConsentVersion(
        org_id=org_id,
        site_id=site_id,
        version=version,
        content_hash=content_hash(content),
        effective_at=effective_at,
        summary=summary,
        created_by=created_by,
    )
    session.add(row)
    session.commit()
    return row
