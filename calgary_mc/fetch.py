"""Fetching Calgary 3D buildings from Open Calgary (Socrata).

Dataset: "3D Buildings - Citywide", id ``cchr-krqg``,
https://data.calgary.ca/Base-Maps/3D-Buildings-Citywide/cchr-krqg

One row per building. Only the columns this package needs are selected.
Fetching is cached: a second run for the same bbox re-reads the cache
instead of hitting the API, so re-running with a different palette or
terrain mode is free. Pass ``force_refetch=True`` to bypass the cache.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

from .config import API_BASE, API_PAGE_SIZE, DATASET_ID


@dataclass
class Building:
    """One building, normalised from a Socrata row."""

    struct_id: str
    # Footprint rings: list of rings, each a list of (lon, lat) points.
    # First ring is the exterior; later rings are holes.
    rings: list[list[tuple[float, float]]]
    ground_min_m: float  # grd_elev_min_z, metres (CGVD28)
    ground_max_m: float  # grd_elev_max_z
    roof_m: float  # rooftop_elev_z, metres
    stage: str = ""

    @property
    def height_m(self) -> float:
        """Building height = roof elevation - lowest ground elevation."""
        return self.roof_m - self.ground_min_m

    @property
    def centroid_lonlat(self) -> tuple[float, float]:
        ring = self.rings[0]
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        return sum(xs) / len(xs), sum(ys) / len(ys)


def cache_path(cache_dir: str | Path, bbox: tuple[float, float, float, float]) -> Path:
    """Deterministic cache filename for a bbox (rounded to 4 decimals)."""
    key = ",".join(f"{v:.4f}" for v in bbox)
    digest = hashlib.sha256(key.encode()).hexdigest()[:12]
    return Path(cache_dir) / f"{DATASET_ID}_{digest}.json"


def _parse_row(row: dict[str, Any]) -> Building | None:
    """Parse one Socrata row; return None (and a reason) if unusable."""
    try:
        polygon = row["polygon"]
        coords = polygon["coordinates"]
        ptype = polygon["type"]
        if ptype == "Polygon":
            polys = [coords]
        elif ptype == "MultiPolygon":
            polys = coords
        else:
            return None
        # Keep the largest polygon only (a MultiPolygon building is
        # vanishingly rare here; the largest ring set is its footprint).
        polys = sorted(polys, key=lambda p: len(p[0]), reverse=True)
        rings = [[(float(x), float(y)) for x, y in ring] for ring in polys[0]]
        return Building(
            struct_id=str(row.get("struct_id", "")),
            rings=rings,
            ground_min_m=float(row["grd_elev_min_z"]),
            ground_max_m=float(row["grd_elev_max_z"]),
            roof_m=float(row["rooftop_elev_z"]),
            stage=str(row.get("stage", "")),
        )
    except (KeyError, TypeError, ValueError):
        return None


def parse_rows(rows: list[dict[str, Any]]) -> tuple[list[Building], int]:
    """Parse Socrata rows -> (buildings, skipped_count)."""
    buildings: list[Building] = []
    skipped = 0
    for row in rows:
        b = _parse_row(row)
        if b is None:
            skipped += 1
        else:
            buildings.append(b)
    return buildings, skipped


def _fetch_from_api(bbox: tuple[float, float, float, float]) -> list[dict[str, Any]]:
    lat_min, lat_max, lon_min, lon_max = bbox
    where = f"within_box(polygon, {lat_max}, {lon_min}, {lat_min}, {lon_max})"
    fields = "struct_id,polygon,grd_elev_min_z,grd_elev_max_z,rooftop_elev_z,stage"
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        params = {
            "$select": fields,
            "$where": where,
            "$limit": API_PAGE_SIZE,
            "$offset": offset,
            "$order": "struct_id",
        }
        resp = requests.get(API_BASE, params=params, timeout=60)
        resp.raise_for_status()
        page = resp.json()
        if not page:
            break
        rows.extend(page)
        if len(page) < API_PAGE_SIZE:
            break
        offset += API_PAGE_SIZE
    return rows


@dataclass
class FetchResult:
    buildings: list[Building]
    fetched_rows: int
    skipped_rows: int
    from_cache: bool
    cache_file: Path | None = None


def fetch_buildings(
    bbox: tuple[float, float, float, float],
    cache_dir: str | Path | None = None,
    force_refetch: bool = False,
) -> FetchResult:
    """Fetch (or load from cache) the buildings in ``bbox``.

    ``bbox`` is (lat_min, lat_max, lon_min, lon_max).
    """
    cache_file = cache_path(cache_dir, bbox) if cache_dir is not None else None
    if cache_file is not None and cache_file.exists() and not force_refetch:
        rows = json.loads(cache_file.read_text())
        buildings, skipped = parse_rows(rows)
        return FetchResult(buildings, len(rows), skipped, from_cache=True, cache_file=cache_file)
    rows = _fetch_from_api(bbox)
    if cache_file is not None:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(rows))
    buildings, skipped = parse_rows(rows)
    return FetchResult(buildings, len(rows), skipped, from_cache=False, cache_file=cache_file)


def count_buildings(bbox: tuple[float, float, float, float]) -> int:
    """Cheap row count for a bbox (one Socrata aggregate query)."""
    lat_min, lat_max, lon_min, lon_max = bbox
    where = f"within_box(polygon, {lat_max}, {lon_min}, {lat_min}, {lon_max})"
    resp = requests.get(
        API_BASE, params={"$select": "count(*)", "$where": where}, timeout=60
    )
    resp.raise_for_status()
    return int(resp.json()[0]["count"])
