"""Tests: schematic round-trip (no network, tiny grid)."""
import numpy as np

from calgary_mc.config import PALETTES
from calgary_mc.fetch import Building
from calgary_mc.schematic import read_schematic_info, sample_blocks, write_schematic
from calgary_mc.voxel import voxelise
from test_voxel import _building, _grid  # noqa: F401  (reuse the tiny fixtures)


def test_tiny_schematic_round_trip(tmp_path):
    grid = _grid()
    out = tmp_path / "tiny.schem"
    info = write_schematic(grid, PALETTES["default"], out)
    assert out.exists()
    assert info["size_bytes"] > 1000
    assert info["width"] == grid.width
    assert info["height"] == grid.height
    assert info["length"] == grid.length

    # Independent read-back with nbtlib: Sponge v3, same dimensions.
    back = read_schematic_info(out)
    assert back["version"] == 2  # Sponge Schematic v3 == Version 2 in the file? see below
    assert (back["width"], back["height"], back["length"]) == (grid.width, grid.height, grid.length)
    assert "minecraft:grass_block" in back["palette"]
    assert "minecraft:bricks" in back["palette"]
    assert "minecraft:glass" in back["palette"]

    # Spot-check actual blocks through mcschematic's own loader.
    zs, xs = np.where((grid.roof_h > 0) & (grid.kind == 1))
    x, z = int(xs[0]), int(zs[0])
    samples = sample_blocks(out, [(x, 0, z), (x, 1, z), (x, 4, z), (x, 5, z)])
    assert samples[f"{x},0,{z}"] == "minecraft:grass_block"
    assert samples[f"{x},1,{z}"] == "minecraft:bricks"
    assert samples[f"{x},4,{z}"] == "minecraft:deepslate_bricks"
    assert samples[f"{x},5,{z}"] == "minecraft:air"
