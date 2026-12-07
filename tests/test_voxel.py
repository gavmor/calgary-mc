"""Tests: voxelisation + palette rules (no network).

Builds a tiny synthetic bbox with two buildings: a 5 m house and a
100 m tower, over a flat heightmap, and checks the column rules that
the schematic writer relies on.
"""
import numpy as np
import pytest

from calgary_mc.config import PALETTES
from calgary_mc.fetch import Building
from calgary_mc.voxel import KIND_LOW, KIND_TOWER, block_at, voxelise

PALETTE = PALETTES["default"]
# Tiny bbox: 0.002 deg lat (~223 m) x 0.002 deg lon (~140 m), NW corner
# at (-114.078, 51.054).
LON_MIN, LAT_MAX = -114.078, 51.054


def _building(lon0, lat0, dlon, dlat, ground, roof):
    ring = [(lon0, lat0), (lon0 + dlon, lat0), (lon0 + dlon, lat0 + dlat),
            (lon0, lat0 + dlat), (lon0, lat0)]
    return Building(struct_id="t", rings=[ring], ground_min_m=ground,
                    ground_max_m=ground, roof_m=roof)


def _grid():
    house = _building(-114.078, 51.053, 0.0002, 0.0001, 1045.0, 1050.0)   # 5 m
    tower = _building(-114.077, 51.053, 0.0003, 0.0002, 1045.0, 1145.0)  # 100 m
    from calgary_mc.geo import grid_size
    w, l = grid_size((51.052, 51.054, -114.078, -114.076), scale=1.0)
    heightmap = np.full((l, w), 1045.0)
    return voxelise([house, tower], heightmap, LON_MIN, LAT_MAX, w, l, scale=1.0, palette=PALETTE)


def test_voxelise_counts_and_heights():
    g = _grid()
    assert g.buildings_converted == 2
    assert g.min_building_h_m == pytest.approx(5.0)
    assert g.max_building_h_m == pytest.approx(100.0)
    assert g.height == 100  # roof at 100 blocks above min ground
    assert g.min_ground_m == pytest.approx(1045.0)


def test_low_house_is_brick_with_dark_roof():
    g = _grid()
    # House footprint is around x=0..14, z~89..100 (south of NW corner).
    # Find a house cell and check its column.
    zs, xs = np.where((g.roof_h > 0) & (g.kind == KIND_LOW))
    assert len(xs) > 0
    x, z = int(xs[0]), int(zs[0])
    assert block_at(g, PALETTE, x, 0, z) == "grass_block"  # terrain top
    assert block_at(g, PALETTE, x, 1, z) == "bricks"       # wall
    assert block_at(g, PALETTE, x, 4, z) == "deepslate_bricks"  # roof (y=4, roof_h=5)
    assert block_at(g, PALETTE, x, 5, z) is None           # air above roof


def test_tower_window_banding_is_deterministic():
    g = _grid()
    zs, xs = np.where((g.roof_h > 0) & (g.kind == KIND_TOWER))
    # Pick an interior (non-edge) tower cell.
    interior = [(int(x), int(z)) for z, x in zip(zs, xs) if not g.edge[z, x]]
    assert interior, "tower should have interior cells"
    x, z = interior[0]
    th = int(g.terrain_h[z, x])
    # Banding: every 3rd row above base (rel 2, 5, 8, ...) is glass.
    assert block_at(g, PALETTE, x, th + 2, z) == "glass"
    assert block_at(g, PALETTE, x, th + 5, z) == "glass"
    assert block_at(g, PALETTE, x, th + 0, z) == "light_gray_concrete"
    assert block_at(g, PALETTE, x, th + 1, z) == "light_gray_concrete"
    # Roof is the top block.
    assert block_at(g, PALETTE, x, int(g.roof_h[z, x]) - 1, z) == "gray_concrete"


def test_tower_edge_is_frame_not_glass():
    g = _grid()
    zs, xs = np.where((g.roof_h > 0) & (g.kind == KIND_TOWER) & g.edge)
    assert len(xs) > 0
    x, z = int(xs[0]), int(zs[0])
    th = int(g.terrain_h[z, x])
    assert block_at(g, PALETTE, x, th + 0, z) == "white_concrete"


def test_terrain_column_layers():
    g = _grid()
    # Flat heightmap at min ground -> terrain_h == 1 everywhere (min 1 block).
    assert g.terrain_h.min() == 1
    zs, xs = np.where(g.roof_h == 0)
    x, z = int(xs[0]), int(zs[0])
    assert block_at(g, PALETTE, x, 0, z) == "grass_block"
    assert block_at(g, PALETTE, x, 1, z) is None
