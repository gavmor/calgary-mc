"""Tests: coordinate conversion and bbox handling (no network)."""
import math

import pytest

from calgary_mc.geo import (
    bbox_size_m,
    grid_size,
    local_to_lonlat,
    lonlat_to_local,
    metres_per_deg_lon,
    resolve_bbox,
)


def test_metres_per_deg_lon_at_calgary():
    # 111320 * cos(51.05 deg) ~= 69_980 m; the config's rounded 69_900
    # is the same number to <0.2%.
    assert metres_per_deg_lon(51.05) == pytest.approx(69_981, rel=1e-3)
    assert metres_per_deg_lon(0.0) == pytest.approx(111_320, rel=1e-6)


def test_lonlat_roundtrip():
    lon_min, lat_max = -114.078, 51.054
    x, z = lonlat_to_local(-114.070, 51.050, lon_min, lat_max)
    assert x == pytest.approx(0.008 * metres_per_deg_lon(51.05), rel=1e-9)  # 0.008 deg east
    assert z == pytest.approx(0.004 * 111_320, rel=1e-9)  # 0.004 deg south of north edge
    lon, lat = local_to_lonlat(x, z, lon_min, lat_max)
    assert lon == pytest.approx(-114.070)
    assert lat == pytest.approx(51.050)


def test_northwest_corner_is_origin():
    x, z = lonlat_to_local(-114.078, 51.054, -114.078, 51.054)
    assert (x, z) == (0.0, 0.0)


def test_downtown_grid_size():
    # Downtown bbox: 0.008 deg lat (~891 m) x 0.016 deg lon (~1120 m).
    w, l = grid_size((51.046, 51.054, -114.078, -114.062), scale=1.0)
    assert (w, l) == (1120, 891)
    w2, l2 = grid_size((51.046, 51.054, -114.078, -114.062), scale=0.5)
    assert (w2, l2) == (560, 446)


def test_resolve_bbox_place_and_string():
    assert resolve_bbox(place="downtown") == (51.046, 51.054, -114.078, -114.062)
    assert resolve_bbox("51.0,51.1,-114.1,-114.0") == (51.0, 51.1, -114.1, -114.0)
    assert resolve_bbox((51.0, 51.1, -114.1, -114.0), place="downtown") == (51.0, 51.1, -114.1, -114.0)


def test_resolve_bbox_errors():
    with pytest.raises(ValueError, match="unknown place"):
        resolve_bbox(place="nowhere")
    with pytest.raises(ValueError, match="--bbox needs 4 numbers"):
        resolve_bbox("51.0,51.1")
    with pytest.raises(ValueError, match="lat_min < lat_max"):
        resolve_bbox((51.1, 51.0, -114.1, -114.0))
    with pytest.raises(ValueError, match="--bbox or --place"):
        resolve_bbox()
