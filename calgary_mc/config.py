"""Defaults for calgary_mc.

All magic numbers live here. Every default is overridable by CLI flag
or by API keyword argument — nothing in the other modules hardcodes a
bbox, a scale, or a palette rule.
"""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------- data source
DATASET_ID = "cchr-krqg"
DATASET_NAME = "3D Buildings - Citywide"
DATASET_URL = "https://data.calgary.ca/Base-Maps/3D-Buildings-Citywide/cchr-krqg"
API_BASE = "https://data.calgary.ca/resource/cchr-krqg.json"
# Socrata returns at most 50_000 rows per page; downtown bboxes are far below it.
API_PAGE_SIZE = 50_000
ATTRIBUTION = (
    "City of Calgary, Open Calgary — '3D Buildings - Citywide' "
    "(data.calgary.ca, dataset cchr-krqg). "
    "Data is provided under the City of Calgary Open Data terms; "
    "see https://data.calgary.ca/ for the licence."
)

# Columns used (Socrata, GeoJSON polygon in lon/lat):
#   polygon          GeoJSON Polygon / MultiPolygon, coordinates [lon, lat]
#   grd_elev_min_z   ground elevation at the building's lowest point, metres (CGVD28)
#   grd_elev_max_z   ground elevation at the building's highest point, metres
#   rooftop_elev_z   maximum roof elevation, metres
#   struct_id        stable building id
#   stage            CONSTRUCTED / CHANGED / NEW / ...
# Building height (m) = rooftop_elev_z - grd_elev_min_z.

# ---------------------------------------------------------------- places
# Named bboxes: (lat_min, lat_max, lon_min, lon_max).
# "downtown" is the commercial core around 51.050, -114.070.
PLACES: dict[str, tuple[float, float, float, float]] = {
    "downtown": (51.046, 51.054, -114.078, -114.062),
}
DEFAULT_PLACE = "downtown"
DEFAULT_BBOX = PLACES[DEFAULT_PLACE]

# ---------------------------------------------------------------- geometry
# Equirectangular projection centred on the bbox. Accurate to <1 m over a
# ~1 km area at Calgary's latitude; no pyproj / GDAL needed for v1.
REF_LAT = 51.05
METRES_PER_DEG_LAT = 111_320.0
# 1 deg lon = 111320 * cos(lat); cos(51.05 deg) ~= 0.628 -> ~69_900 m.
METRES_PER_DEG_LON = 111_320.0 * 0.628  # == 111320*cos(radians(51.05))

# ---------------------------------------------------------------- scale
# Blocks per metre. 1.0 = 1 block = 1 metre (1:1).
DEFAULT_SCALE = 1.0
# Tallest downtown tower is ~243 m; with terrain offset this is the
# schematic height at scale 1. If scale * max height would exceed this,
# convert_bbox() raises unless max_height_mode == "clip".
MAX_SCHEMATIC_HEIGHT = 384

# ---------------------------------------------------------------- terrain
# "interpolated": nearest-neighbour (scipy cKDTree) interpolation of each
# building's grd_elev_min_z, falling back to the median ground elevation
# where no building is near. "flat": median ground elevation everywhere.
DEFAULT_TERRAIN_MODE = "interpolated"
TERRAIN_MODES = ("interpolated", "flat")

# ---------------------------------------------------------------- palette
# Deterministic, height-based. Rules are (height band, wall, roof).
# Towers get window banding (see voxel.py): every 3rd block-row is glass,
# edge/corner columns are concrete, so the facade reads as floors.
# Block ids are Java-edition ids without the "minecraft:" prefix;
# the schematic writer adds the prefix.
PALETTES: dict[str, dict] = {
    "default": {
        "low_max_m": 12.0,      # < 12 m: houses / sheds
        "low_wall": "bricks",
        "low_roof": "deepslate_bricks",
        "mid_max_m": 60.0,      # 12–60 m: mid-rise
        "mid_wall": "quartz_block",
        "mid_roof": "gray_concrete",
        "tower_wall": "light_gray_concrete",
        "tower_glass": "glass",
        "tower_frame": "white_concrete",
        "tower_roof": "gray_concrete",
        "window_band_every": 3,  # every Nth block-row of a tower is glass
        "terrain_stone": "stone",
        "terrain_dirt": "dirt",
        "terrain_top": "grass_block",
    },
    # All-glass towers, brick low-rise — same bands, different walls.
    "glass": {
        "low_max_m": 12.0,
        "low_wall": "bricks",
        "low_roof": "deepslate_bricks",
        "mid_max_m": 60.0,
        "mid_wall": "glass",
        "mid_roof": "gray_concrete",
        "tower_wall": "glass",
        "tower_glass": "glass",
        "tower_frame": "white_concrete",
        "tower_roof": "gray_concrete",
        "window_band_every": 2,
        "terrain_stone": "stone",
        "terrain_dirt": "dirt",
        "terrain_top": "grass_block",
    },
    # Deliberately flat / cheap to render: one wall block per band.
    "monochrome": {
        "low_max_m": 12.0,
        "low_wall": "stone_bricks",
        "low_roof": "stone_bricks",
        "mid_max_m": 60.0,
        "mid_wall": "stone_bricks",
        "mid_roof": "stone_bricks",
        "tower_wall": "stone_bricks",
        "tower_glass": "stone_bricks",
        "tower_frame": "stone_bricks",
        "tower_roof": "stone_bricks",
        "window_band_every": 3,
        "terrain_stone": "stone",
        "terrain_dirt": "dirt",
        "terrain_top": "grass_block",
    },
}
DEFAULT_PALETTE = "default"

# ---------------------------------------------------------------- output
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "calgary-mc"
DEFAULT_OUT_NAME = "calgary-downtown-v1.schem"
# Sponge Schematic v3, via mcschematic. Version string is passed through
# to mcschematic; "JE_1_20_4" is the default it documents.
SCHEMATIC_VERSION = "JE_1_20_4"
