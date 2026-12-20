"""Improvement layer: which of the four index inputs holds a block group's score back?

The index is 1/3 intersection density + 1/3 transit proximity + 1/6 employment mix +
1/6 employment/household mix, each rank-scored 1-20. A block group's *headroom* on an input
is the weighted points it would gain by reaching rank 20. Headroom alone mostly points at
transit, because most of the country has no transit service, so we also compare each block
group with peers of similar density in the same metro.
"""

import numpy as np
import pandas as pd

from walkability import config

# input -> (rank column, weight, plain-language label)
INPUTS = {
    "D3B": ("D3B_Ranked", config.NWI_WEIGHTS["D3B_Ranked"], "Street connectivity"),
    "D4A": ("D4A_Ranked_fixed", config.NWI_WEIGHTS["D4A_Ranked"], "Transit proximity"),
    "D2B": ("D2B_Ranked", config.NWI_WEIGHTS["D2B_Ranked"], "Job-type mix"),
    "D2A": ("D2A_Ranked", config.NWI_WEIGHTS["D2A_Ranked"], "Jobs-housing mix"),
}
LABELS = {k: v[2] for k, v in INPUTS.items()}
MAX_RANK = 20
PEER_BINS = 5  # national density quintiles
MIN_PEERS = 10


def headroom(df: pd.DataFrame) -> pd.DataFrame:
    """Weighted points each input could still add, plus the largest one per block group."""
    out = pd.DataFrame(
        {f"gap_{k}": (MAX_RANK - df[col]) * w for k, (col, w, _) in INPUTS.items()},
        index=df.index,
    )
    out["limiting"] = out.idxmax(axis=1).str.removeprefix("gap_")
    out["total_gap"] = out[[f"gap_{k}" for k in INPUTS]].sum(axis=1)
    return out


def data_flag(df: pd.DataFrame) -> pd.Series:
    """Block groups whose inputs are probably data gaps, not real conditions.

    Zero intersection density in the densest 5% of populated block groups is not plausible
    for streets people actually live on (e.g. Manhattan), so treat it as missing street data.
    """
    populated = df[df["is_populated"]]
    dense_cut = populated["D1B"].quantile(0.95)
    zero_streets = (df["D3B"] == 0) & (df["D1B"] > dense_cut)
    return pd.Series(np.where(zero_streets, "suspect_zero_intersections", "ok"), index=df.index)


def peer_group(df: pd.DataFrame) -> pd.Series:
    """Metro (or the state's rural remainder) crossed with a national density quintile."""
    place = df["CBSA"].astype("string").where(df["CBSA"].notna(), "rural-" + df["GEOID20"].str[:2])
    density = pd.qcut(df["D1B"].rank(method="first"), PEER_BINS, labels=False)
    return (place + "|" + density.astype("string")).rename("peer_group")


def peer_gaps(df: pd.DataFrame) -> pd.DataFrame:
    """Weighted points each input trails the median peer by (0 if at or above peers).

    Peers share a metro and a density quintile, so a result says "similar places nearby do
    better on this input", which is a fairer target than a perfect 20.
    """
    keep = df[df["is_populated"]]
    groups = peer_group(keep)
    size = groups.map(groups.value_counts())
    out = {}
    for k, (col, w, _) in INPUTS.items():
        median = keep.groupby(groups)[col].transform("median")
        out[f"lag_{k}"] = ((median - keep[col]).clip(lower=0) * w).where(size >= MIN_PEERS)
    res = pd.DataFrame(out, index=keep.index)
    lag_cols = list(res.columns)
    res["peer_limiting"] = (
        res[lag_cols]
        .fillna(-1)
        .idxmax(axis=1)
        .str.removeprefix("lag_")
        .where(res[lag_cols].sum(axis=1) > 0)
    )
    return res
