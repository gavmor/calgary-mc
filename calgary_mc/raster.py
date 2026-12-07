"""Rasterise footprint polygons onto the 1 m (or scaled) grid.

A footprint is a list of rings in local metres (x east, z south, from
:func:`calgary_mc.geo.lonlat_to_local`). The exterior ring is filled;
later rings are holes.

Shapely is the primary path. If it is unavailable, a pure-Python
scanline point-in-polygon fallback covers simple polygons (no holes,
no self-intersection) so the geometry tests still run.
"""
from __future__ import annotations

import numpy as np

try:
    from shapely.geometry import Polygon as _ShapelyPolygon
    from shapely.prepared import prep as _prep

    _HAVE_SHAPELY = True
except ImportError:  # pragma: no cover - shapely is a declared dependency
    _HAVE_SHAPELY = False


def _point_in_ring(x: float, z: float, ring: list[tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon for one ring."""
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, zi = ring[i]
        xj, zj = ring[j]
        if (zi > z) != (zj > z):
            x_int = xi + (z - zi) * (xj - xi) / (zj - zi)
            if x < x_int:
                inside = not inside
        j = i
    return inside


def rasterize_polygon(
    rings_m: list[list[tuple[float, float]]],
    width: int,
    length: int,
    scale: float = 1.0,
) -> np.ndarray:
    """Boolean (length, width) mask of grid cells whose centre is inside.

    Cells are indexed [z, x]; cell (x, z) covers local metres
    [x/scale, (x+1)/scale) east and [z/scale, (z+1)/scale) south.
    """
    mask = np.zeros((length, width), dtype=bool)
    if not rings_m:
        return mask
    exterior = rings_m[0]
    holes = rings_m[1:]
    xs = [p[0] for p in exterior]
    zs = [p[1] for p in exterior]
    x0 = max(0, int(np.floor(min(xs) * scale)))
    x1 = min(width, int(np.ceil(max(xs) * scale)))
    z0 = max(0, int(np.floor(min(zs) * scale)))
    z1 = min(length, int(np.ceil(max(zs) * scale)))
    if x1 <= x0 or z1 <= z0:
        return mask

    if _HAVE_SHAPELY:
        poly = _ShapelyPolygon(exterior, holes=holes if holes else None)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty:
            return mask
        prepared = _prep(poly)
        # Vectorised-ish scan over the bbox: test cell centres in chunks.
        cx = (np.arange(x0, x1, dtype=float) + 0.5) / scale
        cz = (np.arange(z0, z1, dtype=float) + 0.5) / scale
        # shapely has no bulk point test without shapely 2 vectorisation;
        # use its vectorised contains via numpy arrays (shapely >= 2).
        try:
            from shapely import contains_xy  # type: ignore

            xx, zz = np.meshgrid(cx, cz)
            mask[z0:z1, x0:x1] = contains_xy(poly, xx, zz)
            return mask
        except ImportError:
            pass
        for zi in range(z0, z1):
            for xi in range(x0, x1):
                from shapely.geometry import Point

                if prepared.contains(Point((xi + 0.5) / scale, (zi + 0.5) / scale)):
                    mask[zi, xi] = True
        return mask

    # Pure-Python fallback.
    for zi in range(z0, z1):
        zc = (zi + 0.5) / scale
        for xi in range(x0, x1):
            xc = (xi + 0.5) / scale
            if _point_in_ring(xc, zc, exterior) and not any(
                _point_in_ring(xc, zc, hole) for hole in holes
            ):
                mask[zi, xi] = True
    return mask


def footprint_cells(
    rings_lonlat: list[list[tuple[float, float]]],
    lon_min: float,
    lat_max: float,
    width: int,
    length: int,
    scale: float = 1.0,
    ref_lat: float = 51.05,
) -> np.ndarray:
    """Rasterise a lon/lat footprint directly (conversion + rasterise)."""
    from .geo import lonlat_to_local

    rings_m = [
        [lonlat_to_local(lon, lat, lon_min, lat_max, ref_lat) for lon, lat in ring]
        for ring in rings_lonlat
    ]
    return rasterize_polygon(rings_m, width, length, scale)
