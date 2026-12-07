# calgary-mc — Calgary 3D buildings → Minecraft schematics

A reusable utility, not a one-off script. It fetches the City of Calgary's
open 3D building data, extrudes every footprint to its real roof height
at 1 block = 1 metre, and writes a Sponge Schematic v3 (`.schem`) that
WorldEdit / FAWE can paste into a Java Minecraft world — plus a top-down
preview PNG for a quick visual check.

Inspired by [Helsinki 3D](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d)
(the city's digital twin); Calgary's equivalent source is Open Calgary.

![Downtown Calgary, top-down — north up, 1 px = 1 block = 1 m, darker = taller](calgary-downtown-v1-preview.png)

*Downtown Calgary, 282 buildings, 1120 × 891 m, tallest 243 m. The `.schem` for this build is in [Releases](https://github.com/gavmor/calgary-mc/releases) — or build it yourself with the command below.*

![Detail: the downtown tower cluster, cropped from the preview above](calgary-downtown-detail.png)

*Detail: the tower cluster in the centre of downtown. Dark red is the tallest towers, orange is mid-rise, pale is low-rise, green is terrain.*

## Data source & attribution

- **City of Calgary, Open Calgary — "3D Buildings - Citywide"**,
  dataset `cchr-krqg`,
  https://data.calgary.ca/Base-Maps/3D-Buildings-Citywide/cchr-krqg
- Fetched live from the Socrata API
  `https://data.calgary.ca/resource/cchr-krqg.json` (GeoJSON polygons in
  lon/lat; `grd_elev_min_z` / `grd_elev_max_z` ground elevations and
  `rooftop_elev_z` roof elevation, metres, CGVD28).
- Building height = `rooftop_elev_z - grd_elev_min_z`.
- Data is provided under the City of Calgary Open Data terms — see
  https://data.calgary.ca/ for the licence. Keep the attribution if you
  redistribute a schematic built from it.

## Install

```bash
cd ~/workspace/calgary-minecraft
python3 -m venv .venv
.venv/bin/python -m ensurepip --upgrade   # only if the venv has no pip
.venv/bin/python -m pip install -e .      # installs the `calgary-mc` command
```

## Canonical commands

```bash
# Downtown Calgary, the demo build (282 buildings, ~1120 x 891 m)
.venv/bin/calgary-mc --place downtown --out calgary-downtown-v1.schem

# A different area: explicit bbox lat_min,lat_max,lon_min,lon_max
.venv/bin/calgary-mc --bbox 51.040,51.060,-114.090,-114.050 --out beltline.schem

# Same area, different look, no re-fetch (cached buildings are reused)
.venv/bin/calgary-mc --place downtown --palette glass --terrain flat --out downtown-glass.schem

# Just count buildings in an area first
.venv/bin/calgary-mc --place downtown --count-only
```

Every successful run prints one JSON summary to stdout (bbox, buildings
fetched/converted, dimensions, height range, output paths); `--summary
file.json` also writes it to a file.

## Releases

The `.schem` is released, not just committed: pushing a `v*` tag
(e.g. `v0.1.0`) runs CI, rebuilds the downtown schematic fresh from the
tagged code, and attaches `calgary-downtown-v1.schem` (plus its preview
PNG and summary JSON) to the GitHub Release. Download it from
[Releases](https://github.com/gavmor/calgary-mc/releases).

## Python API (5 lines)

```python
from calgary_mc import convert_bbox
s = convert_bbox(place="downtown", out="downtown.schem")
print(s.to_json())          # width, length, height, buildings_converted, ...
# Or a different area / scale / palette:
s = convert_bbox(bbox=(51.040, 51.060, -114.090, -114.050),
                 scale=0.5, palette="glass", out="beltline.schem")
```

Lower-level pieces are importable too and swappable independently:

| module | job |
|---|---|
| `calgary_mc.fetch` | Socrata fetch + cache (`fetch_buildings`, `Building`) |
| `calgary_mc.geo` | lon/lat → local metres, bbox → grid (`resolve_bbox`, `grid_size`) |
| `calgary_mc.raster` | footprint polygon → grid cells (`rasterize_polygon`) |
| `calgary_mc.terrain` | heightmap from building ground elevations (`build_heightmap`) |
| `calgary_mc.voxel` | columns + palette rules (`voxelise`, `block_at`) |
| `calgary_mc.schematic` | Sponge v3 writer + read-back (`write_schematic`, `read_schematic_info`) |
| `calgary_mc.preview` | top-down PNG (`render_preview`) |
| `calgary_mc.config` | **all defaults** — places, scale, palettes, terrain modes |

To swap one piece (e.g. a real DEM for terrain, or a new palette), add
a function with the same signature and pass it through `convert_bbox`
in a future turn — no other module needs to change.

## How it works

- **Orientation:** +X east, +Z south, origin at the bbox's north-west
  corner. A top-down view has north at the top — the layout is not
  mirrored or rotated. y = 0 is the lowest terrain in the bbox.
- **Scale:** 1 block = 1 m by default (`--scale` is blocks per metre).
  Tallest downtown tower ≈ 243 m, so a scale-1 downtown build is
  ~250 blocks tall — inside the 384-block schematic limit.
- **Geometry:** equirectangular projection at lat 51.05°
  (1° lat = 111,320 m; 1° lon ≈ 69,981 m). Accurate to <1 m over a ~1 km
  area; no pyproj/GDAL needed.
- **Terrain:** nearest-neighbour interpolation (scipy cKDTree) of the
  buildings' `grd_elev_min_z`, median ground where no building is near
  (150 m cutoff). `--terrain flat` uses the median everywhere.
- **Buildings:** footprint extruded from local terrain to roof height.
  Palette is deterministic by height: <12 m brick, 12–60 m quartz,
  >60 m glass + concrete frame with window banding every 3rd row,
  dark roof slab on top. No randomness.
- **Cache:** fetched buildings JSON is cached under
  `~/.cache/calgary-mc/` (or `--cache-dir`), keyed by bbox, so
  re-running with a different palette/terrain does not re-hit the API.
  `--force-refetch` bypasses it.

## Load it in-game (Java, WorldEdit / FAWE)

```
//schem load calgary-downtown-v1.schem
//paste
```

Paste at ground level: y = 0 in the schematic is the lowest terrain in
the bbox, so paste with your feet at the height you want that lowest
ground to sit at. The build is ~1120 × 891 blocks for downtown — paste
it in an empty area, and consider FAWE for the paste speed.

## Known limits (v1)

- **LoD1 extrusion only.** Roof height is the single max (`rooftop_elev_z`);
  roof *shape* (slopes, setbacks, parapets) is not in the dataset, so
  towers are flat-topped prisms. No textures, no interiors, no windows
  beyond the banding, no street furniture.
- **Terrain is interpolated, not a true DEM.** The City's LiDAR DEM is a
  1.2 GB file-only download and is deliberately out of scope for v1.
  Ground between buildings is a nearest-neighbour guess; the Bow River
  (north edge of downtown) has no water — it renders as low terrain.
- **No building attributes** beyond height: no year built, no use, no
  names. The Helsinki model has those; Calgary's open dataset does not
  expose them in this table.
- **1 block = 1 m** means small houses are chunky and the file is big
  (downtown ≈ 26M placed blocks in a 1120 × 891 × 247 volume).
  Use `--scale 0.5` for a smaller build.
- Verified only as far as: the `.schem` parses back (dimensions,
  palette, sampled blocks) and the preview PNG was inspected. It has
  **not** been pasted into a live Minecraft world yet.

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
```

Covers coordinate conversion, a known building's height math
(struct 3673: 1289.4039 − 1046.24 = 243.16 m), footprint rasterisation
(square / hole / clipping), palette/banding rules, and a round-trip
parse of a tiny generated schematic. No test hits the network.
