from __future__ import annotations

import sys
from pathlib import Path


def get_app_root() -> Path:
    """Return the directory that should hold data files and bundled assets."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent