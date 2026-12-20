"""Slim, UI-ready exports: a small attribute table per block group plus tile-ready geometry.

The UI only needs a handful of numbers per block group, so everything else in the clean table
stays behind. Field names are short because they are repeated 220k times inside map tiles.
"""

import shutil
import subprocess

import pandas as pd

from walkability import config, improvement
from walkability.aggregate import TERRITORY_FIPS

EXPORTS = config.ROOT / "data" / "exports"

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
# Tiles stop at zoom 10 (~10 m per tile unit): the map overzooms past that, and every extra
# zoom level roughly doubles the file. Below zoom 10, tippecanoe thins the densest areas.
TILE_ARGS = ["-l", "bg", "-Z4", "-z10", "--drop-densest-as-needed", "--simplification=4"]


def build_tiles(source=EXPORTS / "block_groups.geojsonl", target=TILES) -> None:
    if shutil.which("tippecanoe") is None:
        raise SystemExit("tippecanoe is required: brew install tippecanoe")
    subprocess.run(
        ["tippecanoe", "-o", str(target), *TILE_ARGS, "--force", "--quiet", str(source)],
        check=True,
    )


def main() -> None:
    import geopandas as gpd

    EXPORTS.mkdir(parents=True, exist_ok=True)
    attrs = slim_attributes(pd.read_parquet(config.BLOCK_GROUPS))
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
    print(f"tiles: {TILES.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
