"""Unit tests for web/logic.js, run in the browser (no Node needed)."""

import pytest


@pytest.fixture
def js(page, site, errors):
    """Evaluate an expression with everything from logic.js in scope as `m`."""
    page.goto(site)

    def run(expression, arg=None):
        return page.evaluate(
            f"async (arg) => {{ const m = await import('/logic.js'); return {expression}; }}", arg
        )

    return run


@pytest.mark.parametrize(
    ("score", "index"),
    [(1, 0), (5.74, 0), (5.75, 1), (10.49, 1), (10.5, 2), (15.25, 3), (20, 3)],
)
def test_category_cut_points(js, score, index):
    assert js("m.categoryIndex(arg)", score) == index


def test_tab_from_hash(js):
    assert js("['#why', '#methods', '', '#nope'].map(m.tabFromHash)") == [
        "why",
        "methods",
        "map",
        "map",
    ]


ROWS = [
    ["county", "Cuyahoga County", "OH", 0, 0, "39035"],
    ["place", "Cleveland Heights", "OH", 0, 0, "1"],
    ["place", "Cleveland", "OH", 0, 0, "2"],
    ["place", "Cleveland", "TN", 0, 0, "3"],
    ["place", "St. Louis", "MO", 0, 0, "4"],
    ["place", "Española", "NM", 0, 0, "5"],
]
STATES = {"OH": "Ohio", "TN": "Tennessee", "MO": "Missouri", "NM": "New Mexico"}


@pytest.mark.parametrize(
    ("query", "ids"),
    [
        ("cleveland", ["2", "3", "1"]),
        ("Cleveland, TN", ["3"]),
        ("cleveland, ohio", ["2", "1"]),
        ("cuyahoga", ["39035"]),
        ("saint louis", ["4"]),
        ("espanola", ["5"]),
        ("c", []),
        ("zzz", []),
    ],
)
def test_search_places(js, query, ids):
    found = js("m.searchPlaces(arg[0], arg[1], arg[2])", [ROWS, STATES, query])
    assert [row[5] for row in found] == ids


BG = {
    "id": "390351000001", "pop": 1975, "nwi": 9.7, "core": 7.0, "r_conn": 6, "r_transit": 15,
    "r_jobmix": 9, "r_hhmix": 7, "transit": 1, "flag": 0, "lever": 1, "peer_lever": 1,
}  # fmt: skip


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, "Biggest opportunity: better-connected streets"),
        ({"peer_lever": 0, "lever": 2}, "most room to grow is transit stops closer to home"),
        ({"peer_lever": 0, "lever": 0}, "top rank on every measure"),
        ({"flag": 1}, "likely a data gap"),
        ({"transit": 0}, "no transit data here"),
    ],
)
def test_block_group_text(js, page, changes, expected):
    html = js("m.blockGroupHtml(arg)", BG | changes)
    text = page.evaluate(
        "h => new DOMParser().parseFromString(h, 'text/html').body.textContent", html
    )
    assert expected in text


def test_layers_go_under_rivers_and_labels(js):
    layers = [
        {"id": "water", "type": "fill"},
        {"id": "waterway", "type": "line"},
        {"id": "building", "type": "fill"},
        {"id": "label_city", "type": "symbol"},
    ]
    assert js("m.insertionPoints(arg)", layers) == {
        "fillBefore": "waterway",
        "lineBefore": "label_city",
        "water": "water",
        "buildings": "building",
    }


def test_no_outline_note_without_a_boundary(js):
    assert js("m.outlineNote(['place', 'X', 'OH', 0, 0, '1', null])") == ""


def test_names_are_escaped(js):
    assert js("m.escapeHtml('<img src=x>')") == "&#60;img src=x&#62;"
