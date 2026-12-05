"""FastAPI application factory."""
from __future__ import annotations

from fastapi import FastAPI

from .routes import consent_router, pages_router, submissions_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Site Consent Versioning & Privacy Page",
        description="Privacy policy page + consent version management "
        "(order S4-SITE-033 deliverable). Config from environment variables only.",
    )
    app.include_router(consent_router)
    app.include_router(submissions_router)
    app.include_router(pages_router)
    return app


app = create_app()
