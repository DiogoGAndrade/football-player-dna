"""Player x league x season profiles aggregated from the player-match table.

Only rows with ``include_default`` are aggregated (R10c conflicts are excluded and counted).
Eligibility uses the provisional reference of 900 regulation minutes per profile (T01, under
review); it is a flag, never a filter applied here.
"""

from __future__ import annotations

import pandas as pd

from fpdna.foundation.timebase import BASES, col

PROVISIONAL_MIN_MINUTES = 900.0  # T01, provisionally accepted as a reference
FLAG_IDS = ("R08", "R08t", "R09", "R10p", "R10c", "R11", "R12")


def profile_id(player_id: int, competition_id: int, season_id: int) -> str:
    return f"{int(player_id)}-{int(competition_id)}-{int(season_id)}"


def build_profiles(pm: pd.DataFrame) -> pd.DataFrame:
    keys = ["player_id", "league", "competition_id", "season_id"]
    used = pm[pm["include_default"]]
    played = used[used[col("minutes", "actual")] > 0]
    sums = [col(q, b) for q in ("minutes", "n_events", "n_open_play") for b in BASES]
    agg = used.groupby(keys)[sums].sum()
    agg["matches_played"] = played.groupby(keys)["match_id"].nunique()
    agg["starts"] = played[played["status"] == "starter"].groupby(keys)["match_id"].nunique()
    agg["team_ids"] = played.groupby(keys)["team_id"].agg(
        lambda s: ";".join(str(t) for t in sorted(set(s))))
    agg["n_teams"] = played.groupby(keys)["team_id"].nunique()
    for f in FLAG_IDS:
        has = pm["dq_flags"].str.split(",").map(lambda v, f=f: f in v)
        agg[f"n_player_matches_{f}"] = pm[has].groupby(keys)["match_id"].nunique()
    excl = pm[~pm["include_default"]].groupby(keys)
    agg[col("minutes_excluded_r10c", "actual")] = excl[col("minutes", "actual")].sum()
    agg[col("minutes_excluded_r10c", "regulation")] = excl[col("minutes", "regulation")].sum()
    agg = agg.reset_index()
    agg = agg[agg[col("minutes", "actual")] > 0].copy()
    fill = ["matches_played", "starts", "n_teams"] + [f"n_player_matches_{f}" for f in FLAG_IDS]
    agg[fill] = agg[fill].fillna(0).astype(int)
    for b in BASES:
        agg[col("minutes_excluded_r10c", b)] = agg[col("minutes_excluded_r10c", b)].fillna(0.0)
    agg["profile_id"] = [profile_id(p, c, s) for p, c, s in
                         zip(agg["player_id"], agg["competition_id"], agg["season_id"],
                             strict=True)]
    leagues = agg.groupby("player_id")["league"].nunique()
    agg["multi_league_player"] = agg["player_id"].map(leagues) > 1
    agg["multi_team"] = agg["n_teams"] > 1
    roles = pm.drop_duplicates("player_id").set_index("player_id")["role_code"]
    agg["role_code"] = agg["player_id"].map(roles)
    agg["eligible_provisional_900__regulation"] = (
        agg[col("minutes", "regulation")] >= PROVISIONAL_MIN_MINUTES)
    front = ["profile_id", "player_id", "league", "competition_id", "season_id", "role_code",
             "team_ids", "n_teams", "multi_team", "multi_league_player", "matches_played",
             "starts"]
    return agg[front + [c for c in agg.columns if c not in front]].reset_index(drop=True)
