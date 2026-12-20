from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

SLD_CSV = RAW / "EPA_SmartLocationDatabase_V3_Jan_2021_Final.csv"
NWI_GDB = RAW / "Natl_WI.gdb"
NWI_LAYER = "NationalWalkabilityIndex"

BLOCK_GROUPS = PROCESSED / "block_groups.parquet"
GEOMETRY = PROCESSED / "block_group_geometry.parquet"

NODATA = -99999

# EPA National Walkability Index (June 2021 methodology): each input is rank-scored
# 1-20, then weighted. Keys are the rank columns, values are the weights.
NWI_WEIGHTS = {
    "D3B_Ranked": 1 / 3,
    "D4A_Ranked": 1 / 3,
    "D2B_Ranked": 1 / 6,
    "D2A_Ranked": 1 / 6,
}
