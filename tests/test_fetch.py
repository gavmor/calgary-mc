"""Tests: Socrata row parsing and building height math (no network).

The tallest-building fixture is a real downtown row (struct_id 3673,
Brookfield Place area): rooftop 1289.4039 m over ground 1046.24 m.
"""
from calgary_mc.fetch import Building, parse_rows
import pytest

TALLEST_ROW = {
    "struct_id": "3673",
    "grd_elev_min_z": "1046.24",
    "grd_elev_max_z": "1047.10",
    "rooftop_elev_z": "1289.4039",
    "stage": "CONSTRUCTED",
    "polygon": {
        "type": "Polygon",
        "coordinates": [[
            [-114.0630, 51.0480], [-114.0620, 51.0480],
            [-114.0620, 51.0490], [-114.0630, 51.0490],
            [-114.0630, 51.0480],
        ]],
    },
}


def test_tallest_building_height_math():
    buildings, skipped = parse_rows([TALLEST_ROW])
    assert skipped == 0
    b = buildings[0]
    assert b.struct_id == "3673"
    # Height = roof - lowest ground, the definition used everywhere.
    assert b.height_m == pytest.approx(1289.4039 - 1046.24, rel=1e-9)
    assert b.height_m == pytest.approx(243.16, abs=0.01)


def test_parse_skips_rows_missing_elevations():
    bad = dict(TALLEST_ROW)
    del bad["rooftop_elev_z"]
    buildings, skipped = parse_rows([TALLEST_ROW, bad, {"struct_id": "x"}])
    assert len(buildings) == 1
    assert skipped == 2


def test_parse_multipolygon_keeps_largest():
    row = dict(TALLEST_ROW)
    small = [[[-114.0, 51.0], [-114.0001, 51.0], [-114.0001, 51.0001], [-114.0, 51.0]]]
    row["polygon"] = {"type": "MultiPolygon", "coordinates": [small, TALLEST_ROW["polygon"]["coordinates"]]}
    buildings, _ = parse_rows([row])
    assert len(buildings[0].rings[0]) == 5  # the large ring, not the small one


def test_centroid():
    b, _ = parse_rows([TALLEST_ROW])
    lon, lat = b[0].centroid_lonlat
    assert lon == pytest.approx(-114.0626, abs=1e-4)
    assert lat == pytest.approx(51.0484, abs=1e-4)
