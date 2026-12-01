"""Phase 1.2a: exposure uncertainty, attribution flags, possession and coverage (descriptive).

Builds on the Phase 1.1 pipeline without changing it. Writes player-level tables to
data/processed/ (ignored by Git) and aggregates to reports/phase1_2a/report.json.

Usage:  python scripts/build_phase1_2a.py
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from fpdna.audit.minutes import period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.foundation import context
from fpdna.foundation.events import clean_events
from fpdna.foundation.exposure import (
    MAX_SUBSTITUTIONS,
    THRESHOLDS,
    classify_unrecorded,
    exposure_bounds,
    flag_suspect_events,
    primary_counts,
    profile_bounds,
)
from fpdna.foundation.player_match import DEFAULT_TOLERANCE, build_player_match
from fpdna.foundation.profiles import build_profiles
from fpdna.foundation.timebase import BASES, col, per90
from fpdna.paths import data_dir, reports_dir

BANDS = [0, 450, 900, 1500, np.inf]
BAND_LABELS = ["<450", "450-900", "900-1500", ">=1500"]


def _q(s, qs=(0, .5, .9, .99, 1), n=3):
    s = pd.Series(s).dropna()
    return [round(float(v), n) for v in s.quantile(list(qs))] if len(s) else []


def classification_section(cls: pd.DataFrame, pm: pd.DataFrame, ev: pd.DataFrame) -> dict:
    lg = pm[["match_id", "league"]].drop_duplicates()
    c = cls.merge(lg, on="match_id")
    out = {"max_substitutions_assumed": MAX_SUBSTITUTIONS, "classes": {}}
    for k, g in c.groupby("unrecorded_class"):
        out["classes"][k] = {
            "players": int(len(g)),
            "team_matches": int(g[["match_id", "team_id"]].drop_duplicates().shape[0]),
            "by_league": g["league"].value_counts().to_dict(),
            "recorded_substitutions": g["recorded_substitutions"].value_counts().to_dict(),
            "events_per_player": g["n_events"].value_counts().sort_index().to_dict(),
            "compatible_candidates": g["compatible_candidates"].value_counts().sort_index()
            .to_dict(),
            "recorded_incoming_without_events": g["recorded_incoming_without_events"]
            .value_counts().to_dict(),
        }
    sus = ev[ev["dq_attribution_suspect"]]
    out["suspect_events"] = {"events": int(len(sus)),
                             "by_type": sus["type_name"].value_counts().to_dict(),
                             "open_play": int(sus["open_play"].sum())}
    return out


def misattribution_impact(pm: pd.DataFrame) -> dict:
    """Profile values with each class's events and Phase 1.1 minutes included vs excluded."""
    return {k: _class_impact(pm, kinds) for k, kinds in (
        ("attribution_suspect", ["probable_misattribution", "ambiguous"]),
        ("off_pitch_disciplinary", ["off_pitch_disciplinary"]))}


def _class_impact(pm: pd.DataFrame, kinds: list[str]) -> dict:
    keys = ["player_id", "league", "competition_id", "season_id"]
    inc = pm[pm["include_default"]]
    suspect = inc["unrecorded_class"].isin(kinds)
    affected = inc.loc[suspect, keys].drop_duplicates()
    out = {"profiles_affected": int(len(affected)),
           "player_matches": int(suspect.sum()),
           "phase1_1_minutes_attributed__regulation": round(float(
               inc.loc[suspect, col("minutes", "regulation")].sum()), 1),
           "phase1_1_events_counted__actual": int(inc.loc[suspect, col("n_events", "actual")]
                                                  .sum())}
    for b in BASES:
        a = inc.groupby(keys)[[col("n_open_play", b), col("minutes", b)]].sum()
        x = inc[~suspect].groupby(keys)[[col("n_open_play", b), col("minutes", b)]].sum()
        a = a.loc[a.index.isin(affected.set_index(keys).index)]
        x = x.reindex(a.index).fillna(0)
        r_in = per90(a, col("n_open_play", b), col("minutes", b))
        r_ex = per90(x, col("n_open_play", b), col("minutes", b))
        out[b] = {
            "minutes_removed_total": round(float((a[col("minutes", b)]
                                                  - x[col("minutes", b)]).sum()), 1),
            "profiles_left_with_zero_minutes": int((x[col("minutes", b)] <= 0).sum()),
            "rel_rate_change_quantiles": _q(((r_ex - r_in) / r_in).abs(), n=4),
            "eligible_900_changes": int(((a[col("minutes", b)] >= 900)
                                         != (x[col("minutes", b)] >= 900)).sum()),
        }
    # Teammates: Phase 1.1 flagged them R08t (possibly overstated); now classified.
    tm = pm.loc[pm["unrecorded_class"].isin(kinds), ["match_id", "team_id"]].drop_duplicates()
    mates = pm.merge(tm, on=["match_id", "team_id"])
    mates = mates[mates["unrecorded_class"].isna()]
    out["teammates"] = {
        "player_matches": int(len(mates)),
        "flagged_R08t_in_phase1_1": int(mates["dq_flags"].str.contains("R08t").sum()),
        "exposure_class_now": mates["exposure_class"].value_counts().to_dict(),
    }
    return out


def exposure_section(pm: pd.DataFrame) -> dict:
    out = {"exposure_class": pm["exposure_class"].value_counts().to_dict(),
           "unreliable_player_matches": int((~pm["exposure_reliable"]).sum()),
           "unreliable_by_class": pm.loc[~pm["exposure_reliable"], "exposure_class"]
           .value_counts().to_dict()}
    for b in BASES:
        lo, hi, pt = pm[col("minutes_lo", b)], pm[col("minutes_hi", b)], pm[col("minutes", b)]
        w = hi - lo
        out[b] = {
            "lo_gt_hi": int((lo > hi + 1e-9).sum()),
            "width_quantiles_by_class": {k: _q(w[pm["exposure_class"] == k])
                                         for k in pm["exposure_class"].unique()},
            "phase1_1_point_above_hi": int((pt > hi + 1e-6).sum()),
            "phase1_1_point_above_hi_max": round(float((pt - hi).max()), 3),
            "phase1_1_point_above_hi_by_class": pm.loc[pt > hi + 1e-6, "exposure_class"]
            .value_counts().to_dict(),
            "phase1_1_point_below_lo": int((pt < lo - 1e-6).sum()),
            "phase1_1_point_below_lo_max": round(float((lo - pt).max()), 3),
        }
        g = pm.groupby(["match_id", "team_id"])
        T = g[col("match_minutes", b)].first()
        red = g["red_card_minute"].apply(lambda s: s.notna().any())
        orph = g["unrecorded_class"].apply(lambda s: s.notna().any())
        out[b]["team_matches_sum_lo_above_11T"] = int((g[col("minutes_lo", b)].sum()
                                                       > 11 * T + 1e-6).sum())
        out[b]["clean_team_matches_sum_hi_below_11T"] = int(
            ((g[col("minutes_hi", b)].sum() < 11 * T - 1e-6) & ~red & ~orph).sum())
    return out


def eligibility_section(prof: pd.DataFrame, prof_excl: pd.DataFrame) -> dict:
    p = prof[prof["role_code"] != "GK"].copy()
    p["band"] = pd.cut(p[col("minutes", "regulation")], BANDS, labels=BAND_LABELS, right=False)
    ex = prof_excl.set_index("profile_id")
    out: dict = {"outfield_profiles": int(len(p))}
    for b in BASES:
        for t in THRESHOLDS:
            s = p[f"eligibility_{int(t)}__{b}"]
            key = f"{int(t)}__{b}"
            point = p[col("minutes", b)] >= t
            excl = p["profile_id"].map(ex[col("minutes", b)]).fillna(0) >= t
            cons = s == "certainly_eligible"
            perm = s != "certainly_ineligible"
            scen = {"conservative": cons, "permissive": perm, "phase1_1_point": point,
                    "phase1_1_team_match_exclusion": excl}
            sec = {
                "status_counts": s.value_counts().to_dict(),
                "scenario_eligible": {k: int(v.sum()) for k, v in scen.items()},
                "scenario_eligible_by_league": {
                    k: p[v].groupby("league").size().to_dict() for k, v in scen.items()},
                "status_by_league": p.groupby("league")[f"eligibility_{int(t)}__{b}"]
                .value_counts().unstack(fill_value=0).to_dict("index"),
                "status_by_band": p.groupby("band", observed=True)[
                    f"eligibility_{int(t)}__{b}"].value_counts().unstack(fill_value=0)
                .to_dict("index"),
                "status_by_role": p.groupby("role_code")[f"eligibility_{int(t)}__{b}"]
                .value_counts().unstack(fill_value=0).to_dict("index"),
                "exclusion_vs_conservative": {
                    "eligible_in_conservative_not_in_exclusion": int((cons & ~excl).sum()),
                    "eligible_in_exclusion_not_in_conservative": int((excl & ~cons).sum()),
                },
                "point_vs_bounds": {
                    "point_eligible_but_not_certain": int((point & ~cons).sum()),
                    "point_ineligible_but_not_certainly_ineligible": int((~point & perm).sum()),
                },
            }
            league_share = {k: (p[v].groupby("league").size() / v.sum()).round(4).to_dict()
                            for k, v in scen.items() if v.sum()}
            sec["league_share_among_eligible"] = league_share
            out[key] = sec
    return out


def rate_interval_section(prof: pd.DataFrame) -> dict:
    p = prof[(prof["role_code"] != "GK")
             & (prof["eligibility_900__regulation"] == "certainly_eligible")]
    out = {"profiles": int(len(p))}
    for b in BASES:
        n = p[col("n_open_play_primary", b)]
        lo_rate = n / p[col("rate_minutes_hi", b)] * 90
        hi_rate = n / p[col("rate_minutes_lo", b)] * 90
        rel = (hi_rate - lo_rate) / lo_rate
        out[b] = {"relative_width_quantiles": _q(rel, n=5),
                  "profiles_width_over_1pct": int((rel > 0.01).sum()),
                  "profiles_width_over_0.1pct": int((rel > 0.001).sum())}
    return out


def main() -> None:
    t0 = time.time()
    events = load_all_events(DOMESTIC_LEAGUES)
    mt = load_matches()
    players = load_players()
    matches = mt["matches"][mt["matches"]["file_key"].isin(DOMESTIC_LEAGUES)]
    ids = set(matches["match_id"])
    apps = mt["appearances"][mt["appearances"]["match_id"].isin(ids)]
    subs = mt["substitutions"][mt["substitutions"]["match_id"].isin(ids)]
    tms = mt["team_matches"][mt["team_matches"]["match_id"].isin(ids)]
    lengths = period_lengths(events)

    ev = clean_events(events, lengths)
    pm = build_player_match(ev, apps, subs, lengths, matches, tms, players)
    cls = classify_unrecorded(pm, subs, ev)
    ev = flag_suspect_events(ev, cls)
    pm = primary_counts(exposure_bounds(pm, ev, subs, lengths, cls, DEFAULT_TOLERANCE), ev)
    prof = build_profiles(pm).merge(
        profile_bounds(pm), on=["player_id", "league", "competition_id", "season_id"],
        how="left")
    # Previous approach, for comparison: drop every team-match with an unrecorded substitute.
    pm_x = pm.copy()
    tmx = pm.loc[pm["unrecorded_class"].notna(), ["match_id", "team_id"]].drop_duplicates()
    pm_x.loc[pm_x.set_index(["match_id", "team_id"]).index.isin(
        tmx.set_index(["match_id", "team_id"]).index), "include_default"] = False
    prof_x = build_profiles(pm_x)

    pos = context.possession_estimates(ev)

    out_dir = data_dir() / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    pm.to_parquet(out_dir / "player_match_1_2a.parquet", index=False)
    prof.to_parquet(out_dir / "profiles_1_2a.parquet", index=False)
    pos.to_parquet(out_dir / "team_match_possession.parquet", index=False)

    rep = {
        "scope": {"leagues": list(DOMESTIC_LEAGUES), "tolerance_minutes": DEFAULT_TOLERANCE,
                  "thresholds_reported": list(THRESHOLDS),
                  "note": "Thresholds are reported, not approved; 900 is a provisional "
                          "reference."},
        "classification": classification_section(cls, pm, ev),
        "misattribution_impact": misattribution_impact(pm),
        "exposure": exposure_section(pm),
        "eligibility": eligibility_section(prof, prof_x),
        "rate_intervals_900_conservative": rate_interval_section(prof),
        "possession": {
            "max_share_sum_deviation": context.check_shares_sum_to_one(pos),
            "comparison": context.compare_possession(pos, tms),
        },
        "league_coverage": context.league_coverage(ev, lengths),
        "row_counts": {"player_match": len(pm), "profiles": len(prof),
                       "team_match_possession": len(pos)},
    }
    rep["runtime_seconds"] = round(time.time() - t0, 1)

    def conv(o):
        if isinstance(o, dict):
            return {str(k): conv(v) for k, v in o.items()}
        if isinstance(o, list | tuple):
            return [conv(v) for v in o]
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return None if np.isnan(o) else float(o)
        return o

    path = reports_dir() / "phase1_2a" / "report.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(conv(rep), indent=2), encoding="utf-8")
    print(f"wrote {path} in {rep['runtime_seconds']} s")


if __name__ == "__main__":
    main()
