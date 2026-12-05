"""pytest fixtures: real PostgreSQL 16 database (env DATABASE_URL), Alembic
migration run, fresh current version per test. All data fictional."""
from __future__ import annotations

import os
import socket
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent

PG_HOST = os.environ.get("TEST_PG_HOST", "127.0.0.1")
PG_PORT = int(os.environ.get("TEST_PG_PORT", "5433"))
PG_USER = os.environ.get("TEST_PG_USER", "postgres")
TEST_DB = "site_consent_test_3090"
ORG_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
SITE_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")

os.environ["DATABASE_URL"] = f"postgresql+psycopg://{PG_USER}@{PG_HOST}:{PG_PORT}/{TEST_DB}"
os.environ["CONSENT_HASH_SALT"] = "test-salt-3090"
os.environ["CONSENT_NOTICE_SET"] = "A"
os.environ["DEFAULT_ORG_ID"] = str(ORG_ID)
os.environ["DEFAULT_SITE_ID"] = str(SITE_ID)


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    """Create the test database on the real PostgreSQL 16 instance and apply
    the Alembic migration (no create_all shortcut)."""
    admin = psycopg.connect(host=PG_HOST, port=PG_PORT, user=PG_USER, dbname="postgres",
                            autocommit=True)
    with admin.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        cur.execute(f"CREATE DATABASE {TEST_DB}")
    admin.close()

    alembic_cfg = Config(str(ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(alembic_cfg, "head")
    yield
    admin = psycopg.connect(host=PG_HOST, port=PG_PORT, user=PG_USER, dbname="postgres",
                            autocommit=True)
    with admin.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
    admin.close()


@pytest.fixture()
def session_factory():
    from app.db import make_session_factory
    factory = make_session_factory()
    yield factory
    # truncate between tests: keep the DB, reset the data
    with factory() as s:
        s.execute(__import__("sqlalchemy").text(
            "TRUNCATE site_consent_record, site_consent_version CASCADE"))
        s.commit()


@pytest.fixture()
def client(session_factory):
    from app.main import create_app
    return TestClient(create_app())


@pytest.fixture()
def current_v1(session_factory):
    """Publish the current (already effective) policy version 1.0."""
    from app.consent_service import publish_version
    with session_factory() as s:
        row = publish_version(
            s, ORG_ID, SITE_ID,
            version="1.0",
            content="示例隐私政策正文（虚构）：我们仅在您提交表单时收集联系信息……",
            effective_at=datetime.now(timezone.utc) - timedelta(days=1),
            summary="首次发布的隐私政策版本",
        )
    return row


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def live_server(current_v1):
    """Real HTTP server (uvicorn) for the Playwright browser test."""
    import uvicorn
    from app.main import create_app

    port = _free_port()
    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port,
                            log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            import httpx
            httpx.get(base + "/api/site/consent/current", timeout=2)
            break
        except Exception:
            time.sleep(0.2)
    yield base
    server.should_exit = True
    thread.join(timeout=10)
