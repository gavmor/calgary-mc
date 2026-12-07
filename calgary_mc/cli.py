"""CLI: ``calgary-mc``.

Self-documenting: ``calgary-mc --help`` lists every option.
On success it prints one JSON summary object to stdout (bbox, counts,
dimensions, height range, output paths) — easy to parse in a later
conversation turn. Errors are argparse errors naming the bad argument,
or a short ``error: ...`` line on stderr with a non-zero exit.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import config
from .api import convert_bbox


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="calgary-mc",
        description=(
            "Convert City of Calgary 3D building data (Open Calgary, "
            "dataset cchr-krqg) into a Minecraft Sponge schematic (.schem), "
            "1 block = 1 metre by default."
        ),
        epilog=(
            "Examples:\n"
            "  calgary-mc --place downtown --out calgary-downtown-v1.schem\n"
            "  calgary-mc --bbox 51.040,51.060,-114.090,-114.050 --out beltline.schem\n"
            "  calgary-mc --place downtown --palette glass --terrain flat --out test.schem\n"
            "Load in-game with WorldEdit / FAWE: //schem load <file>  then  //paste"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    area = p.add_argument_group("area (one of these is required)")
    area.add_argument(
        "--place",
        choices=sorted(config.PLACES),
        default=None,
        help=f"named area; known places: {sorted(config.PLACES)} (default: %(default)s)",
    )
    area.add_argument(
        "--bbox",
        default=None,
        metavar="LAT_MIN,LAT_MAX,LON_MIN,LON_MAX",
        help="explicit bbox, e.g. 51.046,51.054,-114.078,-114.062 (wins over --place)",
    )
    p.add_argument("--scale", type=float, default=config.DEFAULT_SCALE,
                   help="blocks per metre (default: %(default)s; 1 block = 1 m)")
    p.add_argument("--palette", choices=sorted(config.PALETTES), default=config.DEFAULT_PALETTE,
                   help="building palette preset (default: %(default)s)")
    p.add_argument("--terrain", choices=config.TERRAIN_MODES, default=config.DEFAULT_TERRAIN_MODE,
                   dest="terrain_mode",
                   help="terrain mode: interpolated ground elevations, or flat median (default: %(default)s)")
    p.add_argument("--out", default=config.DEFAULT_OUT_NAME,
                   help="output .schem path (default: %(default)s)")
    p.add_argument("--preview", default=None,
                   help="preview PNG path (default: <out-stem>-preview.png next to the .schem)")
    p.add_argument("--no-preview", action="store_true", help="skip the preview PNG")
    p.add_argument("--cache-dir", default=str(config.DEFAULT_CACHE_DIR),
                   help="where fetched building JSON is cached (default: %(default)s)")
    p.add_argument("--no-cache", action="store_true",
                   help="do not read from or write to the cache")
    p.add_argument("--force-refetch", action="store_true",
                   help="ignore the cache and re-fetch from the Socrata API")
    p.add_argument("--max-height", choices=["error", "clip"], default="error",
                   dest="max_height_mode",
                   help="what to do if the tallest roof exceeds 384 blocks (default: %(default)s)")
    p.add_argument("--summary", default=None,
                   help="also write the JSON summary to this file")
    p.add_argument("--list-places", action="store_true",
                   help="print the known places and their bboxes, then exit")
    p.add_argument("--count-only", action="store_true",
                   help="only query how many buildings are in the area, then exit")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_places:
        print(json.dumps(config.PLACES, indent=2))
        return 0

    if args.place is None and args.bbox is None:
        parser.error("one of --place or --bbox is required (e.g. --place downtown)")

    if args.count_only:
        from .fetch import count_buildings
        from .geo import resolve_bbox

        bbox = resolve_bbox(args.bbox, args.place)
        print(json.dumps({"bbox": list(bbox), "buildings": count_buildings(bbox)}, indent=2))
        return 0

    try:
        summary = convert_bbox(
            bbox=args.bbox,
            place=args.place,
            scale=args.scale,
            palette=args.palette,
            terrain_mode=args.terrain_mode,
            out=args.out,
            preview=args.preview,
            cache_dir=None if args.no_cache else args.cache_dir,
            force_refetch=args.force_refetch,
            max_height_mode=args.max_height_mode,
            write_preview=not args.no_preview,
        )
    except Exception as exc:  # user-facing error, not a traceback dump
        print(f"error: {exc}", file=sys.stderr)
        return 1

    text = summary.to_json()
    print(text)
    if args.summary:
        with open(args.summary, "w") as fh:
            fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
