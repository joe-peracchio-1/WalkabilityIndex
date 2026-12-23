"""The numbers written into the page's text must match the data they describe."""

from pathlib import Path

import pandas as pd
import pytest

from walkability import config, improvement
from walkability.aggregate import TERRITORY_FIPS

PAGE = Path(__file__).resolve().parents[1] / "web" / "index.html"


@pytest.mark.skipif(
    not config.BLOCK_GROUPS.exists(), reason="run `uv run python -m walkability.load` first"
)
def test_methods_text_matches_data():
    df = pd.read_parquet(config.BLOCK_GROUPS)
    shown = df["is_populated"] & ~df["GEOID20"].str[:2].isin(TERRITORY_FIPS)
    flagged = int((improvement.data_flag(df)[shown] != "ok").sum())
    no_transit = df.loc[~df["has_transit_data"], "TotPop"].sum() / df["TotPop"].sum()
    text = PAGE.read_text()
    assert f"Flagged {flagged:,} dense neighborhoods" in text
    assert f"transit rank for {int(df['d4a_rank_miscoded'].sum())} neighborhoods" in text
    assert f"{no_transit:.0%} of people live where there is no transit data" in text
