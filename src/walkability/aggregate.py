"""Population-weighted roll-ups of block-group walkability."""

import numpy as np
import pandas as pd

# EPA's published category cut points for the 1-20 score.
CATEGORY_EDGES = [0, 5.75, 10.5, 15.25, 20.0001]
CATEGORY_LABELS = ["Least walkable", "Below average", "Above average", "Most walkable"]

SCORES = ["nwi_official", "nwi_corrected", "nwi_core"]

# The Smart Location Database has no employment-mix, intersection or transit inputs for
# these territories (all employment-mix ranks are 1, and three have no street data at all),
# so their scores reflect missing data, not walkability.
TERRITORY_FIPS = {"60", "66", "69", "72", "78"}

STATE_NAMES = {
    "01": "Alabama",
    "02": "Alaska",
    "04": "Arizona",
    "05": "Arkansas",
    "06": "California",
    "08": "Colorado",
    "09": "Connecticut",
    "10": "Delaware",
    "11": "District of Columbia",
    "12": "Florida",
    "13": "Georgia",
    "15": "Hawaii",
    "16": "Idaho",
    "17": "Illinois",
    "18": "Indiana",
    "19": "Iowa",
    "20": "Kansas",
    "21": "Kentucky",
    "22": "Louisiana",
    "23": "Maine",
    "24": "Maryland",
    "25": "Massachusetts",
    "26": "Michigan",
    "27": "Minnesota",
    "28": "Mississippi",
    "29": "Missouri",
    "30": "Montana",
    "31": "Nebraska",
    "32": "Nevada",
    "33": "New Hampshire",
    "34": "New Jersey",
    "35": "New Mexico",
    "36": "New York",
    "37": "North Carolina",
    "38": "North Dakota",
    "39": "Ohio",
    "40": "Oklahoma",
    "41": "Oregon",
    "42": "Pennsylvania",
    "44": "Rhode Island",
    "45": "South Carolina",
    "46": "South Dakota",
    "47": "Tennessee",
    "48": "Texas",
    "49": "Utah",
    "50": "Vermont",
    "51": "Virginia",
    "53": "Washington",
    "54": "West Virginia",
    "55": "Wisconsin",
    "56": "Wyoming",
}

LEVELS = {
    "state": ["STATEFP"],
    "county": ["STATEFP", "COUNTYFP"],
    "cbsa": ["CBSA", "CBSA_Name"],
}


def categorize(score: pd.Series) -> pd.Series:
    return pd.cut(score, CATEGORY_EDGES, labels=CATEGORY_LABELS)


def add_geography_keys(df: pd.DataFrame) -> pd.DataFrame:
    """STATEFP / COUNTYFP are dropped from the clean table; recover them from GEOID20."""
    out = df.copy()
    out["STATEFP"] = out["GEOID20"].str[:2]
    out["COUNTYFP"] = out["GEOID20"].str[:5]
    return out


def rollup(df: pd.DataFrame, level: str, include_territories: bool = False) -> pd.DataFrame:
    """Aggregate populated block groups to `level`, weighting every measure by population.

    Block groups range from a few acres to thousands, so an unweighted mean describes land
    area and block-group counts, not the people who live there.
    """
    keys = LEVELS[level]
    p = add_geography_keys(df[df["is_populated"]])
    if not include_territories:
        p = p[~p["STATEFP"].isin(TERRITORY_FIPS)]
    if level == "cbsa":
        p = p[p["CBSA"].notna()]
    p = p.assign(
        **{f"{s}_cat": categorize(p[s]) for s in SCORES},
        transit_pop=np.where(p["has_transit_data"], p["TotPop"], 0),
    )

    def weighted(g: pd.DataFrame) -> pd.Series:
        pop = g["TotPop"]
        out = {"population": pop.sum(), "block_groups": len(g)}
        for s in SCORES:
            out[f"{s}_mean"] = np.average(g[s], weights=pop)
            shares = pop.groupby(g[f"{s}_cat"], observed=False).sum() / pop.sum()
            for label in CATEGORY_LABELS:
                out[f"{s}_pct_{label.split()[0].lower()}"] = shares[label]
        out["pct_pop_with_transit_data"] = g["transit_pop"].sum() / pop.sum()
        return pd.Series(out)

    result = p.groupby(keys, observed=True).apply(weighted, include_groups=False)
    result = result.reset_index()
    if "STATEFP" in result:
        result.insert(1, "state", result["STATEFP"].map(STATE_NAMES))
    return result
