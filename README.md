# CAN YOU WALK THERE?

A map of how walkable U.S. neighborhoods are, and what holds them back, built on EPA's National
Walkability Index and Smart Location Database (released 2021, from 2017–2020 data).

**Live site:** https://joe-peracchio-1.github.io/WalkabilityIndex/

## What is here

| Path | What it does |
|---|---|
| `src/walkability/` | Cleans the EPA files, rolls up scores, models them and builds the map data |
| `notebooks/` | marimo notebooks that walk through the analysis |
| `web/` | The static site (MapLibre and PMTiles) |
| `tests/` | Data, model and page tests |
| `docs/` | Review of an earlier attempt and next steps |

## Running it

Requires [uv](https://docs.astral.sh/uv/) and, to build map tiles,
[tippecanoe](https://github.com/felt/tippecanoe).

```bash
uv sync
uv run playwright install chromium
uv run pytest
```

To build the data, put the EPA Smart Location Database CSV and National Walkability Index
geodatabase (see `src/walkability/config.py`) and the Census files (see
`src/walkability/places.py`) in `data/raw/`, then:

```bash
uv run python -m walkability.load
uv run python -m walkability.export
uv run python web/serve.py
```

## Deployment

Pull requests run the tests. A merge to `main` publishes `web/` plus the data files from the
`data-v1` release to GitHub Pages, then checks the live site. To update the data, publish a new
release with the six files listed in `.github/workflows/deploy.yml` and change `DATA_RELEASE`.

Built by Joe Peracchio with help from Claude, an AI assistant from Anthropic.
