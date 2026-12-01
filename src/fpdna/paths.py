"""Filesystem locations used by the project.

Raw data lives in ``data/raw`` (ignored by Git). Set ``FPDNA_DATA_DIR`` to keep it elsewhere.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def data_dir() -> Path:
    override = os.environ.get("FPDNA_DATA_DIR")
    return Path(override).resolve() if override else PROJECT_ROOT / "data"


def raw_dir() -> Path:
    """Directory holding the downloaded Wyscout public dataset."""
    return data_dir() / "raw" / "wyscout"


def reports_dir() -> Path:
    return PROJECT_ROOT / "reports"
