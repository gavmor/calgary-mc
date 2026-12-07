"""Orchestration: fetch -> terrain -> voxelise -> schematic + preview.

This is the one place that wires the modules together. Everything
parameterised here is also a CLI flag (see cli.py) and an API keyword
(see convert_bbox below), so a future turn can drive it either way.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import config
from .fetch import fetch_buildings
from .geo import grid_size, resolve_bbox
from .terrain import build_heightmap
from .voxel import voxelise


@dataclass
class ConversionSummary:
    bbox: tuple[float, float, float, float]
    place: str | None
    scale: float
    palette: str
    terrain_mode: str
    fetched_rows: int
    skipped_rows: int
    from_cache: bool
    buildings_converted: int
    buildings_skipped_too_small: int
    width: int
    length: int
    height: int
    min_building_h_m: float
    max_building_h_m: float
    min_ground_m: float
    max_ground_m: float
    block_counts: dict[str, int]
    schematic_path: str
    schematic_bytes: int
    schematic_palette: list[str]
    preview_path: str | None = None
    cache_file: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["bbox"] = list(d["bbox"])
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


def convert_bbox(
    bbox: str | tuple[float, float, float, float] | None = None,
    place: str | None = None,
    scale: float = config.DEFAULT_SCALE,
    palette: str | dict = config.DEFAULT_PALETTE,
    terrain_mode: str = config.DEFAULT_TERRAIN_MODE,
    out: str | Path | None = None,
    preview: str | Path | None = None,
    cache_dir: str | Path | None = config.DEFAULT_CACHE_DIR,
    force_refetch: bool = False,
    max_height_mode: str = "error",
    write_preview: bool = True,
) -> ConversionSummary:
    """Convert one Calgary bbox to a Minecraft schematic.

    Returns a :class:`ConversionSummary` (also JSON-serialisable).
    Example::

        from calgary_mc import convert_bbox
        s = convert_bbox(place="downtown", out="downtown.schem")
        print(s.width, s.length, s.height, s.buildings_converted)
    """
    from .preview import render_preview
    from .schematic import write_schematic

    bbox_t = resolve_bbox(bbox, place)
    if isinstance(palette, str):
        if palette not in config.PALETTES:
            raise ValueError(f"unknown palette {palette!r}; known: {sorted(config.PALETTES)}")
        palette_name = palette
        palette_dict = dict(config.PALETTES[palette])
    else:
        palette_name = "custom"
        palette_dict = dict(palette)
    if terrain_mode not in config.TERRAIN_MODES:
        raise ValueError(f"unknown terrain mode {terrain_mode!r}; use {config.TERRAIN_MODES}")

    lat_min, lat_max, lon_min, lon_max = bbox_t
    width, length = grid_size(bbox_t, scale)

    fetched = fetch_buildings(bbox_t, cache_dir=cache_dir, force_refetch=force_refetch)
    heightmap = build_heightmap(
        fetched.buildings, lon_min, lat_max, width, length, scale, mode=terrain_mode
    )
    grid = voxelise(
        fetched.buildings,
        heightmap,
        lon_min,
        lat_max,
        width,
        length,
        scale=scale,
        palette=palette_dict,
        max_height_mode=max_height_mode,
        max_schematic_height=config.MAX_SCHEMATIC_HEIGHT,
    )

    out_path = Path(out) if out is not None else Path(config.DEFAULT_OUT_NAME)
    schem_info = write_schematic(grid, palette_dict, out_path)

    preview_path: str | None = None
    if write_preview:
        p = (
            Path(preview)
            if preview is not None
            else out_path.parent / (out_path.stem + "-preview.png")
        )
        render_preview(grid, p, title=f"Calgary {place or bbox_t} — top-down, north up")
        preview_path = str(p)

    return ConversionSummary(
        bbox=bbox_t,
        place=place,
        scale=scale,
        palette=palette_name,
        terrain_mode=terrain_mode,
        fetched_rows=fetched.fetched_rows,
        skipped_rows=fetched.skipped_rows,
        from_cache=fetched.from_cache,
        buildings_converted=grid.buildings_converted,
        buildings_skipped_too_small=grid.buildings_skipped_too_small,
        width=grid.width,
        length=grid.length,
        height=grid.height,
        min_building_h_m=round(grid.min_building_h_m, 2),
        max_building_h_m=round(grid.max_building_h_m, 2),
        min_ground_m=round(grid.min_ground_m, 2),
        max_ground_m=round(grid.max_ground_m, 2),
        block_counts=grid.block_counts(),
        schematic_path=str(out_path),
        schematic_bytes=schem_info["size_bytes"],
        schematic_palette=schem_info["palette"],
        preview_path=preview_path,
        cache_file=str(fetched.cache_file) if fetched.cache_file else None,
    )
