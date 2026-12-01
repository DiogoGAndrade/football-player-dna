"""Descriptive match context for Phase 1.2a: team possession estimates and league coverage.

Nothing here adjusts any player value. The estimates exist so their behaviour can be compared
before any adjustment is considered (Phase 1.2b or later).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.audit.minutes import NOMINAL_LENGTH, PLAY_PERIODS
from fpdna.foundation.timebase import BASES

NOT_ON_BALL = ("Interruption", "Foul", "Offside")


def _events_for_basis(ev: pd.DataFrame, basis: str) -> pd.DataFrame:
    """In-play, de-duplicated events on a basis. Includes unattributed events: possession is a
    team quantity, and every event keeps its team id."""
    e = ev[ev["in_play"] & ~ev["dq_r01_duplicate"]]
    return e[e["in_regulation"]] if basis == "regulation" else e


def possession_estimates(ev: pd.DataFrame) -> pd.DataFrame:
    """Two candidate possession shares per team-match and basis.

    * ``pass_share``: the team's passes / all passes in the match.
    * ``on_ball_share``: the team's on-ball events (every type except interruptions, fouls and
      offsides) / all such events.
    """
    out = []
    for b in BASES:
        e = _events_for_basis(ev, b)
        passes = e[e["type_name"] == "Pass"].groupby(["match_id", "team_id"]).size()
        onball = e[~e["type_name"].isin(NOT_ON_BALL)].groupby(["match_id", "team_id"]).size()
        df = pd.DataFrame({"passes": passes, "on_ball": onball}).fillna(0)
        tot = df.groupby(level="match_id").transform("sum")
        df[f"pass_share__{b}"] = df["passes"] / tot["passes"]
        df[f"on_ball_share__{b}"] = df["on_ball"] / tot["on_ball"]
        out.append(df[[f"pass_share__{b}", f"on_ball_share__{b}"]])
    res = pd.concat(out, axis=1).reset_index()
    league = ev[["match_id", "file_key"]].drop_duplicates().rename(columns={"file_key": "league"})
    return res.merge(league, on="match_id", how="left")


def compare_possession(pos: pd.DataFrame, sides: pd.DataFrame) -> dict:
    p = pos.merge(sides[["match_id", "team_id", "side"]], on=["match_id", "team_id"], how="left")
    out: dict = {"team_matches": int(len(p))}
    for b in BASES:
        a, o = p[f"pass_share__{b}"], p[f"on_ball_share__{b}"]
        diff = a - o
        out[b] = {
            "pearson_pass_vs_on_ball": round(float(a.corr(o)), 4),
            "spearman_pass_vs_on_ball": round(float(a.rank().corr(o.rank())), 4),
            "mean_abs_difference": round(float(diff.abs().mean()), 4),
            "p95_abs_difference": round(float(diff.abs().quantile(.95)), 4),
            "pass_share_sd": round(float(a.std()), 4),
            "on_ball_share_sd": round(float(o.std()), 4),
            "pass_share_range": [round(float(a.min()), 3), round(float(a.max()), 3)],
            "on_ball_share_range": [round(float(o.min()), 3), round(float(o.max()), 3)],
            "home_mean": {"pass_share": round(float(a[p["side"] == "home"].mean()), 4),
                          "on_ball_share": round(float(o[p["side"] == "home"].mean()), 4)},
        }
    out["regulation_vs_actual_pearson"] = {
        k: round(float(p[f"{k}__regulation"].corr(p[f"{k}__actual"])), 5)
        for k in ("pass_share", "on_ball_share")}
    # Team-season stability: how much of the team-match variance is between teams.
    for k in ("pass_share", "on_ball_share"):
        col = f"{k}__regulation"
        team_mean = p.groupby("team_id")[col].transform("mean")
        out[f"{k}_share_of_variance_between_teams"] = round(float(
            team_mean.var() / p[col].var()), 4)
    out["by_league_pass_share_sd"] = p.groupby("league")["pass_share__regulation"].std() \
        .round(4).to_dict()
    return out


def league_coverage(ev: pd.DataFrame, lengths: pd.DataFrame) -> dict:
    """Event-type mix and stoppage time by league (descriptive)."""
    out: dict = {}
    e = ev[ev["in_play"] & ~ev["dq_r01_duplicate"]]
    matches = e.groupby("file_key")["match_id"].nunique()
    reg = e[e["in_regulation"]]
    per_match = reg.groupby(["file_key", "type_name"]).size().unstack(fill_value=0) \
        .div(matches, axis=0)
    out["regulation_events_per_match_by_type"] = per_match.round(1).to_dict("index")
    out["regulation_type_shares"] = per_match.div(per_match.sum(axis=1), axis=0).round(4) \
        .to_dict("index")
    unat = e.assign(u=~e["attributed"]).groupby(["file_key", "type_name"])["u"].mean() \
        .unstack().round(4)
    out["unattributed_share_by_type"] = unat[["Duel", "Free Kick", "Pass"]].to_dict("index")
    lg = e[["match_id", "file_key"]].drop_duplicates().set_index("match_id")["file_key"]
    L = lengths.loc[lengths.index.isin(lg.index), list(PLAY_PERIODS)]
    stoppage = pd.DataFrame({p: (L[p] - NOMINAL_LENGTH[p]).clip(lower=0)
                             for p in ("1H", "2H")})
    stoppage["league"] = lg.reindex(stoppage.index)
    s = stoppage.groupby("league")
    out["stoppage_minutes_per_match"] = {
        k: {"1H_mean": round(float(g["1H"].mean()), 2), "2H_mean": round(float(g["2H"].mean()), 2),
            "total_mean": round(float((g["1H"] + g["2H"]).mean()), 2),
            "total_p90": round(float((g["1H"] + g["2H"]).quantile(.9)), 2)}
        for k, g in s}
    att = e[e["attributed"]]
    out["share_of_attributed_events_in_stoppage"] = (~att["in_regulation"]).groupby(
        att["file_key"]).mean().round(4).to_dict()
    for c in ("dq_r04a_end", "dq_r04b_end"):
        out[f"{c}_share"] = e.groupby("file_key")[c].mean().round(4).to_dict()
    return out


def check_shares_sum_to_one(pos: pd.DataFrame) -> float:
    """Largest deviation from 1 of the two teams' shares in any match (should be ~0)."""
    dev = 0.0
    for b in BASES:
        for k in ("pass_share", "on_ball_share"):
            s = pos.groupby("match_id")[f"{k}__{b}"].sum()
            dev = max(dev, float(np.abs(s - 1).max()))
    return dev
