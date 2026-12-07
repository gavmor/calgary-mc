"""`python -m calgary_mc` — same as the `calgary-mc` console script."""
from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
