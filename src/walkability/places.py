"""Search list, town outlines and headline figures for the web page.

Names and boundaries are from the Census, 2019 (the same vintage as the block groups). Put
these files in `data/raw/`:

    2019_Gaz_counties_national.zip, 2019_Gaz_place_national.zip
        from https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2019_Gazetteer/
    cb_2019_us_place_500k.zip
        from https://www2.census.gov/geo/tiger/GENZ2019/shp/

County bounds come from `data/exports/counties.geojsonl`, written by `walkability.export`.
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
BOUNDARIES_ZIP = config.RAW / "cb_2019_us_place_500k.zip"
EXPORTS = config.ROOT / "data" / "exports"
# Only the outline is drawn, so no feature may be thinned out or collapsed.
OUTLINE_TILE_ARGS = [
    "-l", "place", "-Z4", "-z11", "--no-tile-size-limit", "--no-feature-limit",
    "--no-tiny-polygon-reduction",
]  # fmt: skip


def _read(path) -> pd.DataFrame:
    df = pd.read_csv(path, sep="\t", dtype={"GEOID": str}, encoding="utf-8")
    df.columns = df.columns.str.strip()
    return df


def bounds_by_id(shapes, id_column: str) -> dict[str, list[float]]:
    """id -> [west, south, east, north]. Shapes that wrap the date line are left out."""
    out = {}
    for key, box in zip(shapes[id_column], shapes.geometry.bounds.to_numpy(), strict=True):
        if box[2] - box[0] < 180:
            out[key] = [round(float(v), 4) for v in box]
    return out


def search_index(
    counties: pd.DataFrame, places: pd.DataFrame, bounds: dict | None = None
) -> list[list]:
    """Rows of [kind, name, state, lon, lat, id, bounds], largest land area first within each kind.

    `bounds` maps an id to [west, south, east, north]; rows without one have None.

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
            box = (bounds or {}).get(row.GEOID)
            rows.append([kind, name, row.USPS, lon, lat, row.GEOID, box])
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


def write_outlines(folder) -> dict[str, list[float]]:
    """Town boundaries as vector tiles; returns each town's bounds."""
    import geopandas as gpd

    from walkability.export import build_tiles  # export imports this module

    shapes = gpd.read_file(BOUNDARIES_ZIP, columns=["GEOID"]).to_crs(4326)
    shapes = shapes.rename(columns={"GEOID": "id"})
    EXPORTS.mkdir(parents=True, exist_ok=True)
    source = EXPORTS / "places.geojsonl"
    shapes.to_file(source, driver="GeoJSONSeq", COORDINATE_PRECISION=5)
    build_tiles(source, folder / "places.pmtiles", OUTLINE_TILE_ARGS)
    return bounds_by_id(shapes, "id")


def write_web_files(table: pd.DataFrame, folder) -> None:
    import geopandas as gpd

    missing = [p.name for p in (COUNTIES_ZIP, PLACES_ZIP, BOUNDARIES_ZIP) if not p.exists()]
    if missing:
        raise SystemExit(f"missing in {config.RAW}: {', '.join(missing)} (see walkability.places)")
    folder.mkdir(parents=True, exist_ok=True)
    bounds = write_outlines(folder)
    counties = EXPORTS / "counties.geojsonl"
    if counties.exists():
        bounds |= bounds_by_id(gpd.read_file(counties), "county")
    else:
        print(f"no {counties.name}: county searches will not fit the county on screen")
    index = search_index(_read(COUNTIES_ZIP), _read(PLACES_ZIP), bounds)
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
