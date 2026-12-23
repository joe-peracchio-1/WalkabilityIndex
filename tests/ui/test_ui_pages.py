"""Browser tests for the page: tabs, search, map clicks, disclosures and the phone layout."""

import re

import pytest
from playwright.sync_api import expect


@pytest.fixture
def home(page, site, errors):
    page.goto(site)
    yield page
    assert errors == []


def ready(page):
    expect(page.locator("#map")).to_have_attribute("data-ready", "true", timeout=15000)


def test_headline_and_age_notice(home):
    expect(home.locator("#national")).to_contain_text("60%")
    expect(home.locator(".map-view .notice")).to_contain_text("released by EPA in 2021")


@pytest.mark.parametrize(
    ("tab", "heading"),
    [("Why it matters", "Why walkability matters"), ("Data and methods", "Data and methods")],
)
def test_tabs(home, tab, heading):
    home.get_by_role("link", name=tab).click()
    expect(home.get_by_role("heading", level=1, name=heading)).to_be_visible()
    expect(home.locator("#map")).to_be_hidden()
    home.get_by_role("link", name="Map", exact=True).click()
    expect(home.locator("#map")).to_be_visible()


def test_direct_link_to_methods_has_disclosures(page, site, errors):
    page.goto(f"{site}/#methods")
    body = page.locator("[data-view=methods]")
    expect(body).to_contain_text("This is not current data")
    expect(body).to_contain_text("with help from Claude, an AI assistant")
    assert errors == []


def test_title_is_shown_in_capitals(home):
    assert home.locator(".brand").inner_text() == "CAN YOU WALK THERE?"
    assert home.title().startswith("CAN YOU WALK THERE?")


@pytest.mark.parametrize(
    ("name", "url"),
    [
        ("LinkedIn", "https://www.linkedin.com/in/joe-peracchio/"),
        ("GitHub", "https://github.com/joe-peracchio-1/WalkabilityIndex"),
        ("Code on GitHub", "https://github.com/joe-peracchio-1/WalkabilityIndex"),
    ],
)
def test_profile_links_open_in_a_new_tab(page, site, errors, name, url):
    page.goto(f"{site}/#methods")
    link = page.get_by_role("link", name=name, exact=True)
    expect(link).to_have_attribute("href", url)
    expect(link).to_have_attribute("target", "_blank")
    assert errors == []


def test_score_toggle(home):
    core = home.get_by_role("button", name="Without transit")
    core.click()
    expect(core).to_have_attribute("aria-pressed", "true")
    expect(home.locator("#score-note")).to_contain_text("Leaves out transit")


def test_metro_profile(home):
    home.get_by_text("Compare metro areas").click()
    home.locator("#metro").select_option(label="Cleveland-Elyria, OH")
    expect(home.locator("#metro-detail")).to_contain_text("average score 10.2")


def test_county_click(home):
    ready(home)
    home.locator("#map canvas").click()
    expect(home.locator("#detail")).to_contain_text("Cuyahoga County, Ohio")
    expect(home.locator("#national")).to_be_hidden()


def test_search_then_neighborhood_click_then_back(home):
    ready(home)
    home.get_by_label("Find your town").fill("cleveland")
    home.get_by_role("button", name="Cleveland, OH").click()
    ready(home)
    home.locator("#map canvas").click()
    expect(home.locator("#detail")).to_contain_text(re.compile("block group 390351000001"))
    expect(home.locator("#detail")).to_contain_text("Biggest opportunity")
    home.get_by_role("button", name="Back to the national view").click()
    expect(home.locator("#national")).to_be_visible()


def test_map_draws_at_phone_size(page, site, errors):
    page.set_viewport_size({"width": 375, "height": 740})
    page.goto(site)
    ready(page)
    assert page.locator("#map canvas").bounding_box()["height"] > 300
    assert errors == []


@pytest.mark.parametrize(
    ("query", "result", "note"),
    [
        ("cleveland", "Cleveland, OH", "boundary of the town of Cleveland"),
        ("cuyahoga", "Cuyahoga County, OH (county)", "boundary of Cuyahoga County"),
    ],
)
def test_search_outlines_the_town_or_county(home, query, result, note):
    ready(home)
    expect(home.locator("#map")).to_have_attribute("data-outlined", "false")
    home.get_by_label("Find your town").fill(query)
    home.get_by_role("button", name=result).click()
    ready(home)
    expect(home.locator("#map")).to_have_attribute("data-outlined", "true")
    expect(home.locator("#search-note")).to_contain_text(note)


def test_map_still_works_without_the_street_map(page, site, errors):
    page.unroute("https://tiles.openfreemap.org/**")
    page.route("https://tiles.openfreemap.org/**", lambda route: route.abort())
    page.goto(site)
    ready(page)
    page.locator("#map canvas").click()
    expect(page.locator("#detail")).to_contain_text("Cuyahoga County")
    assert errors == []


def test_search_without_a_match(home):
    home.get_by_label("Find your town").fill("zzzz")
    expect(home.locator("#results")).to_contain_text("No town or county")


@pytest.mark.parametrize("tab", ["map", "why", "methods"])
def test_phone_has_no_sideways_scroll(page, site, errors, tab):
    page.set_viewport_size({"width": 375, "height": 740})
    page.goto(f"{site}/#{tab}")
    expect(page.locator(f"[data-view={tab}]")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 375
    assert errors == []


def test_local_server_asks_browsers_to_recheck(page, site, errors):
    assert page.request.get(site).headers["cache-control"] == "no-cache"
    part = page.request.get(f"{site}/data/counties.pmtiles", headers={"Range": "bytes=0-9"})
    assert part.status == 206
    assert part.headers["cache-control"] == "no-cache"
