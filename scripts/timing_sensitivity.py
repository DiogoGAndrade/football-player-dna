"""Sensitivity of exposure bounds to the substitution and red-card time half-widths.

The half-widths are provisional modelling assumptions (docs/research_log.md, 2026-11-11), not
measured recording errors. Compares substitution half-widths 1, 2, 3, 5 minutes and red-card
half-widths 1, 2, 3 minutes, and reports the separate timing evidence for each.

Usage:  python scripts/timing_sensitivity.py
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from fpdna.audit.minutes import CLOCK_START, period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.foundation.events import clean_events
from fpdna.foundation.exposure import (
    classify_unrecorded,
    exposure_bounds,
    flag_suspect_events,
    primary_counts,
    profile_bounds,
)
from fpdna.foundation.player_match import build_player_match
from fpdna.paths import reports_dir

GRID = [(1, 2), (2, 2), (3, 2), (5, 2), (2, 1), (2, 3)]
BASELINE = (2, 2)


def _q(s, qs=(.01, .05, .5, .95, .99)):
    return [round(float(v), 3) for v in pd.Series(s).dropna().quantile(list(qs))]


def timing_evidence(ev: pd.DataFrame, apps: pd.DataFrame, subs: pd.DataFrame) -> dict:
    e = ev[(ev["player_id"] != 0) & ev["period"].isin(["1H", "2H"])]
    clock = e["period"].map(CLOCK_START) + e["event_sec"] / 60
    e = e.assign(clock=clock)
    g = e.groupby(["match_id", "player_id"])["clock"].agg(["min", "max"])
    s = subs[subs["player_in"] != 0]
    s = s.join(g.rename(columns={"min": "in_first"})["in_first"], on=["match_id", "player_in"])
    s = s.join(g.rename(columns={"max": "out_last"})["out_last"], on=["match_id", "player_out"])
    s = s[s["minute"] != 46]  # half-time changes
    red = apps[apps["red_cards"] > 0][["match_id", "player_id", "red_cards"]]
    card = e[e["tags"].map(lambda t: 1701 in t or 1703 in t)].groupby(
        ["match_id", "player_id"])["clock"].min().rename("card_event")
    red = red.join(card, on=["match_id", "player_id"])
    d_card = red["card_event"] - red["red_cards"]
    return {
        "substitution": {
            "n": int(len(s)),
            "incoming_first_event_minus_minute_quantiles": _q(s["in_first"] - s["minute"]),
            "minute_minus_replaced_last_event_quantiles": _q(s["minute"] - s["out_last"]),
        },
        "red_card": {
            "n": int(len(red)), "with_card_tagged_foul": int(red["card_event"].notna().sum()),
            "card_foul_minus_recorded_minute_quantiles": _q(d_card),
            "share_within_1_min": round(float((d_card.abs() <= 1).mean()), 4),
            "share_within_2_min": round(float((d_card.abs() <= 2).mean()), 4),
            "share_within_3_min": round(float((d_card.abs() <= 3).mean()), 4),
        },
    }


def main() -> None:
    events = load_all_events(DOMESTIC_LEAGUES)
    mt = load_matches()
    players = load_players()
    m = mt["matches"][mt["matches"]["file_key"].isin(DOMESTIC_LEAGUES)]
    ids = set(m["match_id"])
    apps = mt["appearances"][mt["appearances"]["match_id"].isin(ids)]
    subs = mt["substitutions"][mt["substitutions"]["match_id"].isin(ids)]
    tms = mt["team_matches"][mt["team_matches"]["match_id"].isin(ids)]
    lengths = period_lengths(events)
    ev = clean_events(events, lengths)
    pm = build_player_match(ev, apps, subs, lengths, m, tms, players)
    cls = classify_unrecorded(pm, subs, ev)
    ev = flag_suspect_events(ev, cls)
    roles = pm.drop_duplicates("player_id").set_index("player_id")["role_code"]

    rows, rates = [], {}
    for sub_t, red_t in GRID:
        p = primary_counts(exposure_bounds(pm, ev, subs, lengths, cls, sub_t, red_t), ev)
        pb = profile_bounds(p)
        pb = pb[(pb["player_id"].map(roles) != "GK") & (pb["minutes_hi__actual"] > 0)]
        key = pb.set_index(["player_id", "league"])
        g = p.groupby(["match_id", "team_id"])
        T = g["match_minutes__actual"].first()
        s = key["eligibility_900__regulation"]
        mid = (key["rate_minutes_lo__regulation"] + key["rate_minutes_hi__regulation"]) / 2
        rates[(sub_t, red_t)] = (key["n_open_play_primary__regulation"] / mid * 90, s)
        conflict = p["exposure_class"] == "record_event_conflict"
        rows.append({
            "sub_halfwidth": sub_t, "red_halfwidth": red_t,
            "record_event_conflicts": int(conflict.sum()),
            "conflicts_involving_red_cards": int((conflict & p["red_card_minute"].notna())
                                                 .sum()),
            "team_matches_sum_lo_above_11T": int((g["minutes_lo__actual"].sum()
                                                  > 11 * T + 1e-6).sum()),
            "off_pitch_players_max_upper_minutes": float(
                p.loc[p["unrecorded_class"] == "off_pitch_disciplinary", "minutes_hi__actual"]
                .max()),
            "outfield_profiles_with_minutes": int(len(key)),
            **{f"status_900_{k}": int(v) for k, v in s.value_counts().items()},
        })
    base_rate, base_status = rates[BASELINE]
    eligible = base_status.index[base_status == "certainly_eligible"]
    for row, (sub_t, red_t) in zip(rows, GRID, strict=True):
        rate, _ = rates[(sub_t, red_t)]
        rel = ((rate - base_rate).abs() / base_rate).reindex(eligible)
        row["eligible_open_play_p90_midpoint_rel_change_median"] = round(float(rel.median()),
                                                                         5)
        row["eligible_open_play_p90_midpoint_rel_change_max"] = round(float(rel.max()), 5)

    out = {"note": "Half-widths are provisional modelling assumptions, not measured errors.",
           "baseline": list(BASELINE), "grid": rows,
           "timing_evidence": timing_evidence(events, apps, subs)}
    path = reports_dir() / "phase1_2b" / "timing_sensitivity.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(pd.DataFrame(rows).to_string())
    print(json.dumps(out["timing_evidence"], indent=1))


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
