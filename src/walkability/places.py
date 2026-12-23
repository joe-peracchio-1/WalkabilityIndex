"""Search list and headline figures for the web page.

Names come from the Census 2019 gazetteer (the same vintage as the block groups). Put these
two files in `data/raw/`, from
https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2019_Gazetteer/ :

    2019_Gaz_counties_national.zip
    2019_Gaz_place_national.zip
"""

import json

import numpy as np
import pandas as pd

from walkability import config
from walkability.aggregate import STATE_NAMES, TERRITORY_FIPS, categorize

COUNTIES_ZIP = config.RAW / "2019_Gaz_counties_national.zip"
PLACES_ZIP = config.RAW / "2019_Gaz_place_national.zip"

# The gazetteer appends the legal type to every place name ("Cleveland city").
PLACE_SUFFIX = (
    r"\s+(?:city and borough|metropolitan government|consolidated government|unified government|"
    r"urban county|city|town|village|borough|municipality|CDP|comunidad|zona urbana)"
    r"(?:\s+\(balance\))?$"
)
ZOOM = {"county": 9, "place": 11.5}


def _read(path) -> pd.DataFrame:
    df = pd.read_csv(path, sep="\t", dtype={"GEOID": str}, encoding="utf-8")
    df.columns = df.columns.str.strip()
    return df


def search_index(counties: pd.DataFrame, places: pd.DataFrame) -> list[list]:
    """Rows of [kind, name, state, lon, lat, id], largest land area first within each kind.

    Arrays instead of objects keep the file small: it holds about 32,000 names.
    """
    rows = []
    for kind, df in (("county", counties), ("place", places)):
        df = df[~df["GEOID"].str[:2].isin(TERRITORY_FIPS)]
        df = df.sort_values("ALAND", ascending=False)
        names = df["NAME"]
        if kind == "place":
            names = names.str.replace(PLACE_SUFFIX, "", regex=True)
        for name, row in zip(names, df.itertuples(index=False), strict=True):
            lon, lat = round(float(row.INTPTLONG), 4), round(float(row.INTPTLAT), 4)
            rows.append([kind, name, row.USPS, lon, lat, row.GEOID])
    return rows


def national_summary(df: pd.DataFrame) -> dict:
    """Share of residents in each score category, over populated non-territory block groups."""
    keep = df["is_populated"] & ~df["GEOID20"].str[:2].isin(TERRITORY_FIPS)
    p = df[keep]
    share = p["TotPop"].groupby(categorize(p["nwi_corrected"]), observed=False).sum()
    share = share / p["TotPop"].sum()
    return {
        "population": int(p["TotPop"].sum()),
        "mean": round(float(np.average(p["nwi_corrected"], weights=p["TotPop"])), 2),
        "pct_below_average": round(float(share.iloc[:2].sum()), 4),
    }


def write_web_files(table: pd.DataFrame, folder) -> None:
    missing = [p.name for p in (COUNTIES_ZIP, PLACES_ZIP) if not p.exists()]
    if missing:
        raise SystemExit(f"missing in {config.RAW}: {', '.join(missing)} (see walkability.places)")
    folder.mkdir(parents=True, exist_ok=True)
    index = search_index(_read(COUNTIES_ZIP), _read(PLACES_ZIP))
    (folder / "places.json").write_text(
        json.dumps({"states": _state_abbreviations(index), "rows": index}, separators=(",", ":"))
    )
    (folder / "national.json").write_text(json.dumps(national_summary(table)))


def _state_abbreviations(index: list[list]) -> dict[str, str]:
    """Postal code -> state name, so a search can say either."""
    fips = {row[5][:2]: row[2] for row in index}
    return {abbr: STATE_NAMES[code] for code, abbr in fips.items()}


def main() -> None:
    write_web_files(pd.read_parquet(config.BLOCK_GROUPS), config.ROOT / "web" / "data")


if __name__ == "__main__":
    main()
