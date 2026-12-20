import json

import pandas as pd
import pytest

from walkability import config, export


@pytest.mark.skipif(not config.BLOCK_GROUPS.exists(), reason="build data first")
def test_slim_attributes_are_small_unique_and_complete():
    attrs = export.slim_attributes(pd.read_parquet(config.BLOCK_GROUPS))
    assert attrs["id"].is_unique and attrs["id"].str.len().eq(12).all()
    assert attrs.isna().sum().sum() == 0
    assert attrs["nwi"].between(1, 20).all() and attrs["core"].between(1, 20).all()
    assert set(attrs["lever"]) <= {1, 2, 3, 4}
    assert set(attrs["peer_lever"]) <= set(export.INPUT_CODES.values())
    assert not attrs["id"].str[:2].isin(["60", "66", "69", "72", "78"]).any()
    assert attrs.memory_usage(deep=True).sum() < 60e6


@pytest.mark.skipif(not config.BLOCK_GROUPS.exists(), reason="build data first")
def test_metro_codes_are_plain_integers_or_empty():
    attrs = export.slim_attributes(pd.read_parquet(config.BLOCK_GROUPS))
    assert attrs["metro"].str.fullmatch(r"\d{5}|").all()


@pytest.mark.skipif(not config.BLOCK_GROUPS.exists(), reason="build data first")
def test_rollup_tables_are_complete_and_json_safe(tmp_path):
    df = pd.read_parquet(config.BLOCK_GROUPS)
    export.write_rollups(df, tmp_path)
    states = json.loads((tmp_path / "states.json").read_text())
    counties = json.loads((tmp_path / "counties.json").read_text())
    metros = json.loads((tmp_path / "metros.json").read_text())
    assert len(states) == 51 and len(counties) > 3000 and len(metros) > 900
    assert {"state", "state_fips", "pop", "nwi", "core", "transit"} <= set(states[0])
    assert all(m["name"] and m["id"].isdigit() for m in metros)
    assert metros[0]["pop"] >= metros[-1]["pop"]
    lever_keys = {"gap_D3B", "gap_D4A", "gap_D2B", "gap_D2A", "lag_D3B", "lag_D4A"}
    assert lever_keys <= set(metros[0]) and metros[0]["gap_D3B"] is not None
    assert sum(s["pop"] for s in states) > 3.2e8


@pytest.mark.skipif(not config.BLOCK_GROUPS.exists(), reason="build data first")
def test_county_scores_cover_every_county_with_people():
    rows = export._county_scores(pd.read_parquet(config.BLOCK_GROUPS))
    assert len(rows) > 3000
    assert {"county", "pop", "nwi", "core", "transit"} == set(rows[0])
    assert all(len(r["county"]) == 5 and 1 <= r["nwi"] <= 20 for r in rows)
