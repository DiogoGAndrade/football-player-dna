"""Aggregate quality, rule-impact, tolerance and time-basis reports for Phase 1.1.

Every function returns aggregates only; nothing here emits player-level rows.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.foundation.profiles import PROVISIONAL_MIN_MINUTES
from fpdna.foundation.timebase import BASES, col, per90

EVENT_FLAGS = ("dq_r01_duplicate", "dq_r02_out_of_range", "dq_r03_single_position",
               "dq_r04a_start", "dq_r04a_end", "dq_r04b_start", "dq_r04b_end",
               "dq_r05_offside_subtype", "dq_r06_shootout", "dq_r07_unattributed")


def schema(df: pd.DataFrame) -> list[dict]:
    """Column, dtype, missing count and share."""
    n = len(df)
    out = []
    for c in df.columns:
        miss = int(df[c].isna().sum())
        out.append({"column": c, "dtype": str(df[c].dtype), "missing": miss,
                    "missing_share": round(miss / n, 6) if n else None})
    return out


def uniqueness(events_clean, pm, profiles) -> dict:
    return {
        "events_clean.event_id_unique": bool(events_clean["event_id"].is_unique),
        "player_match.(match_id,player_id)_unique": not pm.duplicated(
            ["match_id", "player_id"]).any(),
        "player_match.(match_id,team_id,player_id)_unique": not pm.duplicated(
            ["match_id", "team_id", "player_id"]).any(),
        "profiles.profile_id_unique": bool(profiles["profile_id"].is_unique),
        "profiles.(player_id,league,season_id)_unique": not profiles.duplicated(
            ["player_id", "league", "season_id"]).any(),
    }


def event_rule_impact(ev: pd.DataFrame) -> list[dict]:
    rows = []
    for f in EVENT_FLAGS:
        m = ev[f]
        rows.append({
            "rule_flag": f, "events": int(m.sum()),
            "attributed_events": int((m & ev["attributed"]).sum()),
            "matches": int(ev.loc[m, "match_id"].nunique()),
            "players": int(ev.loc[m & ev["attributed"], "player_id"].nunique()),
        })
    return rows


def r04b_breakdown(ev: pd.DataFrame) -> list[dict]:
    """R04b cases by event type, with the opposite-corner pairs as a baseline.

    Genuine positions at a pitch corner should be as common at (0,100)/(100,0) as at
    (0,0)/(100,100). A large excess at the latter pair marks placeholders.
    """
    rows = []
    for which, (a, b), flag in (("start", ("x", "y"), "dq_r04b_start"),
                                ("end", ("end_x", "end_y"), "dq_r04b_end")):
        opp = (((ev[a] == 0) & (ev[b] == 100)) | ((ev[a] == 100) & (ev[b] == 0))).fillna(False)
        sub = ev["subtype_clean"].fillna(ev["type_name"])
        g = pd.DataFrame({"type": ev["type_name"], "subtype": sub, "flag": ev[flag],
                          "opposite_corner": opp})
        t = g.groupby(["type", "subtype"])[["flag", "opposite_corner"]].sum()
        t = t[t["flag"] > 0].sort_values("flag", ascending=False)
        for (ty, st), r in t.iterrows():
            rows.append({"coordinate": which, "type": ty, "subtype": st,
                         "flagged_00_or_100100": int(r["flag"]),
                         "baseline_0100_or_1000": int(r["opposite_corner"])})
    return rows


def _flag_mask(pm: pd.DataFrame, flag: str) -> pd.Series:
    return pm["dq_flags"].str.split(",").map(lambda v: flag in v)


def player_match_rule_impact(pm: pd.DataFrame) -> list[dict]:
    rows = []
    for f in ("R08", "R08t", "R09", "R10p", "R10c", "R11", "R12"):
        m = _flag_mask(pm, f)
        d = {b: (pm.loc[m, col("minutes", b)] - pm.loc[m, col("minutes_recorded", b)])
             for b in BASES}
        rows.append({
            "rule": f, "player_matches": int(m.sum()),
            "players": int(pm.loc[m, "player_id"].nunique()),
            "matches": int(pm.loc[m, "match_id"].nunique()),
            "team_matches": int(pm.loc[m, ["match_id", "team_id"]].drop_duplicates().shape[0]),
            "events_of_flagged_player_matches": int(pm.loc[m, "n_events_total"].sum()),
            "minutes_added__actual": round(float(d["actual"].sum()), 2),
            "minutes_added__regulation": round(float(d["regulation"].sum()), 2),
            "max_minutes_added__actual": round(float(d["actual"].max()), 2) if m.any() else 0.0,
        })
    return rows


def r10_classification(pm: pd.DataFrame, tolerance: float) -> dict:
    """Separate minute-precision cases from genuine conflicts, with their causes."""
    d = pm["max_minutes_outside_window"]
    has = d > 0
    sub = pm[has]
    side_before = sub["minutes_outside_before_start"] > 0
    side_after = sub["minutes_outside_after_end"] > 0
    cause = np.select(
        [side_before & side_after,
         sub["start_source"].isin(["r08_first_event", "r09_paired_record"]),
         side_before & (sub["status"] == "bench"),
         side_after & (sub["end_reason"] == "subbed_off"),
         side_after & (sub["end_reason"] == "sent_off")],
        ["both_sides", "after_r08_r09", "substitute_before_recorded_entry",
         "replaced_player_after_recorded_exit", "after_red_card_minute"], default="other")
    sub = sub.assign(cause=cause, beyond=sub["max_minutes_outside_window"] > tolerance)
    tab = sub.groupby(["beyond", "cause"]).agg(
        player_matches=("match_id", "size"),
        events_outside=(col("n_events_outside_before_r10", "actual"), "sum"),
        median_minutes_outside=("max_minutes_outside_window", "median"),
        max_minutes_outside=("max_minutes_outside_window", "max")).round(2).reset_index()
    tab["interpretation"] = np.where(tab["beyond"], "genuine_conflict_or_record_error",
                                     "minute_level_recording_precision")
    bins = [0, 0.5, 1, 2, 3, 5, 10, 30, 200]
    hist = pd.cut(sub["max_minutes_outside_window"], bins).value_counts().sort_index()
    return {"tolerance_minutes": tolerance,
            "by_cause": tab.to_dict("records"),
            "distance_histogram_minutes": {str(k): int(v) for k, v in hist.items()}}


def team_minutes_identity(pm: pd.DataFrame) -> dict:
    """Sum of team minutes against 11 x match length minus time lost to red cards."""
    out = {}
    for b in BASES:
        g = pm.groupby(["match_id", "team_id"])
        s = g[col("minutes", b)].sum()
        t = g[col("match_minutes", b)].first()
        sent = pm[pm["end_reason"] == "sent_off"]
        lost = (sent[col("match_minutes", b)] - sent[col("end_effective", b)]).groupby(
            [sent["match_id"], sent["team_id"]]).sum()
        gap = (s - (11 * t - lost.reindex(s.index).fillna(0.0)))
        flagged = pm.groupby(["match_id", "team_id"])["dq_flags"].agg(
            lambda v: bool(set(",".join(v).split(",")) & {"R08", "R08t", "R09", "R10p",
                                                          "R10c"}))
        out[b] = {
            "team_matches": int(len(gap)),
            "exact_within_0.01_min": int((gap.abs() <= 0.01).sum()),
            "gap_over_1_min": int((gap.abs() > 1).sum()),
            "gap_over_1_min_without_any_timing_flag": int(((gap.abs() > 1) & ~flagged).sum()),
            "gap_over_0.01_min_without_any_timing_flag": int(
                ((gap.abs() > 0.01) & ~flagged).sum()),
            "team_matches_with_timing_flag": int(flagged.sum()),
            "gap_quantiles": [round(float(q), 2) for q in gap.quantile([0, .01, .5, .99, 1])],
        }
    return out


def count_coverage(ev: pd.DataFrame, pm: pd.DataFrame) -> dict:
    """Share of countable events that land in some player's window, per basis."""
    c = ev["countable"]
    inc = pm["include_default"]
    return {
        "countable_events": int(c.sum()),
        "countable_regulation_events": int((c & ev["in_regulation"]).sum()),
        "counted__actual_all_rows": int(pm[col("n_events", "actual")].sum()),
        "counted__regulation_all_rows": int(pm[col("n_events", "regulation")].sum()),
        "counted__actual_default_rows": int(pm.loc[inc, col("n_events", "actual")].sum()),
        "counted__regulation_default_rows": int(pm.loc[inc, col("n_events", "regulation")]
                                                .sum()),
        "events_outside_window_in_default_rows__actual": int(
            pm.loc[inc, col("n_events_outside_window", "actual")].sum()),
        "events_outside_window_in_default_rows__regulation": int(
            pm.loc[inc, col("n_events_outside_window", "regulation")].sum()),
        "events_in_r10c_rows_excluded": int(pm.loc[~inc, "n_events_total"].sum()),
    }


def _eligible(profiles: pd.DataFrame) -> pd.DataFrame:
    return profiles[(profiles[col("minutes", "regulation")] >= PROVISIONAL_MIN_MINUTES)
                    & (profiles["role_code"] != "GK")]


def variant_comparison(base: pd.DataFrame, variant: pd.DataFrame, name: str) -> dict:
    """How a rule variant changes profile minutes, eligibility and open-play rates."""
    k = "profile_id"
    j = base.set_index(k).join(variant.set_index(k), how="outer", rsuffix="_v")
    out = {"variant": name}
    for b in BASES:
        m0, m1 = j[col("minutes", b)].fillna(0), j[f"{col('minutes', b)}_v"].fillna(0)
        out[f"profiles_minutes_changed__{b}"] = int(((m1 - m0).abs() > 1e-6).sum())
        out[f"total_minutes_change__{b}"] = round(float((m1 - m0).sum()), 2)
        out[f"max_abs_profile_minutes_change__{b}"] = round(float((m1 - m0).abs().max()), 2)
    e0 = j[col("minutes", "regulation")].fillna(0) >= PROVISIONAL_MIN_MINUTES
    e1 = j[f"{col('minutes', 'regulation')}_v"].fillna(0) >= PROVISIONAL_MIN_MINUTES
    outfield = j["role_code"].fillna(j.get("role_code_v")) != "GK"
    out["eligible_outfield_profiles_base"] = int((e0 & outfield).sum())
    out["eligible_outfield_profiles_variant"] = int((e1 & outfield).sum())
    out["profiles_crossing_900"] = int(((e0 != e1) & outfield).sum())
    both = j[e0 & e1 & outfield]
    for b in BASES:
        r0 = per90(both, col("n_open_play", b), col("minutes", b))
        r1 = per90(both.rename(columns={f"{col('n_open_play', b)}_v": "nv__" + b,
                                        f"{col('minutes', b)}_v": "mv__" + b}),
                   "nv__" + b, "mv__" + b)
        rel = ((r1 - r0).abs() / r0).replace([np.inf], np.nan)
        out[f"eligible_profiles_open_play_p90_changed__{b}"] = int((rel > 1e-9).sum())
        out[f"eligible_profiles_open_play_p90_changed_over_1pct__{b}"] = int((rel > 0.01).sum())
        out[f"max_rel_change_open_play_p90__{b}"] = round(float(rel.max()), 4) if len(rel) \
            else 0.0
    return out


def basis_comparison(profiles: pd.DataFrame, pm: pd.DataFrame) -> dict:
    """Describe how the two bases differ; the basis decision itself is Phase 1.2."""
    out: dict = {}
    inc = pm[pm["include_default"]]
    by_league = inc.groupby("league")[[col("minutes", b) for b in BASES]
                                      + [col("n_events", b) for b in BASES]].sum()
    by_league["minutes_ratio_actual_over_regulation"] = (
        by_league[col("minutes", "actual")] / by_league[col("minutes", "regulation")])
    by_league["events_ratio_actual_over_regulation"] = (
        by_league[col("n_events", "actual")] / by_league[col("n_events", "regulation")])
    out["by_league"] = by_league.round(4).reset_index().to_dict("records")
    out["eligible_outfield_900"] = {
        b: int(((profiles[col("minutes", b)] >= PROVISIONAL_MIN_MINUTES)
                & (profiles["role_code"] != "GK")).sum()) for b in BASES}
    el = _eligible(profiles).copy()
    for b in BASES:
        el[f"op90__{b}"] = per90(el, col("n_open_play", b), col("minutes", b))
    rows = []
    pooled_sd = el["op90__regulation"].std()
    for (lg, role), g in el.groupby(["league", "role_code"]):
        rho = g["op90__regulation"].rank().corr(g["op90__actual"].rank())
        diff = g["op90__regulation"] - g["op90__actual"]
        rows.append({"league": lg, "role": role, "profiles": len(g),
                     "spearman_open_play_p90": round(float(rho), 4),
                     "median_open_play_p90__regulation": round(float(
                         g["op90__regulation"].median()), 2),
                     "median_open_play_p90__actual": round(float(g["op90__actual"].median()), 2),
                     "mean_difference_in_pooled_sd": round(float(diff.mean() / pooled_sd), 4)})
    out["open_play_p90_by_league_role"] = rows
    ratio = el[col("minutes", "actual")] / el[col("minutes", "regulation")]
    out["eligible_minutes_ratio_quantiles"] = [round(float(q), 4) for q in
                                               ratio.quantile([0, .05, .5, .95, 1])]
    out["note"] = ("Descriptive only. The choice of primary basis follows criteria T05-T07, "
                   "evaluated in Phase 1.2 on the final features.")
    return out
