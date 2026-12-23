"""Slim, UI-ready exports: a small attribute table per block group plus tile-ready geometry.

The UI only needs a handful of numbers per block group, so everything else in the clean table
stays behind. Field names are short because they are repeated 220k times inside map tiles.
"""

import json
import shutil
import subprocess

import pandas as pd

from walkability import config, improvement, places
from walkability.aggregate import TERRITORY_FIPS, rollup

EXPORTS = config.ROOT / "data" / "exports"
WEB_DATA = config.ROOT / "web" / "data"

# Integer codes keep the tiles small; the UI maps them back with these labels.
INPUT_CODES = {None: 0, "D3B": 1, "D4A": 2, "D2B": 3, "D2A": 4}
INPUT_LABELS = {v: improvement.LABELS.get(k, "None") for k, v in INPUT_CODES.items()}

FIELDS = {
    "id": "GEOID20",
    "pop": "TotPop",
    "dens": "D1B",
    "core": "nwi_core",
    "nwi": "nwi_corrected",
    "r_conn": "D3B_Ranked",
    "r_transit": "D4A_Ranked_fixed",
    "r_jobmix": "D2B_Ranked",
    "r_hhmix": "D2A_Ranked",
}


def slim_attributes(df: pd.DataFrame) -> pd.DataFrame:
    """One row per populated, non-territory block group with only what the UI shows."""
    keep = df["is_populated"] & ~df["GEOID20"].str[:2].isin(TERRITORY_FIPS)
    p = df[keep]
    out = pd.DataFrame({short: p[col] for short, col in FIELDS.items()})
    out["dens"] = out["dens"].round(2)
    out["core"] = out["core"].round(1)
    out["nwi"] = out["nwi"].round(1)
    for c in ["r_conn", "r_transit", "r_jobmix", "r_hhmix"]:
        out[c] = out[c].astype("int8")
    out["transit"] = p["has_transit_data"].astype("int8")
    out["flag"] = (improvement.data_flag(df).loc[p.index] != "ok").astype("int8")
    # CBSA is stored as a float; keep it as a plain code like "35620"
    out["metro"] = p["CBSA"].astype("Int64").astype("string").fillna("")
    out["lever"] = improvement.headroom(p)["limiting"].map(INPUT_CODES).astype("int8")
    peer = improvement.peer_gaps(df).loc[p.index, "peer_limiting"]
    out["peer_lever"] = peer.map(INPUT_CODES).fillna(0).astype("int8")
    out["pop"] = out["pop"].astype("int32")
    return out.reset_index(drop=True)


TILES = EXPORTS / "block_groups.pmtiles"
COUNTY_TILES = EXPORTS / "counties.pmtiles"
# Block-group tiles cover zoom 6-10 (the map overzooms past 10; each extra level roughly
# doubles the file). Counties cover the national view below that. The 1.5 MB tile cap keeps
# dense urban cores from being thinned out of mid-zoom tiles, which the 500 KB default did.
TILE_ARGS = [
    "-l", "bg", "-Z6", "-z10", "--drop-densest-as-needed", "--simplification=4",
    "--maximum-tile-bytes=1500000",
]  # fmt: skip
COUNTY_TILE_ARGS = ["-l", "county", "-Z0", "-z8", "--no-tile-size-limit"]


def build_tiles(source=EXPORTS / "block_groups.geojsonl", target=TILES, args=None) -> None:
    if shutil.which("tippecanoe") is None:
        raise SystemExit("tippecanoe is required: brew install tippecanoe")
    subprocess.run(
        ["tippecanoe", "-o", str(target), *(args or TILE_ARGS), "--force", "--quiet", str(source)],
        check=True,
    )


ROLLUP_COLUMNS = {
    "population": "pop",
    "block_groups": "n",
    "nwi_corrected_mean": "nwi",
    "nwi_core_mean": "core",
    "nwi_corrected_pct_least": "pct_least",
    "nwi_corrected_pct_below": "pct_below",
    "nwi_corrected_pct_above": "pct_above",
    "nwi_corrected_pct_most": "pct_most",
    "pct_pop_with_transit_data": "transit",
}


def _records(df: pd.DataFrame) -> list[dict]:
    out = df.copy()
    out["pop"] = out["pop"].astype("int64")
    out["n"] = out["n"].astype("int64")
    out = out.round(3)
    return json.loads(out.to_json(orient="records"))


def metro_levers(df: pd.DataFrame) -> pd.DataFrame:
    """Per metro: population-weighted points each input could add (`gap_*`) and trails
    similar local places by (`lag_*`), skipping block groups flagged as likely data gaps."""
    keep = df["is_populated"] & ~df["GEOID20"].str[:2].isin(TERRITORY_FIPS) & df["CBSA"].notna()
    keep &= improvement.data_flag(df) == "ok"
    p = df[keep]
    p = p.join(improvement.headroom(p)).join(improvement.peer_gaps(df).reindex(p.index))
    cols = [f"gap_{k}" for k in improvement.INPUTS] + [f"lag_{k}" for k in improvement.INPUTS]
    weighted = p[cols].fillna(0).mul(p["TotPop"], axis=0).groupby(p["CBSA"]).sum()
    weighted = weighted.div(p.groupby("CBSA")["TotPop"].sum(), axis=0)
    weighted.index = weighted.index.astype("int64").astype(str)
    return weighted.round(3)


def rollup_tables(df: pd.DataFrame) -> dict[str, list[dict]]:
    """State, county and metro summaries as JSON-ready records."""
    tables = {}
    for name, level, keys in [
        ("states", "state", ["STATEFP", "state"]),
        ("counties", "county", ["COUNTYFP", "STATEFP"]),
    ]:
        r = rollup(df, level).rename(columns=ROLLUP_COLUMNS)
        r = r[[*keys, *ROLLUP_COLUMNS.values()]]
        tables[name] = _records(r.rename(columns={"STATEFP": "state_fips"}))
    m = rollup(df, "cbsa").rename(columns=ROLLUP_COLUMNS)
    m["id"] = m["CBSA"].astype("int64").astype(str)
    m = m.merge(metro_levers(df), left_on="id", right_index=True, how="left")
    m = m.rename(columns={"CBSA_Name": "name"}).drop(columns="CBSA")
    tables["metros"] = _records(m.sort_values("pop", ascending=False))
    return tables


def write_rollups(df: pd.DataFrame, folder=WEB_DATA) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, records in rollup_tables(df).items():
        (folder / f"{name}.json").write_text(json.dumps(records, separators=(",", ":")))
    (folder / "levers.json").write_text(
        json.dumps({str(v): improvement.LABELS.get(k, "None") for k, v in INPUT_CODES.items()})
    )


def county_geometry(tolerance: float = 0.004):
    """County polygons (dissolved block groups) carrying the roll-up scores, for low zooms.

    Block groups at national zoom are unreadable, and tiles that hold them thin out the dense
    urban cores first. Counties give the national picture; block groups take over when zoomed in.
    """
    import geopandas as gpd

    geo = gpd.read_parquet(config.GEOMETRY)
    geo["county"] = geo["GEOID20"].str[:5]
    counties = geo.dissolve(by="county")[["geometry"]].reset_index()
    counties["geometry"] = counties.geometry.simplify(tolerance, preserve_topology=True)
    return counties


def write_county_layer(table: pd.DataFrame, target=None):
    from walkability.aggregate import STATE_NAMES

    target = target or EXPORTS / "counties.geojsonl"
    counties = county_geometry()
    scores = pd.DataFrame(_county_scores(table))
    out = counties.merge(scores, on="county", how="inner")
    out["state"] = out["county"].str[:2].map(STATE_NAMES)
    out.to_file(target, driver="GeoJSONSeq", COORDINATE_PRECISION=4)
    return out


def _county_scores(table: pd.DataFrame) -> list[dict]:
    r = rollup(table, "county").rename(columns=ROLLUP_COLUMNS)
    r = r.rename(columns={"COUNTYFP": "county"})
    r["pop"] = r["pop"].astype("int64")
    return r[["county", "pop", "nwi", "core", "transit"]].round(2).to_dict("records")


def main() -> None:
    import geopandas as gpd

    EXPORTS.mkdir(parents=True, exist_ok=True)
    table = pd.read_parquet(config.BLOCK_GROUPS)
    write_rollups(table)
    attrs = slim_attributes(table)
    attrs.to_parquet(EXPORTS / "block_group_attributes.parquet", index=False)
    geo = gpd.read_parquet(config.GEOMETRY)
    joined = geo.merge(attrs, left_on="GEOID20", right_on="id", how="inner").drop(columns="GEOID20")
    joined.to_file(
        EXPORTS / "block_groups.geojsonl",
        driver="GeoJSONSeq",
        COORDINATE_PRECISION=5,
    )
    print(f"{len(attrs):,} attribute rows, {len(joined):,} with geometry")
    print(f"unmatched: {len(attrs) - len(joined):,}")
    build_tiles()
    write_county_layer(table)
    build_tiles(EXPORTS / "counties.geojsonl", COUNTY_TILES, COUNTY_TILE_ARGS)
    places.write_web_files(table, WEB_DATA)
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    for tiles in (TILES, COUNTY_TILES):
        shutil.copy(tiles, WEB_DATA / tiles.name)
        print(f"{tiles.name}: {tiles.stat().st_size / 1e6:.0f} MB -> {WEB_DATA}")


if __name__ == "__main__":
    main()
