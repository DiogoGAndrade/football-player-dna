"""Run the Phase 0 data feasibility and integrity audit.

Reads data/raw/wyscout (see scripts/download_data.py) and writes small, aggregate-only
results to reports/phase0/. No player-level rows are written to the repository.

Usage:  python scripts/run_audit.py
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from fpdna.audit import checks
from fpdna.audit.minutes import events_outside_interval, period_lengths, reconstruct_minutes
from fpdna.data.load import (
    DOMESTIC_LEAGUES,
    load_all_events,
    load_mapping_csvs,
    load_matches,
    load_players,
    load_teams,
)
from fpdna.paths import raw_dir, reports_dir


def _jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list | tuple):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return None if np.isnan(obj) else float(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return obj


def main() -> None:
    t0 = time.time()
    out_dir = reports_dir() / "phase0"
    out_dir.mkdir(parents=True, exist_ok=True)

    print("loading ...")
    players, teams = load_players(), load_teams()
    mt = load_matches()
    matches, team_matches = mt["matches"], mt["team_matches"]
    appearances, subs = mt["appearances"], mt["substitutions"]
    events = load_all_events()
    event_map, tag_map = load_mapping_csvs()
    team_matches = team_matches.merge(matches[["match_id", "file_key"]], on="match_id",
                                      suffixes=("_drop", ""))
    team_matches = team_matches.drop(columns=[c for c in team_matches if c.endswith("_drop")])

    print("minutes ...")
    lengths = period_lengths(events)
    minutes = reconstruct_minutes(appearances, subs, lengths)
    outside = events_outside_interval(events, minutes, lengths)
    player_events = int(((events["player_id"] != 0)
                         & events["period"].isin(["1H", "2H", "E1", "E2"])).sum())
    ev_pm = events.loc[events["player_id"] != 0, ["match_id", "player_id"]].drop_duplicates()
    ev_pm = ev_pm.merge(minutes, on=["match_id", "player_id"], how="left")
    team_tot = minutes.groupby(["match_id", "team_id"]).agg(
        s=("minutes_actual", "sum"), T=("match_minutes_actual", "first"))
    lost = minutes[minutes["end_reason"] == "sent_off"].assign(
        lost=lambda d: d["match_minutes_actual"] - d["end_actual"]).groupby(
        ["match_id", "team_id"])["lost"].sum()
    team_tot = team_tot.join(lost).fillna({"lost": 0.0})
    gap = team_tot["s"] - (11 * team_tot["T"] - team_tot["lost"])

    ps = checks.player_season_minutes(minutes, appearances, players)
    counts = checks.counts_vs_paper(events, matches, appearances, team_matches)
    with_min = ps.groupby("file_key")["player_id"].nunique()
    counts["players_with_minutes"] = counts["competition"].map(with_min).astype(int)

    dom_mins = ps[ps["file_key"].isin(DOMESTIC_LEAGUES)]
    nominal_vs_actual = (dom_mins["minutes_actual"] / dom_mins["minutes_nominal"]).replace(
        np.inf, np.nan)

    results = {
        "provenance": json.loads((raw_dir() / "provenance.json").read_text(encoding="utf-8")),
        "counts_vs_paper": counts.to_dict("records"),
        "totals": {
            "matches": int(len(matches)),
            "events": int(len(events)),
            "teams": int(team_matches["team_id"].nunique()),
            "unique_players_listed_in_lineups_or_benches": int(
                len(set(appearances["player_id"]) - {0})),
            "unique_players_with_events": int(events.loc[events["player_id"] != 0, "player_id"]
                                              .nunique()),
            "unique_players_with_minutes": int(ps["player_id"].nunique()),
            "paper": checks.PAPER_TOTALS,
        },
        "event_integrity": checks.event_integrity(events, matches, team_matches, appearances,
                                                  players, teams),
        "mapping_coverage": checks.mapping_coverage(events, event_map, tag_map),
        "duel_attribution": checks.duel_attribution(events).to_dict("records"),
        "duel_player_0_share_by_subtype": checks.duel_attribution(events).attrs[
            "share_by_subtype"],
        "duel_pairing": checks.duel_pairing(events),
        "match_metadata": checks.match_metadata(matches, team_matches, appearances, subs,
                                                players),
        "substitution_timing": checks.substitution_timing(events, subs),
        "card_consistency": checks.card_consistency(events, appearances),
        "period_lengths_minutes": checks.period_length_summary(lengths),
        "minutes_reconstruction": {
            "player_match_rows": int(len(minutes)),
            "end_reason": minutes["end_reason"].value_counts().to_dict(),
            "player_events_in_play": player_events,
            "events_outside_on_pitch_interval_tol_2min": int(len(outside)),
            "share_events_outside": round(len(outside) / player_events, 6),
            "player_matches_with_events_outside": int(
                outside[["match_id", "player_id"]].drop_duplicates().shape[0]),
            "player_matches_with_events_but_zero_minutes": int(
                (ev_pm["minutes_actual"] == 0).sum()),
            "team_matches_minute_identity_gap_over_1_min": int((gap.abs() > 1).sum()),
            "team_matches": int(len(gap)),
            "domestic_actual_over_nominal_minutes_median": round(float(
                nominal_vs_actual.median()), 4),
        },
        "coordinate_conventions": checks.coordinate_conventions(events),
        "tag_coverage": checks.tag_coverage(events),
        "league_tagging_profile_per_match": checks.league_tagging_profile(events, matches)
        .to_dict("records"),
        "eligibility_domestic_outfield": checks.eligibility_table(ps).to_dict("records"),
        "mobility": checks.mobility(ps),
        "position_signal": checks.position_signal(events, minutes, players),
        "events_per_90_by_role_league": pd.concat([
            checks.events_per_90(events, minutes, players, basis="regulation"),
            checks.events_per_90(events, minutes, players, basis="actual"),
        ]).to_dict("records"),
        "stoppage_time_event_share": checks.stoppage_time_share(events).to_dict("records"),
        "runtime_seconds": None,
    }
    results["runtime_seconds"] = round(time.time() - t0, 1)
    path = out_dir / "audit_results.json"
    path.write_text(json.dumps(_jsonable(results), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {path} in {results['runtime_seconds']} s")


if __name__ == "__main__":
    main()
