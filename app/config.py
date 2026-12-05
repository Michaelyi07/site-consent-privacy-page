"""Environment-only configuration (order convention: config and secrets are
read exclusively from environment variables)."""
from __future__ import annotations

import os
import uuid


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"missing required environment variable: {name}")
    return value


def database_url() -> str:
    return require_env("DATABASE_URL")


def hash_salt() -> str:
    return require_env("CONSENT_HASH_SALT")


def notice_set() -> str:
    return os.environ.get("CONSENT_NOTICE_SET", "A").upper()


def default_org_id() -> uuid.UUID:
    # fictional default for the public site; overridable via env
    return uuid.UUID(os.environ.get(
        "DEFAULT_ORG_ID", "00000000-0000-0000-0000-000000000001"))


def default_site_id() -> uuid.UUID:
    return uuid.UUID(os.environ.get(
        "DEFAULT_SITE_ID", "00000000-0000-0000-0000-000000000002"))
