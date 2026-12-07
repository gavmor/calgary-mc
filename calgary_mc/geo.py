"""Lon/lat <-> local metres, and bbox <-> grid geometry.

Orientation (documented, do not change silently):
  * +X is east, +Z is south. The schematic origin (0, 0) is the
    north-west corner of the bbox.
  * A top-down preview therefore has north at the top, east at the right,
    and the layout is not mirrored or rotated.
  * +Y is up. y = 0 is the lowest terrain in the bbox (see voxel.py).
"""
from __future__ import annotations

import math

from .config import METRES_PER_DEG_LAT, PLACES


def metres_per_deg_lon(lat_deg: float = 51.05) -> float:
    """Metres in one degree of longitude at ``lat_deg`` (equirectangular)."""
    return 111_320.0 * math.cos(math.radians(lat_deg))


def lonlat_to_local(
    lon: float, lat: float, lon_min: float, lat_max: float, ref_lat: float = 51.05
) -> tuple[float, float]:
    """Lon/lat -> (x_east_m, z_south_m) from the bbox's north-west corner."""
    x = (lon - lon_min) * metres_per_deg_lon(ref_lat)
    z = (lat_max - lat) * METRES_PER_DEG_LAT
    return x, z


def local_to_lonlat(
    x: float, z: float, lon_min: float, lat_max: float, ref_lat: float = 51.05
) -> tuple[float, float]:
    """Inverse of :func:`lonlat_to_local`."""
    lon = lon_min + x / metres_per_deg_lon(ref_lat)
    lat = lat_max - z / METRES_PER_DEG_LAT
    return lon, lat


def bbox_size_m(bbox: tuple[float, float, float, float], ref_lat: float = 51.05) -> tuple[float, float]:
    """(width_east_m, length_south_m) for a (lat_min, lat_max, lon_min, lon_max) bbox."""
    lat_min, lat_max, lon_min, lon_max = bbox
    width = (lon_max - lon_min) * metres_per_deg_lon(ref_lat)
    length = (lat_max - lat_min) * METRES_PER_DEG_LAT
    return width, length


def grid_size(
    bbox: tuple[float, float, float, float], scale: float = 1.0, ref_lat: float = 51.05
) -> tuple[int, int]:
    """(width_cells, length_cells) at ``scale`` blocks per metre."""
    width_m, length_m = bbox_size_m(bbox, ref_lat)
    return max(1, int(math.ceil(width_m * scale))), max(1, int(math.ceil(length_m * scale)))


def resolve_bbox(
    bbox: str | tuple[float, float, float, float] | None = None,
    place: str | None = None,
) -> tuple[float, float, float, float]:
    """Resolve a bbox from a place name and/or an explicit bbox.

    ``bbox`` may be a ``(lat_min, lat_max, lon_min, lon_max)`` tuple or a
    comma string ``"lat_min,lat_max,lon_min,lon_max"``. ``place`` is a key
    of :data:`calgary_mc.config.PLACES`. An explicit bbox wins over a place.
    """
    if bbox is not None:
        if isinstance(bbox, str):
            parts = [float(p) for p in bbox.split(",")]
            if len(parts) != 4:
                raise ValueError(
                    f"--bbox needs 4 numbers lat_min,lat_max,lon_min,lon_max, got {bbox!r}"
                )
            bbox = tuple(parts)  # type: ignore[assignment]
        lat_min, lat_max, lon_min, lon_max = (float(v) for v in bbox)
        if not (lat_min < lat_max and lon_min < lon_max):
            raise ValueError(f"bbox must have lat_min < lat_max and lon_min < lon_max, got {bbox!r}")
        return lat_min, lat_max, lon_min, lon_max
    if place is not None:
        if place not in PLACES:
            raise ValueError(f"unknown place {place!r}; known places: {sorted(PLACES)}")
        return PLACES[place]
    raise ValueError("pass --bbox or --place (e.g. --place downtown)")
