"""API routes: current-version endpoint, submission endpoints (visit booking /
membership application) with the stale-version gate, and the /privacy page."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import config, consent_service
from .content_stub import load_privacy_page
from .db import get_session
from .models import SUBJECT_TYPES
from .notices import notice_items

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def org_site_ids(org_id: uuid.UUID | None, site_id: uuid.UUID | None):
    return (org_id or config.default_org_id(), site_id or config.default_site_id())


def _consent_error(exc: consent_service.ConsentError) -> HTTPException:
    payload = {"error": exc.code, "message": exc.message}
    if exc.current_version:
        payload["current_version"] = exc.current_version
    return HTTPException(status_code=422, detail=payload)


# ---------- GET /api/site/consent/current ----------
consent_router = APIRouter()


@consent_router.get("/api/site/consent/current")
def get_current_consent_version(
    org_id: uuid.UUID | None = None,
    site_id: uuid.UUID | None = None,
    session: Session = Depends(get_session),
):
    org_id, site_id = org_site_ids(org_id, site_id)
    cur = consent_service.current_version(session, org_id, site_id)
    if cur is None:
        raise HTTPException(status_code=404, detail={"error": "no_active_version"})
    return {
        "version": cur.version,
        "effective_at": cur.effective_at.isoformat(),
        "summary": cur.summary,
        "content_hash": cur.content_hash,
    }


# ---------- submissions (booking / application) ----------
class SubmissionBody(BaseModel):
    version: str = Field(min_length=1)
    subject_id: uuid.UUID | None = None


def _submit(subject_type: str, body: SubmissionBody, request: Request,
            session: Session):
    org_id, site_id = org_site_ids(None, None)
    # stale-version gate runs BEFORE any database write
    try:
        cur = consent_service.assert_current_version(session, org_id, site_id,
                                                     body.version)
    except consent_service.ConsentError as exc:
        raise _consent_error(exc) from exc
    subject_id = body.subject_id or uuid.uuid4()  # stub: real id comes from the
    # booking/application ticket (integration point documented in README)
    ip = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "")
    record = consent_service.record_consent(session, org_id, site_id, cur,
                                            subject_type, subject_id, ip, user_agent)
    return {
        "status": "created",
        "consent_record_id": str(record.id),
        "subject_type": subject_type,
        "subject_id": str(subject_id),
        "version": record.version,
    }


submissions_router = APIRouter()


@submissions_router.post("/api/site/visit-bookings", status_code=201)
def submit_visit_booking(body: SubmissionBody, request: Request,
                         session: Session = Depends(get_session)):
    return _submit("visit_booking", body, request, session)


@submissions_router.post("/api/site/membership-applications", status_code=201)
def submit_membership_application(body: SubmissionBody, request: Request,
                                  session: Session = Depends(get_session)):
    return _submit("membership_application", body, request, session)


# ---------- GET /privacy ----------
pages_router = APIRouter()


@pages_router.get("/privacy", response_class=HTMLResponse)
def privacy_page(request: Request, session: Session = Depends(get_session)):
    org_id, site_id = org_site_ids(None, None)
    # same source as the stale-version gate: no drift between the page and the check
    cur = consent_service.current_version(session, org_id, site_id)
    if cur is None:
        raise HTTPException(status_code=503, detail="no active privacy version")
    page = load_privacy_page()
    effective_date = cur.effective_at.astimezone(timezone.utc).strftime("%Y-%m-%d")
    return templates.TemplateResponse(
        request,
        "privacy.html",
        {
            "version": cur.version,
            "effective_date": effective_date,
            "page": page,
            "notice_items": notice_items(),
            "subject_types": SUBJECT_TYPES,
        },
    )
