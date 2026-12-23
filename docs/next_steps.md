# Next steps

Status at last session (2026-12-22): data foundation, roll-ups, explanatory model, improvement
layer, tile export and the web page (`web/`: map, place search, why-it-matters, data and methods,
phone layout) are built.

## Setup for the web page
- Search and town outlines need three Census 2019 files in `data/raw/` (see `walkability.places`)
  and tippecanoe, then `uv run python -m walkability.places`.
- Browser tests need `uv run playwright install chromium` once.

## Web app
- State view.
- Deployment to GitHub Pages: tile and JSON files as a release asset first, then a workflow that
  rebuilds them from EPA's files. `web/data/` is git-ignored.
- Before deploying: add the PMTiles library's license next to `web/vendor/pmtiles.js`, and a README.
- With CI/CD: run the tests on pull requests, and decide on post-deployment smoke tests.

## Analysis
- Map the 1,034 block groups flagged `suspect_zero_intersections` and the largest peer gaps.
- Recommendation text from the improvement layer (`headroom`, `peer_gaps`, `data_flag`) for the UI
  or a GenAI step. A live LLM call would need a small serverless function.

## Interview prep write-up (done 2026-12-22)
Kept outside this repo, in `~/Documents/InterviewPrep/`. Update it when the project changes.
