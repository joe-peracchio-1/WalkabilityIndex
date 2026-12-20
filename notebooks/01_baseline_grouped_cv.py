import marimo

__generated_with = "0.23.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import pandas as pd

    from walkability import config, model

    return config, mo, model, pd


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Explanatory model: baseline with grouped cross-validation

    **Question.** Setting aside the four inputs EPA uses to compute the index, how much of the
    variation in walkability can the rest of the Smart Location Database explain?

    **Target.** `nwi_core`: the 1-20 score from the three inputs that exist for every block
    group (intersection density, employment mix, employment/household mix), reweighted. The
    official score is distorted wherever transit data is missing.

    **Features.** An explicit allowlist in `walkability.model`: size, people, car ownership,
    jobs, density, and regional access by car. No score input, no rank, no metro identifier.

    **Validation.** Block groups in the same metro look alike, so a random split lets a model
    train on a block group's neighbors. We compare random K-fold with `GroupKFold`, where each
    metro (or, outside metros, each state's rural remainder) is wholly in train or test.
    """)


@app.cell
def _(config, pd):
    df = pd.read_parquet(config.BLOCK_GROUPS)
    return (df,)


@app.cell(hide_code=True)
def _(df, mo, model):
    _X, _y, _g = model.build_xy(df)
    mo.md(f"""
    ## Data
    - {len(_y):,} populated block groups, {_g.nunique():,} CV groups
    - {len(model.feature_columns("strict"))} strict features, {len(model.feature_columns("with_sectors"))} with sector job counts
    - `nwi_core`: mean {_y.mean():.2f}, sd {_y.std():.2f}
    """)


@app.cell
def _(df, model, pd):
    # ~1 minute: 2 feature sets x 3 models x 2 split types x 5 folds
    _rows = []
    for _fs in ["strict", "with_sectors"]:
        _X, _y, _g = model.build_xy(df, _fs)
        for _name, _mod in model.models().items():
            for _split, _groups in [("random", None), ("grouped", _g)]:
                _r = model.cross_validate(_mod, _X, _y, _groups)
                _rows.append(
                    {
                        "features": _fs,
                        "model": _name,
                        "split": _split,
                        "r2": _r["r2"].mean(),
                        "r2_sd": _r["r2"].std(),
                        "rmse": _r["rmse"].mean(),
                        "mae": _r["mae"].mean(),
                    }
                )
    results = pd.DataFrame(_rows)
    return (results,)


@app.cell
def _(mo, results):
    mo.ui.table(results.round(3), selection=None)


@app.cell(hide_code=True)
def _(mo, results):
    _r = results.set_index(["features", "model", "split"])["r2"]
    _gap = _r["strict", "boosting", "random"] - _r["strict", "boosting", "grouped"]
    _sect = _r["with_sectors", "boosting", "grouped"] - _r["strict", "boosting", "grouped"]
    mo.md(f"""
    ## Reading the results

    - **The mean predictor scores about 0.** The baseline is honest: nothing is explained for free.
    - **Strict boosting explains R2 = {_r["strict", "boosting", "grouped"]:.2f}** on unseen
      metros; ridge reaches {_r["strict", "ridge", "grouped"]:.2f}. Structure beyond a linear
      fit helps, but a lot is left unexplained.
    - **Random vs grouped split costs only {_gap:.3f} R2** for strict boosting. Metro
      leakage is real but smaller than feared here; the fold-to-fold spread (`r2_sd`) is larger
      for grouped splits, so some metros are much harder to predict than others.
    - **Adding sector job counts lifts grouped R2 by {_sect:.2f}.** That jump is a warning,
      not a win: employment mix is computed from exactly those counts, so part of the gain is
      the model rebuilding a score input. The strict set is the one to interpret.
    """)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Next
    1. Permutation importance on held-out metros (strict set).
    2. Residuals by metro: which block groups are more or less walkable than similar peers?
    3. Decide whether metro-level context (size, region) belongs in the features.
    """)


if __name__ == "__main__":
    app.run()
