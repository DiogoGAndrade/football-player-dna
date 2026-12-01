"""Time bases and the guard against mixing them.

Two bases exist, and every exposure or count column carries its basis as a suffix:

* ``regulation``: nominal minutes (periods capped at 45 or 15) and events in regulation time.
* ``actual``: elapsed minutes including stoppage time, and all in-play events.

Columns are named ``<quantity>__<basis>``. Rates must combine a count and an exposure of the
same basis; :func:`per90` refuses anything else.
"""

from __future__ import annotations

import pandas as pd

BASES = ("regulation", "actual")
SEP = "__"


class BasisMismatchError(ValueError):
    """A rate was requested from a count and an exposure of different time bases."""


def col(quantity: str, basis: str) -> str:
    if basis not in BASES:
        raise ValueError(f"unknown basis {basis!r}")
    return f"{quantity}{SEP}{basis}"


def basis_of(column: str) -> str:
    if SEP not in column:
        raise BasisMismatchError(f"column {column!r} carries no basis suffix")
    basis = column.rsplit(SEP, 1)[1]
    if basis not in BASES:
        raise BasisMismatchError(f"column {column!r} has unknown basis {basis!r}")
    return basis


def per90(df: pd.DataFrame, count_column: str, minutes_column: str) -> pd.Series:
    """Rate per 90 minutes. Raises if the two columns are on different bases.

    Rows with zero exposure give NaN, never infinity.
    """
    b_count, b_min = basis_of(count_column), basis_of(minutes_column)
    if b_count != b_min:
        raise BasisMismatchError(
            f"{count_column!r} is on the {b_count} basis but {minutes_column!r} is on {b_min}")
    minutes = df[minutes_column].astype(float)
    return (df[count_column].astype(float) * 90.0 / minutes).where(minutes > 0)
