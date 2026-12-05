"""SQLAlchemy engine/session. DATABASE_URL comes from the environment only."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from . import config


def get_engine():
    return create_engine(config.database_url(), pool_pre_ping=True, future=True)


def make_session_factory():
    return sessionmaker(bind=get_engine(), expire_on_commit=False, future=True)


def get_session():
    factory = make_session_factory()
    session: Session = factory()
    try:
        yield session
    finally:
        session.close()
