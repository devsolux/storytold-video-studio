"""``python -m backlot`` delegates to ``storytold_video.backlot`` (see ``backlot/__init__.py``)."""

from __future__ import annotations

import sys

try:
    from storytold_video.backlot.__main__ import main
except ModuleNotFoundError as exc:  # the package is not installed in this Python
    if (exc.name or "").split(".")[0] != "storytold_video":
        raise
    sys.exit(
        "backlot: the storytold-video package is not installed in this Python. "
        "Run `make install` (or `pip install -e .`) in the checkout, then retry."
    )

if __name__ == "__main__":
    raise SystemExit(main())
