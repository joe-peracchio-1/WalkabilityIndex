"""Explanatory-model inputs and grouped cross-validation.

The walkability index is a formula over four Smart Location Database variables, so a model
that can see them (or close proxies) just recovers the formula. Features here are an explicit
allowlist of things the formula does not use. The target is `nwi_core`, the score from the
three inputs that exist for every block group.
"""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

TARGET = "nwi_core"

# Always allowed: size, people, jobs in total, density, regional access by car.
BASE_FEATURES = [
    "Ac_Water", "Ac_Land", "Ac_Unpr",
    "TotPop", "CountHU", "HH", "P_WrkAge",
    "AutoOwn0", "Pct_AO0", "AutoOwn1", "Pct_AO1", "AutoOwn2p", "Pct_AO2p",
    "Workers", "R_LowWageWk", "R_MedWageWk", "R_HiWageWk", "R_PCTLOWWAGE",
    "TotEmp", "E_LowWageWk", "E_MedWageWk", "E_HiWageWk", "E_PctLowWage",
    "D1A", "D1B", "D1C", "D1D",
    "D5AR", "D5AE",
]  # fmt: skip

# Jobs by sector. EPA's employment-mix input is an entropy of these shares, so a flexible
# model can partly rebuild a score input from them. Kept out of the strict set.
SECTOR_FEATURES = (
    [f"E5_{s}" for s in ["Ret", "Off", "Ind", "Svc", "Ent"]]
    + [f"E8_{s}" for s in ["Ret", "off", "Ind", "Svc", "Ent", "Ed", "Hlth", "Pub"]]
    + [f"D1C5_{s}" for s in ["RET", "OFF", "IND", "SVC", "ENT"]]
    + [f"D1C8_{s}" for s in ["RET", "OFF", "IND", "SVC", "ENT", "ED", "HLTH", "PUB"]]
)

# Metro size. Identical for every block group in a metro (zero outside metros), so a flexible
# model can use it as a metro ID; it is only worth keeping if grouped CV says it generalizes.
CONTEXT_FEATURES = ["CBSA_POP", "CBSA_EMP"]

FEATURE_SETS = {
    "strict": BASE_FEATURES,
    "with_sectors": BASE_FEATURES + SECTOR_FEATURES,
    "with_context": BASE_FEATURES + CONTEXT_FEATURES,
}

# Interpretable families of correlated features, permuted together for importance.
FEATURE_GROUPS = {
    "Density (D1*)": ["D1A", "D1B", "D1C", "D1D"],
    "Population & housing": ["TotPop", "CountHU", "HH", "P_WrkAge"],
    "Car ownership": ["AutoOwn0", "Pct_AO0", "AutoOwn1", "Pct_AO1", "AutoOwn2p", "Pct_AO2p"],
    "Resident workers & wages": [
        "Workers", "R_LowWageWk", "R_MedWageWk", "R_HiWageWk", "R_PCTLOWWAGE",
    ],
    "Jobs & job wages": [
        "TotEmp", "E_LowWageWk", "E_MedWageWk", "E_HiWageWk", "E_PctLowWage",
    ],
    "Land area": ["Ac_Water", "Ac_Land", "Ac_Unpr"],
    "Regional car access": ["D5AR", "D5AE"],
}  # fmt: skip

# Never features: the four score inputs, their ranks, the scores themselves, and anything
# that identifies a metro (a tree model can memorize it).
FORBIDDEN_PREFIXES = ("D2", "D3", "D4", "nwi_", "CBSA", "CSA", "GEOID")
FORBIDDEN_EXACT = {
    "D5BR",
    "D5BE",
    "D5CR",
    "D5CRI",
    "D5CE",
    "D5CEI",
    "D5DR",
    "D5DRI",
    "D5DE",
    "D5DEI",
}


def feature_columns(name: str = "strict") -> list[str]:
    cols = FEATURE_SETS[name]
    bad = [
        c
        for c in cols
        if (c.startswith(FORBIDDEN_PREFIXES) and c not in CONTEXT_FEATURES) or c in FORBIDDEN_EXACT
    ]
    if bad:
        raise ValueError(f"leaky features requested: {bad}")
    return cols


def cv_groups(df: pd.DataFrame) -> pd.Series:
    """Metro (CBSA) for urban block groups, state for the rest, so neighbors share a fold."""
    state = "rural-" + df["GEOID20"].str[:2]
    return df["CBSA"].astype("string").where(df["CBSA"].notna(), state).rename("cv_group")


def build_xy(df: pd.DataFrame, features: str = "strict"):
    """Populated block groups only: X, y, and the CV group of each row."""
    p = df[df["is_populated"]]
    X = p[feature_columns(features)]
    # metro size is undefined outside metros; zero says "not in a metro"
    X = X.fillna({c: 0 for c in CONTEXT_FEATURES if c in X})
    return X, p[TARGET], cv_groups(p)


def _log1p_nonneg(X):
    return np.log1p(np.clip(X, 0, None))


def _prep() -> Pipeline:
    # Counts and densities are heavily right-skewed; log them before scaling.
    return make_pipeline(
        SimpleImputer(strategy="median"),
        FunctionTransformer(_log1p_nonneg, feature_names_out="one-to-one"),
        StandardScaler(),
    )


def models() -> dict[str, BaseEstimator]:
    """Baselines: predict the mean, a regularized linear model, and boosted trees."""
    return {
        "mean": DummyRegressor(),
        "ridge": make_pipeline(_prep(), RidgeCV(alphas=np.logspace(-2, 3, 12))),
        "boosting": HistGradientBoostingRegressor(max_iter=200, learning_rate=0.1, random_state=0),
    }


def cross_validate(model, X, y, groups=None, n_splits: int = 5, seed: int = 0) -> pd.DataFrame:
    """Per-fold R2 / RMSE / MAE. Pass `groups` for grouped CV, else plain shuffled K-fold.

    Preprocessing lives inside the model pipeline, so it is refit on each training fold.
    """
    if groups is None:
        splitter = KFold(n_splits, shuffle=True, random_state=seed).split(X, y)
    else:
        splitter = GroupKFold(n_splits).split(X, y, groups)
    rows = []
    for train, test in splitter:
        fit = clone(model).fit(X.iloc[train], y.iloc[train])
        pred = fit.predict(X.iloc[test])
        rows.append(
            {
                "r2": r2_score(y.iloc[test], pred),
                "rmse": root_mean_squared_error(y.iloc[test], pred),
                "mae": mean_absolute_error(y.iloc[test], pred),
            }
        )
    return pd.DataFrame(rows)


def _splits(X, y, groups, n_splits, seed):
    if groups is None:
        return KFold(n_splits, shuffle=True, random_state=seed).split(X, y)
    return GroupKFold(n_splits).split(X, y, groups)


def out_of_fold_predictions(model, X, y, groups=None, n_splits: int = 5, seed: int = 0):
    """Each row predicted by a model that never saw its group (when `groups` is given)."""
    pred = pd.Series(np.nan, index=X.index, name="pred")
    for train, test in _splits(X, y, groups, n_splits, seed):
        pred.iloc[test] = clone(model).fit(X.iloc[train], y.iloc[train]).predict(X.iloc[test])
    return pred


def permutation_importance(
    model,
    X,
    y,
    groups,
    feature_groups: dict[str, list[str]],
    n_splits: int = 5,
    n_repeats: int = 3,
    seed: int = 0,
) -> pd.DataFrame:
    """R2 lost on held-out groups when a family of features is shuffled together.

    Shuffling a whole family (say, all four density measures) avoids the usual trap where a
    model leans on a correlated sibling and each single feature looks unimportant.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for fold, (train, test) in enumerate(_splits(X, y, groups, n_splits, seed)):
        fit = clone(model).fit(X.iloc[train], y.iloc[train])
        X_test, y_test = X.iloc[test], y.iloc[test]
        base = r2_score(y_test, fit.predict(X_test))
        for name, cols in feature_groups.items():
            for _ in range(n_repeats):
                shuffled = X_test.copy()
                order = rng.permutation(len(shuffled))
                shuffled[cols] = shuffled[cols].to_numpy()[order]
                rows.append(
                    {
                        "group": name,
                        "fold": fold,
                        "r2_loss": base - r2_score(y_test, fit.predict(shuffled)),
                    }
                )
    out = pd.DataFrame(rows).groupby("group")["r2_loss"].agg(["mean", "std"])
    return out.sort_values("mean", ascending=False).reset_index()
