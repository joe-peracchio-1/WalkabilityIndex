import pandas as pd
import pytest

from walkability import config, improvement
from walkability.improvement import data_flag, headroom, peer_gaps


def _bg(i, d3b=10, d4a=10, d2b=10, d2a=10, cbsa="X", density=1.0, d3b_raw=5.0):
    return {
        "GEOID20": f"01001{i:07d}",
        "CBSA": cbsa,
        "is_populated": True,
        "D1B": density + i * 1e-6,
        "D3B": d3b_raw,
        "D3B_Ranked": d3b,
        "D4A_Ranked_fixed": d4a,
        "D2B_Ranked": d2b,
        "D2A_Ranked": d2a,
    }


def test_headroom_weights_and_picks_largest_input():
    df = pd.DataFrame([_bg(1, d3b=20, d4a=20, d2b=1, d2a=1), _bg(2, d3b=1, d4a=20, d2b=20, d2a=20)])
    h = headroom(df)
    assert h.loc[0, "gap_D2B"] == pytest.approx(19 / 6)
    assert h["limiting"].tolist() == ["D2B", "D3B"]
    assert h["total_gap"].tolist() == pytest.approx([2 * 19 / 6, 19 / 3])


def test_headroom_total_matches_score_gap():
    df = pd.DataFrame([_bg(1, d3b=7, d4a=13, d2b=4, d2a=9)])
    score = 7 / 3 + 13 / 3 + 4 / 6 + 9 / 6
    assert headroom(df).loc[0, "total_gap"] == pytest.approx(20 - score)


def test_peer_gaps_flag_the_lagging_input_only(monkeypatch):
    monkeypatch.setattr(improvement, "PEER_BINS", 1)  # one density band, so all 12 are peers
    rows = [_bg(i, d3b=15, d4a=15, d2b=15, d2a=15) for i in range(11)]
    rows.append(_bg(99, d3b=15, d4a=15, d2b=5, d2a=15))  # trails peers on job-type mix
    out = peer_gaps(pd.DataFrame(rows))
    laggard = out.iloc[-1]
    assert laggard["peer_limiting"] == "D2B"
    assert laggard["lag_D2B"] == pytest.approx(10 / 6)
    assert out.iloc[:11]["peer_limiting"].isna().all()


def test_small_peer_groups_are_not_compared():
    out = peer_gaps(pd.DataFrame([_bg(1), _bg(2, d3b=1)]))
    assert out.filter(like="lag_").isna().all().all()


def test_data_flag_marks_dense_zero_intersection_rows():
    rows = [_bg(i, density=1.0) for i in range(30)]
    rows.append(_bg(40, density=500.0, d3b_raw=0.0))
    rows.append(_bg(41, density=0.5, d3b_raw=0.0))  # sparse and zero: plausible
    flags = data_flag(pd.DataFrame(rows))
    assert flags.iloc[-2] == "suspect_zero_intersections" and flags.iloc[-1] == "ok"


@pytest.mark.skipif(not config.BLOCK_GROUPS.exists(), reason="build data first")
def test_headroom_reproduces_corrected_score_on_real_data():
    df = pd.read_parquet(config.BLOCK_GROUPS)
    gap = headroom(df)["total_gap"]
    assert (20 - gap - df["nwi_corrected"]).abs().max() < 1e-4
