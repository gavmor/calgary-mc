"""Terrain heightmap.

v1 has no true DEM (the City's DEM is a 1.2 GB file-only download, so it
is deliberately out of scope). Instead the terrain is interpolated from
the buildings' own ground elevations (``grd_elev_min_z``):

* ``interpolated`` (default): nearest-neighbour interpolation over the
  buildings' centroid ground elevations (scipy cKDTree; a coarse-grid
  nearest fallback if scipy is missing). Cells far from any building
  get the median ground elevation.
* ``flat``: the median ground elevation everywhere.

The heightmap is in metres, same shape as the voxel grid (length, width).
A future turn can swap this module for a real-DEM loader without
touching voxelisation — it only has to return the same array.
"""
from __future__ import annotations

import numpy as np

from .fetch import Building
from .geo import lonlat_to_local

try:
    from scipy.spatial import cKDTree

    _HAVE_SCIPY = True
except ImportError:  # pragma: no cover
    _HAVE_SCIPY = False


def build_heightmap(
    buildings: list[Building],
    lon_min: float,
    lat_max: float,
    width: int,
    length: int,
    scale: float = 1.0,
    mode: str = "interpolated",
    ref_lat: float = 51.05,
) -> np.ndarray:
    """Return a (length, width) float array of ground elevation in metres."""
    if not buildings:
        return np.zeros((length, width), dtype=float)
    grounds = np.array([b.ground_min_m for b in buildings], dtype=float)
    median_ground = float(np.median(grounds))
    if mode == "flat":
        return np.full((length, width), median_ground, dtype=float)
    if mode != "interpolated":
        raise ValueError(f"unknown terrain mode {mode!r}; use 'interpolated' or 'flat'")

    # Sample points: building centroids, in local metres.
    pts = np.array(
        [lonlat_to_local(*b.centroid_lonlat, lon_min, lat_max, ref_lat) for b in buildings],
        dtype=float,
    )
    # Cell-centre coordinates, in local metres.
    cx = (np.arange(width, dtype=float) + 0.5) / scale
    cz = (np.arange(length, dtype=float) + 0.5) / scale
    xx, zz = np.meshgrid(cx, cz)
    query = np.column_stack([xx.ravel(), zz.ravel()])

    if _HAVE_SCIPY:
        tree = cKDTree(pts)
        dist, idx = tree.query(query, k=1)
        heights = grounds[idx].reshape(length, width)
        # Cells further than 150 m from any building centroid are
        # "no data" — fill with the median rather than stretching a
        # distant building's ground level across a park / the river.
        heights = np.where(dist.reshape(length, width) > 150.0, median_ground, heights)
        return heights

    # Coarse-grid nearest fallback (no scipy): bin centroids into a
    # 25 m grid, then nearest-bin lookup per cell.
    cell = 25.0
    grid: dict[tuple[int, int], list[float]] = {}
    for (px, pz), g in zip(pts, grounds):
        grid.setdefault((int(px // cell), int(pz // cell)), []).append(float(g))
    heights = np.full((length, width), median_ground, dtype=float)
    keys = np.array(list(grid.keys()))
    for zi in range(length):
        for xi in range(width):
            gx, gz = int((cx[xi]) // cell), int((cz[zi]) // cell)
            best, best_d = None, 1e18
            for kx, kz in keys:
                d = (kx - gx) ** 2 + (kz - gz) ** 2
                if d < best_d:
                    best_d, best = d, (kx, kz)
            if best is not None and best_d <= 36:  # within ~6 bins = 150 m
                heights[zi, xi] = float(np.median(grid[best]))
    return heights
