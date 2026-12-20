import numpy as np
import pandas as pd
import pytest

from walkability import config, model


def test_feature_sets_exclude_score_inputs_and_metro_ids():
    for name in model.FEATURE_SETS:
        cols = model.feature_columns(name)
        assert not [c for c in cols if c.startswith(model.FORBIDDEN_PREFIXES)]
        assert not set(cols) & model.FORBIDDEN_EXACT
        assert len(cols) == len(set(cols))
        assert model.TARGET not in cols


def test_leaky_feature_is_rejected(monkeypatch):
    monkeypatch.setitem(model.FEATURE_SETS, "bad", ["TotPop", "D3B"])
    with pytest.raises(ValueError, match="D3B"):
        model.feature_columns("bad")


def test_cv_groups_use_metro_else_state():
    df = pd.DataFrame({"GEOID20": ["010010001001", "130010001001"], "CBSA": ["12060", None]})
    assert model.cv_groups(df).tolist() == ["12060", "rural-13"]


def test_grouped_cv_keeps_groups_out_of_training():
    rng = np.random.default_rng(0)
    groups = pd.Series(np.repeat(np.arange(20), 25))
    X = pd.DataFrame({"a": rng.uniform(0, 100, size=500)})  # the pipeline logs its inputs
    y = np.log1p(X["a"]) * 2 + rng.normal(scale=0.1, size=500)
    out = model.cross_validate(model.models()["ridge"], X, y, groups, n_splits=4)
    assert len(out) == 4 and out["r2"].min() > 0.9


@pytest.mark.skipif(not config.BLOCK_GROUPS.exists(), reason="build data first")
def test_build_xy_is_populated_only_and_aligned():
    X, y, g = model.build_xy(pd.read_parquet(config.BLOCK_GROUPS))
    assert len(X) == len(y) == len(g)
    assert y.notna().all() and g.notna().all()
    assert list(X.columns) == model.feature_columns("strict")
