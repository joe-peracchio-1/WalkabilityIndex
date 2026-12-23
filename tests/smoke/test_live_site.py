"""Checks against a running site with the real data. Skipped unless SITE_URL is set.

SITE_URL=http://127.0.0.1:8000/ uv run pytest tests/smoke
"""

import os

import pytest
from playwright.sync_api import expect

SITE_URL = os.environ.get("SITE_URL", "").rstrip("/") + "/"
pytestmark = pytest.mark.skipif(SITE_URL == "/", reason="set SITE_URL to check a running site")


@pytest.mark.parametrize("name", ["block_groups", "counties", "places"])
def test_tiles_are_served_in_parts(page, name):
    # Fetch from inside the page, as the map does. A browser asks for ranges uncompressed;
    # a plain HTTP client that accepts gzip gets a slice of the compressed file from Pages.
    page.goto(SITE_URL)
    status, start = page.evaluate(
        """async (url) => {
            const r = await fetch(url, {headers: {Range: "bytes=0-6"}});
            return [r.status, await r.text()];
        }""",
        f"{SITE_URL}data/{name}.pmtiles",
    )
    assert (status, start) == (206, "PMTiles")


def test_map_draws_and_search_works(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(SITE_URL)
    drawing = page.locator("#map")
    expect(page.locator("#national")).to_contain_text("%")
    expect(drawing).to_have_attribute("data-ready", "true", timeout=30000)
    page.get_by_label("Find your town").fill("lakewood, oh")
    page.get_by_role("button", name="Lakewood, OH").click()
    expect(drawing).to_have_attribute("data-outlined", "true", timeout=30000)
    assert errors == []
