"""Top-down preview PNG of a VoxelGrid.

North is up, east is right (same orientation as the schematic).
Terrain is green, shaded by elevation; buildings are shaded by roof
height (taller = darker/redder), so the downtown tower cluster reads
at a glance. This is a QA image — check it for floating buildings,
holes, or a mirrored layout before calling a build done.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .voxel import VoxelGrid


def render_preview(
    grid: VoxelGrid,
    out_path: str | Path,
    title: str = "Calgary — Minecraft preview (top-down, north up)",
) -> Path:
    """Render the preview PNG and return its path."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    terrain = grid.terrain_h.astype(float)
    # Normalise terrain shading over its own range (a few metres).
    t_range = max(float(terrain.max() - terrain.min()), 1.0)
    t_norm = (terrain - terrain.min()) / t_range

    has_building = grid.roof_h > 0
    # Building height above local terrain, in blocks.
    b_height = np.where(has_building, grid.roof_h - grid.terrain_h, 0).astype(float)
    b_max = max(float(b_height.max()), 1.0)
    b_norm = b_height / b_max

    # Base image: terrain greens.
    terrain_cmap = LinearSegmentedColormap.from_list(
        "terrain", ["#8a9a5b", "#6f8f4f", "#557a3d"]
    )
    img = terrain_cmap(t_norm)[..., :3]
    # Buildings: height-shaded from pale yellow (low) to dark red (tall).
    building_cmap = LinearSegmentedColormap.from_list(
        "buildings", ["#f7e8a0", "#e8a34c", "#b03a2e", "#4a0e0e"]
    )
    img[has_building] = building_cmap(b_norm[has_building])[..., :3]

    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(img, interpolation="nearest", origin="upper")
    ax.set_title(title, fontsize=11)
    ax.set_xlabel("east  (+X)  —  1 px = 1 block = 1 m at scale 1")
    ax.set_ylabel("south  (+Z)  —  north is up")
    ax.set_xticks([])
    ax.set_yticks([])
    # Legend swatches, drawn as text (kept simple and deterministic).
    ax.text(
        0.01,
        0.01,
        f"buildings: {grid.buildings_converted}  •  "
        f"tallest {grid.max_building_h_m:.0f} m  •  "
        f"grid {grid.width} x {grid.length}  •  height {grid.height} blocks",
        transform=ax.transAxes,
        fontsize=9,
        color="white",
        bbox=dict(facecolor="black", alpha=0.55, boxstyle="round,pad=0.3"),
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return out_path
