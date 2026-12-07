"""Tests: footprint rasterisation (no network)."""
import numpy as np

from calgary_mc.raster import rasterize_polygon


def square(x0, z0, size):
    return [[(x0, z0), (x0 + size, z0), (x0 + size, z0 + size), (x0, z0 + size), (x0, z0)]]


def test_square_10x10_is_100_cells():
    mask = rasterize_polygon(square(0, 0, 10), width=20, length=20, scale=1.0)
    assert mask.dtype == bool
    assert int(mask.sum()) == 100
    assert mask[0, 0] and mask[9, 9]
    assert not mask[10, 10] and not mask[0, 10]


def test_square_offset_and_scale():
    # 5 m square at (10, 10), scale 2 blocks/m -> 10x10 cells = 100.
    mask = rasterize_polygon(square(10, 10, 5), width=40, length=40, scale=2.0)
    assert int(mask.sum()) == 100
    assert mask[20, 20] and mask[29, 29]
    assert not mask[19, 19]


def test_hole_is_not_filled():
    outer = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
    hole = [(4, 4), (6, 4), (6, 6), (4, 6), (4, 4)]
    mask = rasterize_polygon([outer, hole], width=20, length=20, scale=1.0)
    assert int(mask.sum()) == 100 - 4
    assert not mask[5, 5]
    assert mask[0, 0]


def test_polygon_outside_grid_is_empty():
    mask = rasterize_polygon(square(100, 100, 5), width=20, length=20, scale=1.0)
    assert int(mask.sum()) == 0


def test_partial_overlap_clips_to_grid():
    mask = rasterize_polygon(square(-5, -5, 10), width=20, length=20, scale=1.0)
    assert int(mask.sum()) == 25
