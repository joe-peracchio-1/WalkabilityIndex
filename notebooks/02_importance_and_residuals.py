import marimo

__generated_with = "0.23.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import altair as alt
    import marimo as mo
    import numpy as np
    import pandas as pd

    from walkability import config, model
    from walkability.aggregate import TERRITORY_FIPS

    return TERRITORY_FIPS, alt, config, mo, model, np, pd


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # What explains walkability, and who beats expectations?

    Builds on notebook 01 (strict features, boosting, metro-grouped CV). Three questions:

    1. Does metro size belong in the features?
    2. Which kinds of features carry the explanation?
    3. Which metros and block groups are more or less walkable than their characteristics predict?
    """)


@app.cell
def _(config, model, pd):
    df = pd.read_parquet(config.BLOCK_GROUPS)
    X, y, groups = model.build_xy(df)
    boosting = model.models()["boosting"]
    return X, boosting, df, groups, y


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. Does metro context help?

    `CBSA_POP` and `CBSA_EMP` are the same for every block group in a metro, so a flexible model
    can use them as a metro ID. The only fair test is on metros the model has not seen.
    """)


@app.cell
def _(boosting, df, groups, model, pd, y):
    _rows = []
    for _fs in ["strict", "with_context"]:
        _X, _, _ = model.build_xy(df, _fs)
        _r = model.cross_validate(boosting, _X, y, groups)
        _rows.append({"features": _fs, "grouped_r2": _r["r2"].mean(), "r2_sd": _r["r2"].std()})
    context = pd.DataFrame(_rows)
    context.round(3)
    return (context,)


@app.cell(hide_code=True)
def _(context, mo):
    _c = context.set_index("features")["grouped_r2"]
    mo.md(f"""
    Strict R2 = **{_c["strict"]:.3f}**, with metro size = **{_c["with_context"]:.3f}**. Metro
    size does not help on unseen metros, so it stays out of the features.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Which feature families matter?

    For each held-out fold, shuffle one family of related features at once and record how much R2
    is lost. Shuffling a whole family avoids the trap where correlated siblings hide each other.
    Losses can add up to more than the model's R2 because the model uses interactions.
    """)


@app.cell
def _(X, alt, boosting, groups, model, y):
    importance = model.permutation_importance(boosting, X, y, groups, model.FEATURE_GROUPS)
    importance_chart = (
        alt.Chart(importance)
        .mark_bar()
        .encode(
            x=alt.X("mean:Q", title="R2 lost when shuffled (held-out metros)"),
            y=alt.Y("group:N", sort="-x", title=None),
            tooltip=[
                "group",
                alt.Tooltip("mean:Q", format=".3f"),
                alt.Tooltip("std:Q", format=".3f"),
            ],
        )
    )
    importance_chart
    return (importance,)


@app.cell(hide_code=True)
def _(importance, mo):
    _i = importance.set_index("group")["mean"]
    mo.md(f"""
    **Density dominates**: shuffling it costs {_i["Density (D1*)"]:.2f} R2, about
    {_i["Density (D1*)"] / _i.drop("Density (D1*)").sum():.1f}x everything else combined. Job
    counts and wages come next ({_i["Jobs & job wages"]:.2f}), then land area
    ({_i["Land area"]:.2f}). Car ownership matters little ({_i["Car ownership"]:.3f}) once density
    is known.

    This is association, not cause. Dense places are walkable partly because the index rewards
    street connectivity and mixed uses, which dense places tend to have.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Who beats expectations?

    Each block group is predicted by a model that never saw its metro. The **residual**
    (actual minus predicted) says how much more walkable a place is than similar places elsewhere.
    Territories are excluded.
    """)


@app.cell
def _(X, TERRITORY_FIPS, boosting, df, groups, model, np, pd, y):
    _pred = model.out_of_fold_predictions(boosting, X, y, groups)
    scored = df.loc[X.index].assign(pred=_pred, resid=y - _pred)
    scored = scored[~scored["GEOID20"].str[:2].isin(TERRITORY_FIPS)]

    def _wavg(d):
        return pd.Series(
            {
                "population": d["TotPop"].sum(),
                "actual": np.average(d["nwi_core"], weights=d["TotPop"]),
                "expected": np.average(d["pred"], weights=d["TotPop"]),
                "residual": np.average(d["resid"], weights=d["TotPop"]),
            }
        )

    metros = scored[scored["CBSA"].notna()].groupby("CBSA_Name").apply(_wavg, include_groups=False)
    metros = metros[metros["population"] > 500_000].sort_values("residual").reset_index()
    return metros, scored


@app.cell(hide_code=True)
def _(metros, mo):
    mo.md(f"""
    ### Metros over 500k people ({len(metros)} of them)

    Residuals are modest: the standard deviation across metros is **{metros["residual"].std():.2f}**
    points on a 20-point scale, against {metros["actual"].std():.2f} for the scores themselves.
    Most of what differs between metros is already explained by their block groups' makeup.
    """)


@app.cell
def _(metros, mo, pd):
    _show = pd.concat([metros.head(8), metros.tail(8)]).round(2)
    mo.ui.table(
        _show, selection=None, label="Least (top) and most (bottom) walkable vs expectation"
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The pattern is regional: Rust Belt and Northeast metros (Cleveland, Buffalo, Rochester,
    Hartford) fall short of what their density predicts, while Mountain West and Pacific
    Northwest metros (Colorado Springs, Portland, Denver, Salt Lake City) exceed it. A plausible
    reading is street-grid age and design, but this analysis cannot establish why.
    """)


@app.cell
def _(mo, scored):
    _q = scored[scored["TotPop"] > 500].sort_values("resid")
    _cols = ["GEOID20", "CBSA_Name", "TotPop", "nwi_core", "pred", "resid"]
    mo.vstack(
        [
            mo.md("### Block groups furthest from expectation (population over 500)"),
            mo.ui.table(_q[_cols].head(10).round(1), selection=None, label="Far below expectation"),
            mo.ui.table(_q[_cols].tail(10).round(1), selection=None, label="Far above expectation"),
        ]
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    The most extreme underperformers are dense Manhattan block groups with scores near 2.
    Before treating them as findings, check whether they are real (large institutional or
    superblock housing with few intersections) or data artifacts.

    ## Next
    1. Inspect the outlier block groups on a map using the geometry file.
    2. Improvement layer: for a block group, which of the four inputs is holding its score back?
    """)


if __name__ == "__main__":
    app.run()
