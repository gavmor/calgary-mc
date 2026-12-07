"""Output: Sponge Schematic v3 (.schem) via the ``mcschematic`` package.

Why mcschematic and not hand-rolled NBT: its ``setBlock`` runs at
~1M blocks/s (measured), so a ~10M-block downtown build takes ~10 s,
and it owns the Sponge v3 encoding (palette, varint BlockData,
DataVersion). Hand-rolled NBT is the fallback if mcschematic ever
breaks — the writer is isolated here, so swapping it does not touch
fetch / geometry / voxelisation.

The writer consumes a :class:`calgary_mc.voxel.VoxelGrid` column by
column, using the same palette rules as
:func:`calgary_mc.voxel.block_at` (kept as the single reference for
what block goes where; the writer inlines the same logic for speed).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import SCHEMATIC_VERSION
from .voxel import KIND_LOW, KIND_MID, KIND_TOWER, VoxelGrid


def _palette_names(palette: dict) -> list[str]:
    """Distinct 'minecraft:<id>' names this palette can emit, sorted."""
    names = {
        palette["terrain_stone"], palette["terrain_dirt"], palette["terrain_top"],
        palette["low_wall"], palette["low_roof"],
        palette["mid_wall"], palette["mid_roof"],
        palette["tower_wall"], palette["tower_glass"], palette["tower_frame"],
        palette["tower_roof"],
    }
    return [f"minecraft:{n}" for n in sorted(names)]


def write_schematic(
    grid: VoxelGrid,
    palette: dict,
    out_path: str | Path,
    version: str = SCHEMATIC_VERSION,
) -> dict[str, Any]:
    """Write ``grid`` to ``out_path`` (.schem, Sponge v3).

    Returns info: path, size_bytes, width/height/length, palette used,
    blocks_placed (non-air). ``out_path`` may or may not end in .schem.
    """
    from mcschematic import MCSchematic, Version

    out_path = Path(out_path)
    if out_path.suffix != ".schem":
        out_path = out_path.with_suffix(".schem")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    schem = MCSchematic()
    set_block = schem.setBlock

    # Local aliases — this loop runs ~10M times for downtown.
    th_arr = grid.terrain_h
    rh_arr = grid.roof_h
    kind_arr = grid.kind
    edge_arr = grid.edge
    stone = f"minecraft:{palette['terrain_stone']}"
    dirt = f"minecraft:{palette['terrain_dirt']}"
    grass = f"minecraft:{palette['terrain_top']}"
    low_wall = f"minecraft:{palette['low_wall']}"
    low_roof = f"minecraft:{palette['low_roof']}"
    mid_wall = f"minecraft:{palette['mid_wall']}"
    mid_roof = f"minecraft:{palette['mid_roof']}"
    tower_wall = f"minecraft:{palette['tower_wall']}"
    tower_glass = f"minecraft:{palette['tower_glass']}"
    tower_frame = f"minecraft:{palette['tower_frame']}"
    tower_roof = f"minecraft:{palette['tower_roof']}"
    band_every = int(palette["window_band_every"])
    band_glass_row = band_every - 1

    placed = 0
    for z in range(grid.length):
        th_row = th_arr[z]
        rh_row = rh_arr[z]
        kind_row = kind_arr[z]
        edge_row = edge_arr[z]
        for x in range(grid.width):
            th = int(th_row[x])
            # Terrain: stone, then dirt, then grass on top.
            for y in range(th):
                if y == th - 1:
                    set_block((x, y, z), grass)
                elif y == th - 2:
                    set_block((x, y, z), dirt)
                else:
                    set_block((x, y, z), stone)
            placed += th
            rh = int(rh_row[x])
            if rh <= th:
                continue
            k = int(kind_row[x])
            if k == KIND_LOW:
                wall, roof = low_wall, low_roof
            elif k == KIND_MID:
                wall, roof = mid_wall, mid_roof
            else:  # KIND_TOWER: banding handled per row below
                wall, roof = tower_wall, tower_roof
            is_edge = bool(edge_row[x])
            for y in range(th, rh):
                if y == rh - 1:
                    set_block((x, y, z), roof)
                elif k == KIND_TOWER and (y - th) % band_every == band_glass_row:
                    set_block((x, y, z), tower_glass)
                elif k == KIND_TOWER and is_edge:
                    set_block((x, y, z), tower_frame)
                else:
                    set_block((x, y, z), wall)
            placed += rh - th

    ver = Version[version]
    schem.save(str(out_path.parent), out_path.stem, ver)
    return {
        "path": str(out_path),
        "size_bytes": out_path.stat().st_size,
        "width": grid.width,
        "height": grid.height,
        "length": grid.length,
        "palette": _palette_names(palette),
        "blocks_placed": placed,
    }


def read_schematic_info(path: str | Path) -> dict[str, Any]:
    """Read back a .schem with nbtlib (independent of mcschematic).

    Returns Width/Height/Length, Schematic Version, DataVersion and
    the palette (block-state strings). Does not decode BlockData.
    """
    import nbtlib

    root = nbtlib.load(str(path), gzipped=True)  # File is itself the root compound
    palette = sorted(root["Palette"].keys())
    return {
        "path": str(path),
        "width": int(root["Width"]),
        "height": int(root["Height"]),
        "length": int(root["Length"]),
        "version": int(root["Version"]),
        "data_version": int(root["DataVersion"]),
        "palette": palette,
        "block_data_bytes": len(bytes(root["BlockData"])),
    }


def sample_blocks(path: str | Path, positions: list[tuple[int, int, int]]) -> dict[str, str]:
    """Load a .schem with mcschematic and read blocks at ``positions``."""
    from mcschematic import MCSchematic

    schem = MCSchematic(str(path))
    return {f"{x},{y},{z}": schem.getBlockDataAt((x, y, z)) for x, y, z in positions}
