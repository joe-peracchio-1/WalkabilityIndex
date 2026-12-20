import pandas as pd
import pytest

from walkability import config
from walkability.aggregate import STATE_NAMES, TERRITORY_FIPS, categorize, rollup

needs_data = pytest.mark.skipif(not config.BLOCK_GROUPS.exists(), reason="build data first")


def test_categorize_uses_epa_cut_points():
    s = pd.Series([1.0, 5.75, 5.76, 10.5, 10.51, 15.25, 15.26, 20.0])
    assert categorize(s).astype(str).tolist() == [
        "Least walkable", "Least walkable", "Below average", "Below average",
        "Above average", "Above average", "Most walkable", "Most walkable",
    ]  # fmt: skip


def _row(geoid, pop, score, transit=True, cbsa="X"):
    return {
        "GEOID20": geoid,
        "TotPop": pop,
        "is_populated": True,
        "has_transit_data": transit,
        "CBSA": cbsa,
        "CBSA_Name": f"{cbsa} Metro" if cbsa else None,
        "nwi_official": score,
        "nwi_corrected": score,
        "nwi_core": score,
    }


def _toy():
    # a big-pop low-score and a tiny-pop high-score block group in one state, plus a
    # territory row that must be excluded by default
    return pd.DataFrame(
        [
            _row("010010001001", 9000, 4.0),
            _row("010010001002", 1000, 14.0),
            _row("720010001001", 5000, 1.0, transit=False, cbsa=None),
        ]
    )


def test_rollup_is_population_weighted_and_drops_territories():
    out = rollup(_toy(), "state")
    assert out["STATEFP"].tolist() == ["01"] and out["state"].iloc[0] == "Alabama"
    assert out["nwi_official_mean"].iloc[0] == pytest.approx(0.9 * 4 + 0.1 * 14)
    assert out["nwi_official_pct_least"].iloc[0] == pytest.approx(0.9)
    assert len(rollup(_toy(), "state", include_territories=True)) == 2


@needs_data
def test_state_rollup_covers_all_states_and_dc():
    out = rollup(pd.read_parquet(config.BLOCK_GROUPS), "state")
    assert set(out["STATEFP"]) == set(STATE_NAMES)
    assert not TERRITORY_FIPS & set(out["STATEFP"])
    # populations should sum to roughly the 2020 US total (~331M, minus territories)
    assert 3.2e8 < out["population"].sum() < 3.4e8


@needs_data
def test_rollup_conserves_population_and_category_shares():
    df = pd.read_parquet(config.BLOCK_GROUPS)
    keep = df["is_populated"] & ~df["GEOID20"].str[:2].isin(TERRITORY_FIPS)
    expected = df.loc[keep, "TotPop"].sum()
    out = rollup(df, "state")
    assert out["population"].sum() == pytest.approx(expected)
    shares = out.filter(regex=r"^nwi_official_pct_").sum(axis=1)
    assert shares.between(1 - 1e-9, 1 + 1e-9).all()
    assert out.filter(like="_mean").notna().all().all()
