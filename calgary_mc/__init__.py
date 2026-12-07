"""calgary_mc — procedural Calgary 3D buildings -> Minecraft schematics.

Data: City of Calgary Open Data, "3D Buildings - Citywide" (cchr-krqg).
See README.md for install and use; see config.py for all defaults.

Quick API::

    from calgary_mc import convert_bbox
    summary = convert_bbox(place="downtown", out="downtown.schem")
    print(summary.to_json())
"""
from __future__ import annotations

from .api import ConversionSummary, convert_bbox
from .config import DEFAULT_BBOX, PALETTES, PLACES
from .fetch import Building, fetch_buildings

__all__ = [
    "convert_bbox",
    "ConversionSummary",
    "Building",
    "fetch_buildings",
    "DEFAULT_BBOX",
    "PALETTES",
    "PLACES",
]

__version__ = "0.1.0"
