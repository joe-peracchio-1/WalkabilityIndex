import pandas as pd

from walkability.places import national_summary, search_index


def gaz(rows):
    return pd.DataFrame(rows, columns=["USPS", "GEOID", "NAME", "ALAND", "INTPTLAT", "INTPTLONG"])


def test_search_index_strips_place_types_and_skips_territories():
    counties = gaz([["OH", "39035", "Cuyahoga County", 5, 41.4, -81.6]])
    places = gaz(
        [
            ["OH", "3916000", "Cleveland city", 3, 41.5, -81.7],
            ["TN", "4752006", "Nashville-Davidson metropolitan government (balance)", 9, 36, -86],
            ["MO", "2938000", "Kansas City city", 8, 39.1, -94.6],
            ["PR", "7200000", "San Juan zona urbana", 9, 18.4, -66.1],
        ]
    )
    rows = search_index(counties, places)
    assert [r[1] for r in rows] == [
        "Cuyahoga County",
        "Nashville-Davidson",
        "Kansas City",
        "Cleveland",
    ]
    assert rows[0] == ["county", "Cuyahoga County", "OH", -81.6, 41.4, "39035"]


def test_national_summary_is_population_weighted():
    df = pd.DataFrame(
        {
            "GEOID20": ["390350000001", "390350000002", "720010000001", "390350000003"],
            "TotPop": [300, 100, 999, 0],
            "is_populated": [True, True, True, False],
            "nwi_corrected": [5.0, 16.0, 1.0, 1.0],
        }
    )
    assert national_summary(df) == {"population": 400, "mean": 7.75, "pct_below_average": 0.75}
