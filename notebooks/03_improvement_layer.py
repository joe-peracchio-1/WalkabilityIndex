import marimo

__generated_with = "0.23.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd

    from walkability import config, improvement
    from walkability.aggregate import TERRITORY_FIPS

    return TERRITORY_FIPS, alt, config, improvement, mo, np, pd


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Improvement layer: what holds a place's walkability back?

    The index is a weighted sum of four rank scores (1-20). For every block group we ask two
    questions:

    - **Headroom:** how many index points would each input add if it reached rank 20?
    - **Peer gap:** how far does each input trail the median of *similar* places (same metro,
      same national density quintile)? Perfect is rarely realistic; nearby peers are.

    Population-weighted throughout, territories excluded.
    """)


@app.cell
def _(TERRITORY_FIPS, config, improvement, pd):
    raw = pd.read_parquet(config.BLOCK_GROUPS)
    _keep = raw["is_populated"] & ~raw["GEOID20"].str[:2].isin(TERRITORY_FIPS)
    bg = raw[_keep]
    bg = bg.join(improvement.headroom(bg)).join(improvement.peer_gaps(raw).reindex(bg.index))
    bg = bg.assign(data_flag=improvement.data_flag(raw).reindex(bg.index))
    names = improvement.LABELS
    return bg, names


@app.cell(hide_code=True)
def _(bg, mo):
    _flagged = bg[bg["data_flag"] != "ok"]
    mo.md(f"""
    ## Data caution
    **{len(_flagged):,} block groups ({_flagged["TotPop"].sum() / 1e6:.1f}M people)** are among the
    densest 5% yet report exactly zero intersection density, including parts of Manhattan.
    That is not a plausible street network, so treat their connectivity score as a likely data
    gap rather than a finding. They are flagged `suspect_zero_intersections` and excluded from
    the metro view below.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## National view: the biggest lever depends on the question

    Against a perfect score, transit dominates, but mostly because most of the country has no
    transit service data at all (rank 1). Restricting to places with transit, and comparing with
    peers, gives a more useful picture.
    """)


@app.cell
def _(alt, bg, names, np, pd):
    def _share(d, col):
        s = d.groupby(col)["TotPop"].sum() / d["TotPop"].sum()
        return s.rename(index=names)

    _covered = bg[bg["has_transit_data"]]
    view = pd.concat(
        {
            "Headroom, everyone": _share(bg, "limiting"),
            "Headroom, with transit data": _share(_covered, "limiting"),
            "Behind peers, with transit data": _share(_covered, "peer_limiting"),
        },
        names=["lens"],
    ).reset_index()
    view.columns = ["lens", "input", "share_of_population"]
    _order = list(names.values())
    lens_chart = (
        alt.Chart(view)
        .mark_bar()
        .encode(
            x=alt.X(
                "share_of_population:Q", axis=alt.Axis(format="%"), title="Share of population"
            ),
            y=alt.Y("lens:N", title=None, sort=None),
            color=alt.Color("input:N", sort=_order, title="Largest lever"),
            tooltip=["lens", "input", alt.Tooltip("share_of_population:Q", format=".1%")],
        )
    )
    lens_chart
    return (view,)


@app.cell(hide_code=True)
def _(mo, view):
    _v = view.set_index(["lens", "input"])["share_of_population"]
    mo.md(f"""
    - Against a perfect score, **{_v["Headroom, everyone", "Transit proximity"]:.0%}** of people
      are limited most by transit, which mostly means no transit data exists for them.
    - Among people who do have transit data, street connectivity is the biggest lever for
      **{_v["Headroom, with transit data", "Street connectivity"]:.0%}**.
    - Compared with similar nearby places, no single lever wins: connectivity
      ({_v["Behind peers, with transit data", "Street connectivity"]:.0%}) and job-type mix
      ({_v["Behind peers, with transit data", "Job-type mix"]:.0%}) lead among the people who
      trail their peers on something. Remaining people trail on nothing or lack enough peers.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Explore a metro
    """)


@app.cell
def _(bg, mo):
    _pop = bg[bg["CBSA"].notna()].groupby("CBSA_Name")["TotPop"].sum().sort_values(ascending=False)
    metro = mo.ui.dropdown(
        options=list(_pop.index[:100]), value=_pop.index[0], label="Metro (100 largest)"
    )
    metro
    return (metro,)


@app.cell
def _(bg, improvement, metro, names, np, pd):
    _m = bg[(bg["CBSA_Name"] == metro.value) & (bg["data_flag"] == "ok")]
    _w = _m["TotPop"]
    metro_table = pd.DataFrame(
        {
            "input": [names[k] for k in improvement.INPUTS],
            "avg_rank": [
                np.average(_m[improvement.INPUTS[k][0]], weights=_w) for k in improvement.INPUTS
            ],
            "headroom_pts": [np.average(_m[f"gap_{k}"], weights=_w) for k in improvement.INPUTS],
            "behind_peers_pts": [
                np.average(_m[f"lag_{k}"].fillna(0), weights=_w) for k in improvement.INPUTS
            ],
        }
    ).round(2)
    metro_table
    return (metro_table,)


@app.cell(hide_code=True)
def _(metro, metro_table, mo):
    _t = metro_table.set_index("input")
    _top = _t["behind_peers_pts"].idxmax()
    mo.md(f"""
    **{metro.value}**: the input trailing similar local places by the most is
    **{_top.lower()}** ({_t.loc[_top, "behind_peers_pts"]:.2f} index points on average). Headroom
    is measured against a perfect rank of 20; "behind peers" against the median of similar block
    groups in the same metro, so it is the more realistic target.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next
    - Map the flagged block groups and the largest peer gaps (needs the geometry file).
    - Turn these outputs into recommendations text for the UI / GenAI layer: the structure here
      (`headroom`, `peer_gaps`, `data_flag`) is the contract they would consume.
    """)


if __name__ == "__main__":
    app.run()
