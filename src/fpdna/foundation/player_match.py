"""Player-match table with consistent windows on both time bases.

Windows start from the recorded line-ups, substitutions and red cards (``*_recorded``), then
rules R08, R09 and R10 adjust them explicitly (``*_effective``) and leave a flag. Event counts
on each basis use the effective window of that same basis, so every counted event lies inside
the exposure it is divided by. Events themselves are never moved, removed or reassigned.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from fpdna.audit.minutes import (
    CLOCK_START,
    NOMINAL_LENGTH,
    MatchClock,
    reconstruct_minutes,
)
from fpdna.foundation.timebase import col

DEFAULT_TOLERANCE = 2.0  # minutes (T04, approved for Phase 1.1)


def _event_extents(ev: pd.DataFrame) -> pd.DataFrame:
    """First and last countable event per player-match on both axes, plus first-event clock."""
    c = ev[ev["countable"]]
    g = c.groupby(["match_id", "player_id"])
    ext = g.agg(first_actual=("t_actual", "min"), last_actual=("t_actual", "max"),
                n_events_total=("event_id", "size"))
    reg = c[c["in_regulation"]].groupby(["match_id", "player_id"])["t_nominal"].agg(
        first_nominal="min", last_nominal="max")
    first = c.sort_values("t_actual").groupby(["match_id", "player_id"]).first()[
        ["period", "event_sec"]].rename(columns={"period": "first_period",
                                                 "event_sec": "first_sec"})
    out = ext.join(reg).join(first).reset_index()
    out["first_clock"] = out["first_period"].map(CLOCK_START) + out["first_sec"] / 60.0
    return out


def build_player_match(events_clean: pd.DataFrame, appearances: pd.DataFrame,
                       substitutions: pd.DataFrame, lengths: pd.DataFrame,
                       matches: pd.DataFrame, team_matches: pd.DataFrame,
                       players: pd.DataFrame,
                       tolerance: float = DEFAULT_TOLERANCE, apply_r08: bool = True,
                       apply_r09: bool = True) -> pd.DataFrame:
    """Build the player-match table.

    ``tolerance``, ``apply_r08`` and ``apply_r09`` exist so the impact of each rule can be
    measured against alternatives; the defaults are the documented Phase 1.1 treatment.
    """
    rec = reconstruct_minutes(appearances, substitutions, lengths)
    pm = rec.rename(columns={
        "start_actual": "start_recorded__actual", "end_actual": "end_recorded__actual",
        "start_nominal": "start_recorded__regulation", "end_nominal": "end_recorded__regulation",
        "minutes_actual": "minutes_recorded__actual",
        "minutes_nominal": "minutes_recorded__regulation",
        "match_minutes_actual": "match_minutes__actual",
        "match_minutes_nominal": "match_minutes__regulation",
    })
    ext = _event_extents(events_clean)
    pm = pm.merge(ext, on=["match_id", "player_id"], how="left")
    pm["n_events_total"] = pm["n_events_total"].fillna(0).astype(int)
    for b in ("actual", "regulation"):
        pm[col("start_effective", b)] = pm[col("start_recorded", b)]
        pm[col("end_effective", b)] = pm[col("end_recorded", b)]
    pm["start_source"] = np.where(pm["status"] == "starter", "kickoff",
                                  np.where(pm["sub_in_minute"].notna(), "substitution_record",
                                           "not_used"))
    flags: dict[int, list[str]] = {i: [] for i in pm.index}

    clocks = {mid: MatchClock(row.to_dict()) for mid, row in lengths.iterrows()}
    orphan = (pm["status"] == "bench") & pm["sub_in_minute"].isna() & (pm["n_events_total"] > 0)

    # R09: pair playerIn = 0 substitutions with unrecorded substitutes of the same team.
    zero = substitutions[substitutions["player_in"] == 0]
    if not apply_r09:
        zero = zero.iloc[0:0]
    paired: set[int] = set()
    for (mid, tid), subs in zero.groupby(["match_id", "team_id"]):
        cands = pm[orphan & (pm["match_id"] == mid) & (pm["team_id"] == tid)].sort_values(
            "first_clock")
        mins = sorted(subs["minute"].tolist())
        if len(cands) != len(mins):
            continue
        if not all(m <= fc + tolerance for m, fc in zip(mins, cands["first_clock"],
                                                        strict=True)):
            continue
        clock = clocks[mid]
        for (idx, _), m in zip(cands.iterrows(), mins, strict=True):
            a, n = clock.elapsed(m)
            pm.loc[idx, col("start_effective", "actual")] = a
            pm.loc[idx, col("start_effective", "regulation")] = n
            pm.loc[idx, col("end_effective", "actual")] = clock.total_actual
            pm.loc[idx, col("end_effective", "regulation")] = clock.total_nominal
            pm.loc[idx, "start_source"] = "r09_paired_record"
            pm.loc[idx, "end_reason"] = "full_time"
            flags[idx].append("R09")
            paired.add(idx)

    # R08: remaining unrecorded substitutes start at their first event, floored to the minute.
    r08_team: set[tuple[int, int]] = set()
    for idx in pm.index[orphan & ~pm.index.isin(paired) & apply_r08]:
        row = pm.loc[idx]
        clock = clocks[row["match_id"]]
        p = row["first_period"]
        minute_in = math.floor(row["first_sec"] / 60.0)
        a = clock.start_actual[p] + minute_in
        n = clock.start_nominal[p] + min(minute_in, NOMINAL_LENGTH[p])
        pm.loc[idx, col("start_effective", "actual")] = a
        pm.loc[idx, col("start_effective", "regulation")] = n
        end_a, end_n = clock.total_actual, clock.total_nominal
        red = row["red_card_minute"]
        if red is not None and not pd.isna(red):
            ra, rn = clock.elapsed(red)
            if ra > a:
                end_a, end_n = ra, rn
        pm.loc[idx, col("end_effective", "actual")] = end_a
        pm.loc[idx, col("end_effective", "regulation")] = end_n
        pm.loc[idx, "start_source"] = "r08_first_event"
        pm.loc[idx, "end_reason"] = "full_time" if end_a == clock.total_actual else "sent_off"
        flags[idx].append("R08")
        r08_team.add((row["match_id"], row["team_id"]))

    # R10: events outside the (possibly R08/R09-adjusted) actual window.
    s_a, e_a = col("start_effective", "actual"), col("end_effective", "actual")
    c = events_clean.loc[events_clean["countable"], ["match_id", "player_id", "t_actual"]]
    j = c.merge(pm[["match_id", "player_id", s_a, e_a]], on=["match_id", "player_id"])
    j = j[~j["t_actual"].between(j[s_a], j[e_a])]
    n_out = j.groupby(["match_id", "player_id"]).size().rename(
        col("n_events_outside_before_r10", "actual"))
    pm = pm.join(n_out, on=["match_id", "player_id"])
    pm[n_out.name] = pm[n_out.name].fillna(0).astype(int)
    has_ev = pm["n_events_total"] > 0
    before = (pm[s_a] - pm["first_actual"]).where(has_ev, 0.0).clip(lower=0)
    after = (pm["last_actual"] - pm[e_a]).where(has_ev, 0.0).clip(lower=0)
    dist = pd.concat([before, after], axis=1).max(axis=1).fillna(0.0)
    pm["max_minutes_outside_window"] = dist
    pm["minutes_outside_before_start"] = before.fillna(0.0)
    pm["minutes_outside_after_end"] = after.fillna(0.0)
    precision = (dist > 0) & (dist <= tolerance)
    conflict = dist > tolerance
    # Sensitivity columns: windows extended to cover all events (used for R10c variant).
    s_n, e_n = col("start_effective", "regulation"), col("end_effective", "regulation")
    ext_s_a = np.fmin(pm[s_a], pm["first_actual"].where(has_ev, pm[s_a]))
    ext_e_a = np.fmax(pm[e_a], pm["last_actual"].where(has_ev, pm[e_a]))
    ext_s_n = np.fmin(pm[s_n], pm["first_nominal"].fillna(pm[s_n]))
    ext_e_n = np.fmax(pm[e_n], pm["last_nominal"].fillna(pm[e_n]))
    pm.loc[precision, s_a], pm.loc[precision, e_a] = ext_s_a[precision], ext_e_a[precision]
    pm.loc[precision, s_n], pm.loc[precision, e_n] = ext_s_n[precision], ext_e_n[precision]
    for idx in pm.index[precision]:
        flags[idx].append("R10p")
    for idx in pm.index[conflict]:
        flags[idx].append("R10c")
    pm[col("minutes_r10c_extended", "actual")] = (ext_e_a - ext_s_a).where(conflict)
    pm[col("minutes_r10c_extended", "regulation")] = (ext_e_n - ext_s_n).where(conflict)

    # Team- and match-level flags.
    short = set(lengths.index[lengths["1H"] < 44])
    for idx, (mid, tid) in zip(pm.index, zip(pm["match_id"], pm["team_id"], strict=True),
                               strict=True):
        if (mid, tid) in r08_team and "R08" not in flags[idx]:
            flags[idx].append("R08t")
        if mid in short:
            flags[idx].append("R11")
    known = set(players["player_id"])
    for idx in pm.index[~pm["player_id"].isin(known)]:
        flags[idx].append("R12")

    for b in ("actual", "regulation"):
        pm[col("minutes", b)] = (pm[col("end_effective", b)] - pm[col("start_effective", b)]) \
            .clip(lower=0)
    pm["dq_flags"] = [",".join(flags[i]) for i in pm.index]
    pm["include_default"] = ~conflict

    pm = _add_counts(pm, events_clean)
    meta = matches[["match_id", "file_key", "competition_id", "season_id"]].rename(
        columns={"file_key": "league"})
    pm = pm.merge(meta, on="match_id", how="left")
    side = team_matches[["match_id", "team_id", "side"]]
    opp = side.rename(columns={"team_id": "opponent_id", "side": "_s"})
    pm = pm.merge(side, on=["match_id", "team_id"], how="left")
    pm = pm.merge(opp, on="match_id", how="left")
    pm = pm[pm["opponent_id"] != pm["team_id"]].drop(columns="_s")
    pm = pm.merge(players[["player_id", "role_code"]], on="player_id", how="left")
    return pm.reset_index(drop=True)


def _add_counts(pm: pd.DataFrame, ev: pd.DataFrame) -> pd.DataFrame:
    """Counts per basis inside the effective window of the same basis."""
    c = ev[ev["countable"]][["match_id", "player_id", "t_actual", "t_nominal", "in_regulation",
                             "open_play"]]
    w = pm[["match_id", "player_id", col("start_effective", "actual"),
            col("end_effective", "actual"), col("start_effective", "regulation"),
            col("end_effective", "regulation")]]
    j = c.merge(w, on=["match_id", "player_id"], how="inner")
    in_a = j["t_actual"].between(j[col("start_effective", "actual")],
                                 j[col("end_effective", "actual")])
    in_r = j["in_regulation"] & j["t_nominal"].between(
        j[col("start_effective", "regulation")], j[col("end_effective", "regulation")])
    j = j.assign(ev_a=in_a, ev_r=in_r, op_a=in_a & j["open_play"], op_r=in_r & j["open_play"],
                 out_a=~in_a, out_r=j["in_regulation"] & ~in_r)
    agg = j.groupby(["match_id", "player_id"])[["ev_a", "ev_r", "op_a", "op_r", "out_a",
                                                "out_r"]].sum()
    agg.columns = [col("n_events", "actual"), col("n_events", "regulation"),
                   col("n_open_play", "actual"), col("n_open_play", "regulation"),
                   col("n_events_outside_window", "actual"),
                   col("n_events_outside_window", "regulation")]
    pm = pm.merge(agg.reset_index(), on=["match_id", "player_id"], how="left")
    for cname in agg.columns:
        pm[cname] = pm[cname].fillna(0).astype(int)
    return pm
