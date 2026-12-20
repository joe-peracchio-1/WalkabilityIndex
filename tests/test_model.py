import numpy as np
import pandas as pd
import pytest

from walkability import config, model


def test_feature_sets_exclude_score_inputs_and_metro_ids():
    for name in model.FEATURE_SETS:
        cols = model.feature_columns(name)
        leaky = [c for c in cols if c.startswith(model.FORBIDDEN_PREFIXES)]
        assert set(leaky) <= set(model.CONTEXT_FEATURES)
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


def _toy_signal(n=600, seed=0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame({"signal": rng.uniform(1, 100, n), "noise": rng.uniform(1, 100, n)})
    y = np.log1p(X["signal"]) * 3 + rng.normal(scale=0.1, size=n)
    return X, y, pd.Series(np.repeat(np.arange(30), n // 30))


def test_permutation_importance_finds_the_informative_family():
    X, y, groups = _toy_signal()
    out = model.permutation_importance(
        model.models()["ridge"], X, y, groups, {"S": ["signal"], "N": ["noise"]}, n_splits=3
    )
    assert out["group"].tolist() == ["S", "N"]
    assert out.set_index("group").loc["S", "mean"] > 0.5
    assert abs(out.set_index("group").loc["N", "mean"]) < 0.05


def test_out_of_fold_predictions_cover_every_row():
    X, y, groups = _toy_signal()
    pred = model.out_of_fold_predictions(model.models()["ridge"], X, y, groups, n_splits=3)
    assert pred.notna().all() and pred.index.equals(X.index)
    assert np.corrcoef(pred, y)[0, 1] > 0.95


def test_context_features_are_allowed_only_in_their_own_set():
    assert "CBSA_POP" in model.feature_columns("with_context")
    assert "CBSA_POP" not in model.feature_columns("strict")
