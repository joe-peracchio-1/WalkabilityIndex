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
