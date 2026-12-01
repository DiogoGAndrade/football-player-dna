"""Feature definitions (spec revision 2) and computation from summed counts.

The FEATURES table is the single source of truth: id, family, role, kind, numerator and
denominator (count names from ``counts.indicators``).

Roles:
* ``style``: primary playing-style representation (families A-D)
* ``performance``: supplementary performance descriptors (family E), never style
* ``set_piece`` / ``discipline``: separate optional profiles (families F, G)

Kinds:
* ``share``: numerator / denominator, both event counts on the same basis; NaN when the
  denominator is below ``d_min``
* ``p90``: numerator x 90 / exposure on the same basis; exposure is an interval, so three
  values are returned (at the midpoint, the lower and the upper exposure bound)
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from fpdna.features.counts import GRIDS
from fpdna.foundation.timebase import BASES


@dataclass(frozen=True)
class Feature:
    fid: str
    name: str
    family: str
    role: str
    kind: str
    numerator: str
    denominator: str | None = None
    duel_dependent: bool = False
    needs_coordinates: bool = False


FEATURES: tuple[Feature, ...] = (
    Feature("A1", "pass_share", "A", "style", "share", "pass", "act"),
    Feature("A2", "take_on_share", "A", "style", "share", "take_on", "act", True),
    Feature("A3", "carry_share", "A", "style", "share", "carry", "act"),
    Feature("A4", "shot_share", "A", "style", "share", "shot", "act"),
    Feature("A5", "defensive_share", "A", "style", "share", "defensive", "act", True),
    Feature("A6", "aerial_share", "A", "style", "share", "aerial", "act", True),
    Feature("B1", "forward_pass_share", "B", "style", "share", "forward", "nc_pass_coord",
            needs_coordinates=True),
    Feature("B2", "long_pass_share", "B", "style", "share", "long", "nc_pass_coord",
            needs_coordinates=True),
    Feature("B3", "high_pass_share", "B", "style", "share", "high", "pass"),
    Feature("B4", "cross_share", "B", "style", "share", "cross", "pass"),
    Feature("B5", "smart_pass_share", "B", "style", "share", "smart", "pass"),
    Feature("B6", "progressive_pass_share", "B", "style", "share", "progressive",
            "nc_pass_coord", needs_coordinates=True),
    Feature("B7", "final_third_entry_share", "B", "style", "share", "final_third_entry",
            "nc_pass_coord", needs_coordinates=True),
    Feature("B8", "head_pass_share", "B", "style", "share", "head", "pass"),
    Feature("C2", "box_share", "C", "style", "share", "box", "act_coord",
            needs_coordinates=True),
    Feature("C5", "left_side_share", "C", "style", "share", "left", "act_coord",
            needs_coordinates=True),
    Feature("D1", "open_play_actions_p90", "D", "style", "p90", "act"),
    Feature("D2", "defensive_actions_p90", "D", "style", "p90", "defensive", None, True),
    Feature("D3", "aerial_duels_p90", "D", "style", "p90", "aerial", None, True),
    Feature("D4", "shots_p90", "D", "style", "p90", "shot"),
    Feature("D5", "take_ons_p90", "D", "style", "p90", "take_on", None, True),
    Feature("D6", "crosses_p90", "D", "style", "p90", "cross"),
    Feature("E1", "pass_accuracy", "E", "performance", "share", "pass_acc_num",
            "pass_acc_den"),
    Feature("E2", "duel_win_share", "E", "performance", "share", "duel_won", "duel_outcome",
            True),
    Feature("E3", "key_passes_per_100_passes", "E", "performance", "share", "key_pass",
            "pass"),
    Feature("E4", "shot_on_target_share", "E", "performance", "share", "shot_on_target",
            "shot"),
    Feature("F1", "corners_p90", "F", "set_piece", "p90", "sp_corner"),
    Feature("F2", "free_kicks_p90", "F", "set_piece", "p90", "sp_free_kick"),
    Feature("F3", "throw_ins_p90", "F", "set_piece", "p90", "sp_throw_in"),
    Feature("F4", "penalties_p90", "F", "set_piece", "p90", "sp_penalty"),
    Feature("G1", "fouls_p90", "G", "discipline", "p90", "foul"),
)
# Location grid cells (C1) are generated: one share feature per cell, denominator act_coord.
GRID_FEATURES: dict[str, tuple[Feature, ...]] = {
    g: tuple(Feature(f"C1_{g}_{i}{j}", f"grid{g}_{i}{j}_share", "C", "style", "share",
                     f"grid{g}_{i}{j}", "act_coord", needs_coordinates=True)
             for i in range(nx) for j in range(ny))
    for g, (nx, ny) in GRIDS.items()
}
# Duel-free sensitivity variants (not part of the representation).
DUEL_FREE: tuple[Feature, ...] = (
    Feature("A1nd", "pass_share_no_duel", "A", "sensitivity", "share", "pass", "act_no_duel"),
    Feature("A5nd", "defensive_share_no_duel", "A", "sensitivity", "share",
            "defensive_no_duel", "act_no_duel"),
    Feature("D2nd", "defensive_actions_no_duel_p90", "D", "sensitivity", "p90",
            "defensive_no_duel"),
)


def by_id(fid: str) -> Feature:
    for f in FEATURES + DUEL_FREE + sum(GRID_FEATURES.values(), ()):
        if f.fid == fid:
            return f
    raise KeyError(fid)


def compute(counts: pd.DataFrame, features: tuple[Feature, ...] = FEATURES,
            d_min: float = 0.0) -> pd.DataFrame:
    """Features for each row of summed counts.

    ``counts`` holds ``<count>__<basis>`` columns plus ``minutes_{lo,mid,hi}__<basis>`` for
    rates. Output columns: ``<fid>__<basis>`` (share, or per-90 at the midpoint) and, for
    per-90 features, ``<fid>_lo__<basis>`` / ``<fid>_hi__<basis>`` (rate at the upper / lower
    exposure bound respectively, so lo <= hi).
    """
    out = {}
    for b in BASES:
        for f in features:
            num = counts[f"{f.numerator}__{b}"].astype(float)
            if f.kind == "share":
                den = counts[f"{f.denominator}__{b}"].astype(float)
                out[f"{f.fid}__{b}"] = (num / den).where((den > 0) & (den >= d_min))
            else:
                mid = counts[f"minutes_mid__{b}"].astype(float)
                lo = counts[f"minutes_lo__{b}"].astype(float)
                hi = counts[f"minutes_hi__{b}"].astype(float)
                out[f"{f.fid}__{b}"] = (num * 90 / mid).where(mid > 0)
                out[f"{f.fid}_lo__{b}"] = (num * 90 / hi).where(hi > 0)
                out[f"{f.fid}_hi__{b}"] = (num * 90 / lo).where(lo > 0)
    return pd.DataFrame(out, index=counts.index)


def aggregate(pm_counts: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """Sum counts and exposure bounds over arbitrary groups (profile, split half, ...)."""
    num_cols = [c for c in pm_counts.columns if c.endswith(("__regulation", "__actual"))
                and c not in group_cols]
    g = pm_counts.groupby(group_cols)[num_cols].sum()
    for b in BASES:
        g[f"minutes_mid__{b}"] = (g[f"minutes_lo__{b}"] + g[f"minutes_hi__{b}"]) / 2
    return g


def denominator_columns(features: tuple[Feature, ...] = FEATURES) -> list[str]:
    return sorted({f.denominator for f in features if f.denominator})
