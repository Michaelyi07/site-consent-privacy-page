"""AC3: Version number and effective date are visible at the top of the
/privacy page (screenshot). Browser test with Playwright (chromium, headless).

The page header values must come from the same source the stale-version check
uses: the test fetches GET /api/site/consent/current and compares with what the
page renders. A screenshot is saved to docs/screenshots/privacy_header.png.
"""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT = ROOT / "docs" / "screenshots" / "privacy_header.png"


@pytest.fixture()
def page(live_server):
    from playwright.sync_api import sync_playwright

    current = httpx.get(live_server + "/api/site/consent/current", timeout=10).json()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1024, "height": 800})
        pg = context.new_page()
        yield pg, current
        browser.close()


def test_header_shows_version_and_effective_date_at_top(live_server, page):
    pg, current = page
    pg.goto(live_server + "/privacy", wait_until="networkidle")

    header = pg.locator("[data-testid='consent-version-header']")
    assert header.is_visible()

    version_el = pg.locator("[data-testid='policy-version']")
    date_el = pg.locator("[data-testid='policy-effective-date']")
    assert version_el.is_visible() and date_el.is_visible()

    # same source as the stale-version check: no drift between page and gate
    assert version_el.inner_text().strip() == current["version"]
    assert date_el.inner_text().strip() == current["effective_at"][:10]

    # the header block sits at the TOP of the page, above the policy body
    header_box = header.bounding_box()
    body_box = pg.locator(".policy-body").bounding_box()
    assert header_box is not None and body_box is not None
    assert header_box["y"] < body_box["y"], "header must be above the policy body"
    assert header_box["y"] < 200, "header must be at the top of the viewport"


def test_screenshot_saved(live_server, page):
    pg, current = page
    pg.goto(live_server + "/privacy", wait_until="networkidle")
    SCREENSHOT.parent.mkdir(parents=True, exist_ok=True)
    pg.screenshot(path=str(SCREENSHOT), full_page=True)
    assert SCREENSHOT.exists(), "screenshot for AC3 must exist"
    assert SCREENSHOT.stat().st_size > 10_000, "screenshot must be a real capture"
