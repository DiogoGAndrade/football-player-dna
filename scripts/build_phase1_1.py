"""Phase 1.1: build the data-foundation tables and their quality reports.

Writes player-level tables to data/processed/ (ignored by Git) and aggregate reports to
reports/phase1_1/foundation_report.json. Default: the five 2017/18 domestic leagues (D1).

Usage:  python scripts/build_phase1_1.py
"""

from __future__ import annotations

import json
import time

import numpy as np

from fpdna.audit.minutes import period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.foundation import report
from fpdna.foundation.events import STRUCTURAL_END, STRUCTURAL_START, clean_events
from fpdna.foundation.player_match import DEFAULT_TOLERANCE, build_player_match
from fpdna.foundation.profiles import build_profiles
from fpdna.foundation.rules import RULES
from fpdna.paths import data_dir, raw_dir, reports_dir

TOLERANCES = (0.0, 1.0, 2.0, 3.0, 5.0)


def _jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list | tuple | set | frozenset):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return None if np.isnan(obj) else float(obj)
    return obj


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
    args = (ev, apps, subs, lengths, matches, tms, players)
    pm = build_player_match(*args)
    prof = build_profiles(pm)

    out_dir = data_dir() / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    ev.to_parquet(out_dir / "events_clean.parquet", index=False)
    pm.to_parquet(out_dir / "player_match.parquet", index=False)
    prof.to_parquet(out_dir / "profiles.parquet", index=False)

    # Rule variants for impact and tolerance comparisons.
    variants = {}
    for t in TOLERANCES:
        if t != DEFAULT_TOLERANCE:
            variants[f"tolerance_{t:g}min"] = build_profiles(build_player_match(*args,
                                                                                tolerance=t))
    variants["without_R09"] = build_profiles(build_player_match(*args, apply_r09=False))
    variants["without_R08_R09"] = build_profiles(build_player_match(*args, apply_r08=False,
                                                                    apply_r09=False))
    pm_c = pm.copy()
    conflict = ~pm_c["include_default"]
    for b in ("actual", "regulation"):
        pm_c.loc[conflict, f"minutes__{b}"] = pm_c.loc[conflict, f"minutes_r10c_extended__{b}"]
    pm_c["include_default"] = True
    variants["R10c_included_extended"] = build_profiles(pm_c)
    pm_t = pm.copy()
    pm_t.loc[pm_t["dq_flags"].str.contains("R08"), "include_default"] = False
    variants["R08_team_matches_excluded"] = build_profiles(pm_t)
    pm_s = pm.copy()
    pm_s.loc[pm_s["dq_flags"].str.contains("R11"), "include_default"] = False
    variants["R11_matches_excluded"] = build_profiles(pm_s)

    tol_pm = {t: build_player_match(*args, tolerance=t) for t in TOLERANCES}
    tolerance_table = []
    for t, p in tol_pm.items():
        flags = p["dq_flags"].str.split(",")
        prec = flags.map(lambda v: "R10p" in v)
        conf = flags.map(lambda v: "R10c" in v)
        tolerance_table.append({
            "tolerance_minutes": t,
            "player_matches_precision_extended": int(prec.sum()),
            "player_matches_conflict_excluded": int(conf.sum()),
            "players_conflict": int(p.loc[conf, "player_id"].nunique()),
            "matches_conflict": int(p.loc[conf, "match_id"].nunique()),
            "events_outside_window_precision": int(
                p.loc[prec, "n_events_outside_before_r10__actual"].sum()),
            "events_outside_window_conflict": int(
                p.loc[conf, "n_events_outside_before_r10__actual"].sum()),
            "all_events_in_conflict_player_matches": int(p.loc[conf, "n_events_total"].sum()),
            "players_precision": int(p.loc[prec, "player_id"].nunique()),
            "matches_precision": int(p.loc[prec, "match_id"].nunique()),
        })

    rep = {
        "scope": {"leagues": list(DOMESTIC_LEAGUES), "season": "2017/18",
                  "tolerance_minutes": DEFAULT_TOLERANCE,
                  "provenance_file": str((raw_dir() / "provenance.json").name)},
        "rules": [r.__dict__ for r in RULES],
        "r04a_structural_categories": {"start": sorted(STRUCTURAL_START),
                                       "end": sorted(STRUCTURAL_END)},
        "row_counts": {"events_clean": len(ev), "player_match": len(pm),
                       "player_match_default_included": int(pm["include_default"].sum()),
                       "profiles": len(prof),
                       "profiles_outfield": int((prof["role_code"] != "GK").sum()),
                       "profiles_role_missing": int(prof["role_code"].isna().sum())},
        "uniqueness": report.uniqueness(ev, pm, prof),
        "schemas": {"events_clean": report.schema(ev), "player_match": report.schema(pm),
                    "profiles": report.schema(prof)},
        "event_rule_impact": report.event_rule_impact(ev),
        "r04b_breakdown": report.r04b_breakdown(ev),
        "player_match_rule_impact": report.player_match_rule_impact(pm),
        "r10_classification": report.r10_classification(pm, DEFAULT_TOLERANCE),
        "tolerance_comparison": tolerance_table,
        "variant_comparison": [report.variant_comparison(prof, v, k)
                               for k, v in variants.items()],
        "team_minutes_identity": report.team_minutes_identity(pm),
        "count_coverage": report.count_coverage(ev, pm),
        "basis_comparison": report.basis_comparison(prof, pm),
        "profiles_summary": {
            "multi_league_players": int(prof.loc[prof["multi_league_player"], "player_id"]
                                        .nunique()),
            "multi_team_profiles": int(prof["multi_team"].sum()),
            "eligible_provisional_900_outfield": int(
                (prof["eligible_provisional_900__regulation"] & (prof["role_code"] != "GK"))
                .sum()),
            "eligible_by_league": prof[prof["eligible_provisional_900__regulation"]
                                       & (prof["role_code"] != "GK")].groupby("league")
            .size().to_dict(),
        },
    }
    rep["runtime_seconds"] = round(time.time() - t0, 1)
    path = reports_dir() / "phase1_1" / "foundation_report.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_jsonable(rep), indent=2, default=str), encoding="utf-8")
    print(f"tables -> {out_dir}; report -> {path} ({rep['runtime_seconds']} s)")


if __name__ == "__main__":
    main()
