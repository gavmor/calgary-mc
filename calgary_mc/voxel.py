"""Voxelisation: footprints + heights -> per-cell columns.

Output is a compact column representation, not a dense 3D array
(a 1 km x 1 km x 250 m volume at 1 block/m is ~250M cells, almost all
air). The schematic writer expands columns layer by layer.

Per cell (x east, z south):
  * ``terrain_h`` — terrain blocks, y = 0 .. terrain_h-1. Top block is
    grass, the one below dirt, the rest stone.
  * ``roof_h`` — 0 if no building; otherwise the building occupies
    y = terrain_h .. roof_h-1, with the top block the roof material.
    Buildings sit on the terrain, never floating: the building base is
    the terrain height *under that cell*.
  * ``kind`` — 0 none, 1 low (< low_max_m), 2 mid, 3 tower.
  * ``edge`` — True if the cell is on the footprint boundary (used for
    tower frames).

Heights are in blocks: ``blocks = round((elev_m - min_ground_m) * scale)``.
``min_ground_m`` is the lowest terrain in the bbox, so y = 0 is the
lowest ground and the schematic height is ``max roof_h``.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .fetch import Building
from .raster import rasterize_polygon

KIND_NONE = 0
KIND_LOW = 1
KIND_MID = 2
KIND_TOWER = 3


@dataclass
class VoxelGrid:
    width: int  # cells, +X east
    length: int  # cells, +Z south
    height: int  # cells, +Y up; == max roof_h (0 if no buildings)
    terrain_h: np.ndarray  # (length, width) int16, >= 1
    roof_h: np.ndarray  # (length, width) int16, 0 = no building
    kind: np.ndarray  # (length, width) uint8
    edge: np.ndarray  # (length, width) bool
    min_ground_m: float
    max_ground_m: float
    buildings_converted: int
    buildings_skipped_too_small: int = 0
    min_building_h_m: float = 0.0
    max_building_h_m: float = 0.0

    @property
    def building_cells(self) -> int:
        return int(np.count_nonzero(self.roof_h))

    def block_counts(self) -> dict[str, int]:
        """Approximate placed-block counts by category (no air)."""
        terrain = int(self.terrain_h.sum())
        building = int((self.roof_h - self.terrain_h).clip(min=0).sum())
        return {"terrain": terrain, "building": building, "total": terrain + building}


def wall_block_for(kind: int, palette: dict) -> str:
    if kind == KIND_LOW:
        return palette["low_wall"]
    if kind == KIND_MID:
        return palette["mid_wall"]
    return palette["tower_wall"]


def roof_block_for(kind: int, palette: dict) -> str:
    if kind == KIND_LOW:
        return palette["low_roof"]
    if kind == KIND_MID:
        return palette["mid_roof"]
    return palette["tower_roof"]


def block_at(grid: VoxelGrid, palette: dict, x: int, y: int, z: int) -> str | None:
    """Block id (no 'minecraft:' prefix) at a cell, or None for air.

    Pure function of the column data — this is what the tests and the
    schematic writer both use, so palette changes stay in one place.
    """
    th = int(grid.terrain_h[z, x])
    rh = int(grid.roof_h[z, x])
    if y < th:
        if y == th - 1:
            return palette["terrain_top"]
        if y == th - 2:
            return palette["terrain_dirt"]
        return palette["terrain_stone"]
    if rh == 0 or y >= rh:
        return None
    kind = int(grid.kind[z, x])
    if y == rh - 1:
        return roof_block_for(kind, palette)
    if kind == KIND_TOWER:
        # Window banding: every Nth block-row above the base is glass;
        # edge/corner columns stay concrete so the tower keeps a frame.
        rel = y - th
        if rel % int(palette["window_band_every"]) == int(palette["window_band_every"]) - 1:
            return palette["tower_glass"]
        if grid.edge[z, x]:
            return palette["tower_frame"]
        return palette["tower_wall"]
    return wall_block_for(kind, palette)


def voxelise(
    buildings: list[Building],
    heightmap_m: np.ndarray,
    lon_min: float,
    lat_max: float,
    width: int,
    length: int,
    scale: float = 1.0,
    palette: dict | None = None,
    ref_lat: float = 51.05,
    max_height_mode: str = "error",
    max_schematic_height: int = 384,
) -> VoxelGrid:
    """Build the column grid for ``buildings`` over ``heightmap_m``.

    ``max_height_mode``: "error" raises if the tallest roof would exceed
    ``max_schematic_height``; "clip" caps roofs at that height.
    """
    from .config import PALETTES, DEFAULT_PALETTE

    palette = dict(PALETTES[DEFAULT_PALETTE]) if palette is None else dict(palette)
    min_ground = float(heightmap_m.min())
    max_ground = float(heightmap_m.max())
    terrain_h = np.maximum(1, np.round((heightmap_m - min_ground) * scale)).astype(np.int16)

    roof_h = np.zeros((length, width), dtype=np.int16)
    kind = np.zeros((length, width), dtype=np.uint8)
    edge = np.zeros((length, width), dtype=bool)

    heights_m: list[float] = []
    converted = 0
    skipped_small = 0
    for b in buildings:
        h_m = b.height_m
        if h_m <= 0:
            skipped_small += 1
            continue
        # Rasterise in local metres via geo conversion.
        from .geo import lonlat_to_local

        rings_m = [
            [lonlat_to_local(lon, lat, lon_min, lat_max, ref_lat) for lon, lat in ring]
            for ring in b.rings
        ]
        mask = rasterize_polygon(rings_m, width, length, scale)
        cells = int(mask.sum())
        if cells == 0:
            skipped_small += 1
            continue
        if h_m < float(palette["low_max_m"]):
            k = KIND_LOW
        elif h_m < float(palette["mid_max_m"]):
            k = KIND_MID
        else:
            k = KIND_TOWER
        # Roof height in blocks, per cell: terrain under the cell + height.
        # Use the building's own ground level for the roof so a tower on
        # a slope does not lean: roof_m is absolute, terrain is local.
        roof_abs = int(round((b.roof_m - min_ground) * scale))
        # Per-cell roof: at least one building block above local terrain.
        per_cell_roof = np.maximum(roof_abs, terrain_h + 1)
        # Only overwrite cells this building claims; on overlap (rare:
        # stacked / adjoining footprints) keep the taller roof.
        take = mask & (per_cell_roof > roof_h)
        roof_h[take] = per_cell_roof[take]
        kind[take] = k
        heights_m.append(h_m)
        converted += 1

    # Edge cells: a building cell with any 4-neighbour outside a building.
    has = roof_h > 0
    padded = np.pad(has, 1)
    edge = has & ~(
        padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:]
    )

    height = int(roof_h.max()) if converted else int(terrain_h.max())
    if height > max_schematic_height:
        if max_height_mode == "clip":
            roof_h = np.minimum(roof_h, max_schematic_height).astype(np.int16)
            height = max_schematic_height
        elif max_height_mode == "error":
            raise ValueError(
                f"tallest roof would be {height} blocks, over the "
                f"{max_schematic_height}-block limit — use --max-height clip "
                f"or a smaller --scale"
            )
        else:
            raise ValueError(f"unknown max_height_mode {max_height_mode!r}")

    return VoxelGrid(
        width=width,
        length=length,
        height=height,
        terrain_h=terrain_h,
        roof_h=roof_h,
        kind=kind,
        edge=edge,
        min_ground_m=min_ground,
        max_ground_m=max_ground,
        buildings_converted=converted,
        buildings_skipped_too_small=skipped_small,
        min_building_h_m=min(heights_m) if heights_m else 0.0,
        max_building_h_m=max(heights_m) if heights_m else 0.0,
    )
