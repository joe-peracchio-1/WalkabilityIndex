# Next steps

Status at last session (2026-12-20): data foundation, roll-ups, explanatory model, improvement
layer, tile export and a minimal MapLibre page (`web/`) are built and merged or in review.

## Web app
- Place search (needs Census gazetteer for county and place names; the data only has FIPS codes).
- Mobile layout and a state view.
- Deployment: static site (MapLibre + one PMTiles file). `web/data/` is git-ignored, so decide
  where the source data lives and write a GitHub Action that builds and publishes it. Block-group
  tiles are 82 MB, just under GitHub Pages' 100 MB per-file limit.

## Analysis
- Map the 1,032 block groups flagged `suspect_zero_intersections` and the largest peer gaps.
- Recommendation text from the improvement layer (`headroom`, `peer_gaps`, `data_flag`) for the UI
  or a GenAI step. A live LLM call would need a small serverless function.

## Interview prep write-up (do this)
Write it in `~/Documents/InterviewPrep/` (outside this repo). Cover:
1. **How we built it:** data foundation, population-weighted roll-ups, grouped-CV explanatory
   model, improvement layer, tiles and static site, and why each design choice was made.
2. **Why the college version did not work:** see `docs/original_analysis_review.md`. Target
   leakage (the index inputs stayed in the features, R2 about 0.998), `-99999` replaced with 0,
   random K-fold on spatial data, preprocessing fit before CV, and a metric (MASE) that does not
   apply to unordered rows.
3. **Follow-up questions an interviewer might ask**, for example: why grouped CV and what changed
   (random vs grouped R2 differed by only 0.008); why `nwi_core` is the target; why the sector
   job counts were excluded (they partly rebuild an index input); what density importance does
   and does not mean (association, not cause); how the D4A miscoding and the zero-intersection
   data gaps were found; why static tiles instead of a server.
