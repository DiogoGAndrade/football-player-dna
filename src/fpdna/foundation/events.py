"""Event-level data-quality rules (R01 to R07) and time placement on both bases.

Original columns are never modified. Rules add flag columns (``dq_*``) and cleaned copies
(``*_clean``). Each event also gets its elapsed time on the actual basis and, for events in
regulation time, on the nominal (regulation) basis.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.audit.minutes import NOMINAL_LENGTH, PLAY_PERIODS, MatchClock

DEDUP_KEY = ["match_id", "team_id", "player_id", "type_id", "subtype_id", "period",
             "event_sec", "x", "y", "end_x", "end_y"]
OPEN_PLAY_TYPES = ("Pass", "Duel", "Shot", "Others on the ball")

# R04a: categories in which every non-missing value of that coordinate is (0,0) or (100,100).
# Derived from the data (all seven competitions) on 2026-11-11: each listed category is at
# exactly 100%, and the next-highest category is below 50%, so the list does not depend on a
# cut-off. A data-integration test re-derives it.
STRUCTURAL_START = frozenset({
    ("Free Kick", "Goal kick"),
    ("Goalkeeper leaving line", "Goalkeeper leaving line"),
    ("Interruption", "Whistle"),
    ("Save attempt", "Reflexes"),
    ("Save attempt", "Save attempt"),
})
STRUCTURAL_END = frozenset({
    ("Foul", "Hand foul"), ("Foul", "Late card foul"), ("Foul", "Out of game foul"),
    ("Foul", "Protest"), ("Foul", "Simulation"), ("Foul", "Time lost foul"),
    ("Foul", "Violent Foul"),
    ("Free Kick", "Free kick shot"),
    ("Interruption", "Ball out of the field"), ("Interruption", "Whistle"),
    ("Offside", "Offside"),
    ("Shot", "Shot"),
})
# R04b exemption: corner kicks genuinely start at a corner of the pitch.
CORNER_KICK = ("Free Kick", "Corner")


def _is_corner_pair(x: pd.Series, y: pd.Series) -> pd.Series:
    return (((x == 0) & (y == 0)) | ((x == 100) & (y == 100))).fillna(False).astype(bool)


def placeholder_categories(events: pd.DataFrame, which: str) -> set[tuple[str, str]]:
    """Re-derive the R04a categories: every non-missing pair is a corner value."""
    a, b = ("x", "y") if which == "start" else ("end_x", "end_y")
    sub = events["subtype_name"].fillna(events["type_name"])
    d = events[events[a].notna()]
    corner = _is_corner_pair(d[a], d[b])
    share = corner.groupby([d["type_name"], sub.loc[d.index]]).mean()
    return {k for k, v in share.items() if v == 1.0}


def time_offsets(lengths: pd.DataFrame) -> pd.DataFrame:
    """Per match and period: elapsed start on the actual and nominal axes."""
    rows = []
    for mid, row in lengths.iterrows():
        clock = MatchClock(row.to_dict())
        for p in clock.periods:
            rows.append({"match_id": mid, "period": p,
                         "start_actual": clock.start_actual[p],
                         "start_nominal": clock.start_nominal[p]})
    return pd.DataFrame(rows)


def clean_events(events: pd.DataFrame, lengths: pd.DataFrame) -> pd.DataFrame:
    """Apply R01 to R07 as flags and cleaned copies; place events on both time axes."""
    ev = events.copy()
    sub_clean = ev["subtype_name"].where(ev["subtype_name"].notna(),
                                         np.where(ev["type_name"] == "Offside", "Offside", None))
    ev["subtype_clean"] = sub_clean
    ev["dq_r05_offside_subtype"] = ev["subtype_name"].isna() & (ev["type_name"] == "Offside")

    # R01: duplicates by content; keep the lowest event id.
    order = ev.sort_values("event_id").index
    dup = ev.loc[order].duplicated(subset=DEDUP_KEY, keep="first")
    ev["dq_r01_duplicate"] = dup.reindex(ev.index)

    # R02, R03, R04: cleaned coordinates.
    for c in ("x", "y", "end_x", "end_y"):
        ev[f"{c}_clean"] = ev[c].astype(float)
    out_of_range = pd.Series(False, index=ev.index)
    for c in ("x", "y", "end_x", "end_y"):
        bad = (ev[c] < 0) | (ev[c] > 100)
        out_of_range |= bad.fillna(False).astype(bool)
        ev[f"{c}_clean"] = ev[f"{c}_clean"].clip(0, 100)
    ev["dq_r02_out_of_range"] = out_of_range
    ev["dq_r03_single_position"] = ev["n_positions"] == 1

    key = list(zip(ev["type_name"], ev["subtype_clean"], strict=True))
    s_struct = pd.Series([k in STRUCTURAL_START for k in key], index=ev.index)
    e_struct = pd.Series([k in STRUCTURAL_END for k in key], index=ev.index)
    s_corner = _is_corner_pair(ev["x"], ev["y"])
    e_corner = _is_corner_pair(ev["end_x"], ev["end_y"])
    corner_kick = pd.Series([k == CORNER_KICK for k in key], index=ev.index)
    ev["dq_r04a_start"] = s_struct & ev["x"].notna()
    ev["dq_r04a_end"] = e_struct & ev["end_x"].notna()
    ev["dq_r04b_start"] = s_corner & ~s_struct & ~corner_kick
    ev["dq_r04b_end"] = e_corner & ~e_struct
    for flag, cols in (("start", ("x_clean", "y_clean")), ("end", ("end_x_clean", "end_y_clean"))):
        mask = ev[f"dq_r04a_{flag}"] | ev[f"dq_r04b_{flag}"]
        for c in cols:
            ev.loc[mask, c] = np.nan

    # R06, R07.
    ev["in_play"] = ev["period"].isin(PLAY_PERIODS)
    ev["dq_r06_shootout"] = ev["period"] == "P"
    ev["attributed"] = ev["player_id"] != 0
    ev["dq_r07_unattributed"] = ~ev["attributed"]

    # Time placement.
    cap = ev["period"].map(NOMINAL_LENGTH).astype(float) * 60.0
    ev["in_regulation"] = ev["in_play"] & (ev["event_sec"] <= cap)
    offs = time_offsets(lengths)
    ev = ev.merge(offs, on=["match_id", "period"], how="left")
    ev["t_actual"] = ev["start_actual"] + ev["event_sec"] / 60.0
    ev["t_nominal"] = (ev["start_nominal"] + ev["event_sec"] / 60.0).where(ev["in_regulation"])
    ev = ev.drop(columns=["start_actual", "start_nominal"])

    ev["countable"] = ev["attributed"] & ev["in_play"] & ~ev["dq_r01_duplicate"]
    ev["open_play"] = ev["countable"] & ev["type_name"].isin(OPEN_PLAY_TYPES)
    return ev
