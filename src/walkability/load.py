"""Build the clean block-group table and geometry from the raw EPA files."""

import geopandas as gpd
import numpy as np
import pandas as pd

from walkability import config

ID_COLUMNS = ["STATEFP", "COUNTYFP", "TRACTCE", "BLKGRPCE"]
# The CSV stores the GEOIDs as floats in scientific notation, so they are unusable.
CORRUPT_COLUMNS = ["GEOID10", "GEOID20"]


def make_geoid(df: pd.DataFrame) -> pd.Series:
    """Block-group GEOID from its parts: state(2) + county(3) + tract(6) + block group(1)."""
    return (
        df["STATEFP"].astype(int).astype(str).str.zfill(2)
        + df["COUNTYFP"].astype(int).astype(str).str.zfill(3)
        + df["TRACTCE"].astype(int).astype(str).str.zfill(6)
        + df["BLKGRPCE"].astype(int).astype(str)
    )


def fix_d4a_ranks(df: pd.DataFrame) -> pd.Series:
    """Recompute D4A_Ranked where EPA gave a covered block group the no-data rank.

    Covered block groups only ever receive ranks 13-20 (the no-data block groups are tied
    below them). A valid D4A with rank < 13 is a miscoding; use the rank breakpoints
    observed in the rest of the data (a shorter distance means a higher rank).
    """
    covered = df["D4A"].notna()
    good = covered & (df["D4A_Ranked"] >= 13)
    upper_edges = df[good].groupby("D4A_Ranked")["D4A"].max().sort_index(ascending=False)
    # sorted by rank descending, so the edges ascend: rank 20 has the smallest upper edge
    ranks = upper_edges.index.to_numpy()
    edges = upper_edges.to_numpy()
    fixed = df["D4A_Ranked"].astype(float).copy()
    bad = covered & (df["D4A_Ranked"] < 13)
    idx = np.searchsorted(edges, df.loc[bad, "D4A"].to_numpy(), side="left")
    fixed[bad] = ranks[np.minimum(idx, len(ranks) - 1)]
    return fixed


def nwi_from_ranks(df: pd.DataFrame, d4a_col: str = "D4A_Ranked") -> pd.Series:
    w = config.NWI_WEIGHTS
    return (
        df["D3B_Ranked"] * w["D3B_Ranked"]
        + df[d4a_col] * w["D4A_Ranked"]
        + df["D2B_Ranked"] * w["D2B_Ranked"]
        + df["D2A_Ranked"] * w["D2A_Ranked"]
    )


def build_table() -> pd.DataFrame:
    df = pd.read_csv(config.SLD_CSV, low_memory=False).drop(columns=CORRUPT_COLUMNS)
    geoid = make_geoid(df).rename("GEOID20")
    df = pd.concat([geoid, df.drop(columns=ID_COLUMNS + ["OBJECTID"])], axis=1)
    df = df.rename(columns={"NatWalkInd": "nwi_official"})

    # -99999 is a no-data code, not a value. Make it missing.
    numeric = df.select_dtypes("number").columns
    df[numeric] = df[numeric].mask(df[numeric] == config.NODATA)
    df = df.copy()  # defragment after the column-wise mask

    df["is_populated"] = df["TotPop"] > 0
    df["has_transit_data"] = df["D4A"].notna()
    # no-data D4A that still carries a covered-looking rank (zero-pop block group 0 areas)
    df["d4a_rank_orphan"] = ~df["has_transit_data"] & (df["D4A_Ranked"] > 1)
    # valid D4A that EPA ranked as if it had no data
    df["d4a_rank_miscoded"] = df["has_transit_data"] & (df["D4A_Ranked"] < 13)

    df["D4A_Ranked_fixed"] = fix_d4a_ranks(df)
    df["nwi_corrected"] = nwi_from_ranks(df, "D4A_Ranked_fixed")

    # Transit-agnostic view: the three inputs that exist everywhere, reweighted to 1-20.
    w = config.NWI_WEIGHTS
    core_weight = w["D3B_Ranked"] + w["D2B_Ranked"] + w["D2A_Ranked"]
    df["nwi_core"] = (
        df["D3B_Ranked"] * w["D3B_Ranked"]
        + df["D2B_Ranked"] * w["D2B_Ranked"]
        + df["D2A_Ranked"] * w["D2A_Ranked"]
    ) / core_weight
    return df


def build_geometry() -> gpd.GeoDataFrame:
    g = gpd.read_file(config.NWI_GDB, layer=config.NWI_LAYER, columns=["GEOID20"])
    return g.to_crs(4326)


def main() -> None:
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    table = build_table()
    table.to_parquet(config.BLOCK_GROUPS, index=False)
    geo = build_geometry()
    geo.to_parquet(config.GEOMETRY, index=False)
    print(f"{len(table):,} block groups -> {config.BLOCK_GROUPS}")
    print(f"{len(geo):,} polygons -> {config.GEOMETRY}")


if __name__ == "__main__":
    main()
