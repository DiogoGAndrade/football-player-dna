"""Event indicators and per-player-match counts for every feature numerator and denominator.

Every aggregation (season profile, match halves, minute subsamples) is a sum of these counts, so
all analyses share exactly one definition. Counts exist on both time bases:
``<name>__regulation`` counts events in regulation time, ``<name>__actual`` all in-play events.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.foundation.timebase import BASES

OPEN_TYPES = ("Pass", "Duel", "Shot", "Others on the ball")
PITCH_X_M, PITCH_Y_M = 105.0, 68.0           # T20 (proposed)
FORWARD_DX = 10.0                            # T21 (proposed), pitch-percent units
LONG_PASS_M = 30.0                           # T21 (proposed)
PROGRESSIVE_FRACTION = 0.75                  # T21: end at most 75% of start distance to goal
PROGRESSIVE_MIN_X = 40.0                     # T21
FINAL_THIRD_X = 66.7
BOX_X = 100.0 - 16.5 / PITCH_X_M * 100.0     # 84.29
BOX_Y = (50.0 - 20.16 / PITCH_Y_M * 100.0, 50.0 + 20.16 / PITCH_Y_M * 100.0)  # 20.35, 79.65
GRIDS = {"6x4": (6, 4), "3x3": (3, 3)}       # T19 (proposed) and the alternative
SET_PIECE_WINDOWS = (0, 5, 10)               # R14 default and sensitivity, seconds

INTERCEPTION, ACCURATE, NOT_ACCURATE, KEY_PASS = 1401, 1801, 1802, 302
DUEL_LOST, DUEL_NEUTRAL, DUEL_WON = 701, 702, 703


TAGS_USED = (INTERCEPTION, ACCURATE, NOT_ACCURATE, KEY_PASS, DUEL_LOST, DUEL_NEUTRAL, DUEL_WON)


def add_tag_flags(ev: pd.DataFrame) -> pd.DataFrame:
    """Precompute one boolean column per tag used, so tag lists are scanned only once."""
    ev = ev.copy()
    for tag in TAGS_USED:
        ev[f"tag_{tag}"] = ev["tags"].map(lambda t, tag=tag: tag in t).astype(bool)
    return ev


def _has(ev: pd.DataFrame, tag: int) -> pd.Series:
    col = f"tag_{tag}"
    return ev[col] if col in ev.columns else ev["tags"].map(lambda t: tag in t)


def after_own_set_piece(ev: pd.DataFrame, seconds: float) -> pd.Series:
    """True for events within ``seconds`` after the same team's own set piece, same period."""
    if seconds <= 0:
        return pd.Series(False, index=ev.index)
    sp = ev[(ev["type_name"] == "Free Kick") & ev["countable"]][
        ["match_id", "period", "team_id", "event_sec"]].rename(columns={"event_sec": "sp_sec"})
    a = ev[["match_id", "period", "team_id", "event_sec"]].reset_index()
    a = a.sort_values("event_sec")
    j = pd.merge_asof(a, sp.sort_values("sp_sec"), left_on="event_sec", right_on="sp_sec",
                      by=["match_id", "period", "team_id"], direction="backward",
                      allow_exact_matches=False)
    gap = j["event_sec"] - j["sp_sec"]
    return pd.Series((gap <= seconds).to_numpy(), index=j["index"]).reindex(ev.index) \
        .fillna(False).astype(bool)


def indicators(ev: pd.DataFrame, set_piece_window: float = 0) -> pd.DataFrame:
    """Boolean indicator per event and feature component (spec revision 2)."""
    t, s = ev["type_name"], ev["subtype_clean"]
    prim = ev["countable_primary"]
    act = prim & t.isin(OPEN_TYPES)
    if set_piece_window:
        act = act & ~after_own_set_piece(ev, set_piece_window)
    x, y, ex, ey = (ev[c].astype(float) for c in ("x_clean", "y_clean", "end_x_clean",
                                                  "end_y_clean"))
    pas = act & (t == "Pass")
    cross = pas & (s == "Cross")
    nc_coord = pas & ~cross & x.notna() & y.notna() & ex.notna() & ey.notna()
    dist = np.hypot((ex - x) * PITCH_X_M / 100, (ey - y) * PITCH_Y_M / 100)
    d0 = np.hypot((100 - x) * PITCH_X_M / 100, (50 - y) * PITCH_Y_M / 100)
    d1 = np.hypot((100 - ex) * PITCH_X_M / 100, (50 - ey) * PITCH_Y_M / 100)
    duel = act & (t == "Duel")
    defensive = act & (s.isin(["Ground defending duel", "Ground loose ball duel", "Clearance"])
                       | _has(ev, INTERCEPTION))
    coord = act & x.notna() & y.notna()
    out = {
        # Family A: action mix (denominator: act)
        "act": act, "pass": pas, "take_on": act & (s == "Ground attacking duel"),
        "carry": act & (s == "Acceleration"), "shot": act & (t == "Shot"),
        "defensive": defensive, "aerial": act & (s == "Air duel"), "duel": duel,
        # Duel-free variants for the attribution sensitivity
        "act_no_duel": act & ~(t == "Duel"),
        "defensive_no_duel": defensive & ~(t == "Duel"),
        # Family B: passing style
        "nc_pass_coord": nc_coord,
        "forward": nc_coord & ((ex - x) >= FORWARD_DX),
        "long": nc_coord & (dist >= LONG_PASS_M),
        "progressive": nc_coord & (x >= PROGRESSIVE_MIN_X) & (d1 <= PROGRESSIVE_FRACTION * d0),
        "final_third_entry": nc_coord & (x < FINAL_THIRD_X) & (ex >= FINAL_THIRD_X),
        "high": pas & s.isin(["High pass", "Launch"]), "cross": cross,
        "smart": pas & (s == "Smart pass"), "head": pas & (s == "Head pass"),
        # Family C: location
        "act_coord": coord,
        "box": coord & (x >= BOX_X) & (y >= BOX_Y[0]) & (y <= BOX_Y[1]),
        "left": coord & (y < 50),
        # Family E: performance descriptors (never style)
        "pass_acc_num": pas & _has(ev, ACCURATE),
        "pass_acc_den": pas & (_has(ev, ACCURATE) | _has(ev, NOT_ACCURATE)),
        "duel_won": duel & _has(ev, DUEL_WON),
        "duel_outcome": duel & (_has(ev, DUEL_WON) | _has(ev, DUEL_LOST)
                                | _has(ev, DUEL_NEUTRAL)),
        "key_pass": pas & _has(ev, KEY_PASS),
        "shot_on_target": act & (t == "Shot") & _has(ev, ACCURATE),
        # Family F: set pieces (separate profile)
        "sp_corner": prim & (t == "Free Kick") & (s == "Corner"),
        "sp_free_kick": prim & (t == "Free Kick") & s.isin(["Free Kick", "Free kick cross",
                                                             "Free kick shot"]),
        "sp_throw_in": prim & (t == "Free Kick") & (s == "Throw in"),
        "sp_penalty": prim & (t == "Free Kick") & (s == "Penalty"),
        # Family G: discipline (on-pitch fouls only; off-pitch events are not countable_primary)
        "foul": prim & (t == "Foul"),
    }
    for name, (nx, ny) in GRIDS.items():
        ix = np.minimum((x / (100 / nx)).fillna(-1).astype(int), nx - 1)
        iy = np.minimum((y / (100 / ny)).fillna(-1).astype(int), ny - 1)
        for i in range(nx):
            for j in range(ny):
                out[f"grid{name}_{i}{j}"] = coord & (ix == i) & (iy == j)
    return pd.DataFrame(out, index=ev.index)


def player_match_counts(ev: pd.DataFrame, set_piece_window: float = 0,
                        ind: pd.DataFrame | None = None) -> pd.DataFrame:
    """Sum every indicator per (match, player), separately for each basis.

    ``ind`` may be passed when the caller already computed ``indicators(ev, window)`` (for
    example to reconcile the counts against it without recomputing).
    """
    if ind is None:
        ind = indicators(ev, set_piece_window)
    # Column-by-column bincount: identical to a groupby sum, without materialising a
    # (events x indicators) integer matrix (about 1.4 GB on the full data).
    pairs = pd.MultiIndex.from_arrays([ev["match_id"].to_numpy(), ev["player_id"].to_numpy()],
                                      names=["match_id", "player_id"])
    codes, uniques = pd.factorize(pairs)
    reg = ev["in_regulation"].to_numpy(bool)
    out = {}
    for name in ind.columns:
        v = ind[name].to_numpy(bool)
        out[f"{name}__regulation"] = np.bincount(codes, weights=v & reg,
                                                 minlength=len(uniques))
        out[f"{name}__actual"] = np.bincount(codes, weights=v, minlength=len(uniques))
    # factorize() drops the level names of a MultiIndex, so rebuild the keys explicitly.
    keys = pd.DataFrame({"match_id": uniques.get_level_values(0).to_numpy(np.int64),
                         "player_id": uniques.get_level_values(1).to_numpy(np.int64)})
    order = [f"{n}__{b}" for b in BASES for n in ind.columns]
    counts = pd.DataFrame({k: out[k] for k in order}).astype(np.int32)
    # One row per (match, player) present in the events, as a groupby over all events gives.
    return pd.concat([keys, counts], axis=1)


def location_descriptors(ev: pd.DataFrame, pm: pd.DataFrame, min_minutes: float,
                         min_actions: int, ind: pd.DataFrame | None = None) -> pd.DataFrame:
    """Per qualifying player-match: median x and y, team-relative depth D and lateral offset C.

    Qualification (T03, proposed): at least ``min_minutes`` regulation minutes (lower bound)
    and ``min_actions`` open-play actions with coordinates. Outfield players only.
    """
    if ind is None:
        ind = indicators(ev)
    c = ev[ind["act_coord"]]
    g = c.groupby(["match_id", "team_id", "player_id"])
    d = pd.DataFrame({"n": g.size(), "mx": g["x_clean"].median(), "my": g["y_clean"].median()}) \
        .reset_index()
    d = d.merge(pm[["match_id", "player_id", "minutes_lo__regulation", "role_code"]],
                on=["match_id", "player_id"])
    d = d[(d["role_code"] != "GK") & (d["minutes_lo__regulation"] >= min_minutes)
          & (d["n"] >= min_actions)].copy()
    d["team_median_x"] = d.groupby(["match_id", "team_id"])["mx"].transform("median")
    d["D"] = d["mx"] - d["team_median_x"]
    d["C"] = (d["my"] - 50).abs()
    return d[["match_id", "team_id", "player_id", "D", "C"]]
