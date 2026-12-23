"""Rebuild the tiny made-up dataset the browser tests run against (needs tippecanoe).

uv run python tests/ui/make_fixtures.py
"""

import json
import subprocess
import tempfile
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
CLEVELAND = (-81.68, 41.48)

BLOCK_GROUP = {
    "id": "390351000001", "pop": 1975, "nwi": 9.7, "core": 7.0, "r_conn": 6, "r_transit": 15,
    "r_jobmix": 9, "r_hhmix": 7, "transit": 1, "flag": 0, "lever": 1, "peer_lever": 1,
}  # fmt: skip
COUNTY = {"county": "39035", "state": "Ohio", "pop": 1250000, "nwi": 11.2, "core": 10.4,
          "transit": 0.9}  # fmt: skip

JSON = {
    "national": {"population": 1000, "mean": 9.5, "pct_below_average": 0.5977},
    "places": {
        "states": {"OH": "Ohio", "TN": "Tennessee"},
        "rows": [
            ["county", "Cuyahoga County", "OH", -81.72, 41.76, "39035", [-104, 33.5, -88, 43.5]],
            ["place", "Cleveland", "OH", *CLEVELAND, "3916000", [-81.74, 41.44, -81.62, 41.52]],
            ["place", "Cleveland", "TN", -84.87, 35.18, "4715400", None],
        ],
    },
    "metros": [
        {"id": "17460", "name": "Cleveland-Elyria, OH", "pop": 2061766, "nwi": 10.2,
         "transit": 0.57, "gap_D3B": 3.3, "gap_D4A": 3.3, "gap_D2B": 1.6, "gap_D2A": 1.6}
    ],
}  # fmt: skip


def square(center, half_lon, half_lat, properties):
    x, y = center
    ring = [
        [x - half_lon, y - half_lat], [x + half_lon, y - half_lat], [x + half_lon, y + half_lat],
        [x - half_lon, y + half_lat], [x - half_lon, y - half_lat],
    ]  # fmt: skip
    geometry = {"type": "Polygon", "coordinates": [ring]}
    return {"type": "Feature", "properties": properties, "geometry": geometry}


def tiles(name, layer, feature, zooms):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "f.geojson"
        source.write_text(json.dumps(feature))
        subprocess.run(
            ["tippecanoe", "-o", str(FIXTURES / f"{name}.pmtiles"), "-l", layer, *zooms,
             "--force", "--quiet", str(source)],
            check=True,
        )  # fmt: skip


def main():
    FIXTURES.mkdir(exist_ok=True)
    for name, content in JSON.items():
        (FIXTURES / f"{name}.json").write_text(json.dumps(content) + "\n")
    # the county sits in the middle of the national view; the block group covers Cleveland
    tiles("counties", "county", square((-96, 38.5), 8, 5, COUNTY), ["-Z0", "-z6"])
    tiles("block_groups", "bg", square(CLEVELAND, 0.08, 0.06, BLOCK_GROUP), ["-Z6", "-z10"])
    tiles("places", "place", square(CLEVELAND, 0.05, 0.03, {"id": "3916000"}), ["-Z4", "-z11"])


if __name__ == "__main__":
    main()
