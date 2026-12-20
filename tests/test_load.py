import numpy as np
import pandas as pd
import pytest

from walkability import config
from walkability.load import fix_d4a_ranks, make_geoid, nwi_from_ranks

needs_data = pytest.mark.skipif(
    not config.BLOCK_GROUPS.exists(), reason="run `uv run python -m walkability.load` first"
)


def test_make_geoid_keeps_leading_zeros():
    df = pd.DataFrame({"STATEFP": [1], "COUNTYFP": [3], "TRACTCE": [7825], "BLKGRPCE": [4]})
    assert make_geoid(df).tolist() == ["010030078254"]


def test_nwi_formula_weights():
    df = pd.DataFrame(
        {"D3B_Ranked": [20], "D4A_Ranked": [1], "D2B_Ranked": [20], "D2A_Ranked": [20]}
    )
    assert nwi_from_ranks(df).iloc[0] == pytest.approx(20 / 3 + 1 / 3 + 20 / 6 + 20 / 6)


def test_fix_d4a_ranks_only_touches_miscoded_rows():
    # rank 20 = shortest distance; rank 13 = longest
    df = pd.DataFrame(
        {
            "D4A": [100.0, 200.0, 900.0, np.nan, 50.0, 700.0],
            "D4A_Ranked": [20, 19, 13, 1, 1, 1],
        }
    )
    fixed = fix_d4a_ranks(df)
    assert fixed.tolist()[:4] == [20, 19, 13, 1]  # untouched, incl. the no-data row
    assert fixed[4] == 20  # 50 m is within the rank-20 band
    assert fixed[5] == 13  # 700 m is beyond the rank-19 edge


@needs_data
def test_table_integrity():
    df = pd.read_parquet(config.BLOCK_GROUPS)
    assert len(df) == 220_740
    assert df["GEOID20"].is_unique
    assert df["GEOID20"].str.len().eq(12).all()
    assert not (df.select_dtypes("number") == config.NODATA).any().any()


@needs_data
def test_official_score_reproduces_from_ranks():
    df = pd.read_parquet(config.BLOCK_GROUPS)
    assert (nwi_from_ranks(df) - df["nwi_official"]).abs().max() < 1e-6


@needs_data
def test_flag_counts_match_investigation():
    df = pd.read_parquet(config.BLOCK_GROUPS)
    assert df["d4a_rank_orphan"].sum() == 159
    assert df["d4a_rank_miscoded"].sum() == 8
    assert not (df.loc[df["d4a_rank_orphan"], "TotPop"] > 0).any()
    corrected = df[df["d4a_rank_miscoded"]]
    assert (corrected["nwi_corrected"] > corrected["nwi_official"]).all()
    # every recovered rank must sit in the band the other block groups use for that distance
    covered = df[df["has_transit_data"] & ~df["d4a_rank_miscoded"]]
    bands = covered.groupby("D4A_Ranked")["D4A"].agg(["min", "max"])
    for _, row in corrected.iterrows():
        band = bands.loc[int(row["D4A_Ranked_fixed"])]
        assert band["min"] - 1e-6 <= row["D4A"] <= band["max"] + 1e-6
    unchanged = df[~df["d4a_rank_miscoded"]]
    assert (unchanged["nwi_corrected"] - unchanged["nwi_official"]).abs().max() < 1e-6


@needs_data
def test_geometry_joins_to_table():
    geo = pd.read_parquet(config.GEOMETRY, columns=["GEOID20"])
    df = pd.read_parquet(config.BLOCK_GROUPS, columns=["GEOID20"])
    assert len(set(geo["GEOID20"]) & set(df["GEOID20"])) == 220_739


@needs_data
def test_scores_are_complete_and_on_epa_scale():
    df = pd.read_parquet(config.BLOCK_GROUPS)
    for col in ["nwi_official", "nwi_corrected", "nwi_core"]:
        assert df[col].notna().all()
        assert df[col].between(1 - 1e-4, 20 + 1e-4).all()
