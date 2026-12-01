"""Validation of the Phase 1.1 data foundation (no pipeline changes).

1. Event-count reconciliation between Phase 0 (all competitions) and Phase 1.1 (leagues).
2. Sensitivity to team-matches with a missing substitution record (R08 / R08t), with an
   interval (lower/upper bound) treatment of the uncertain minutes as the alternative.
3. Impact of extending windows under the approved two-minute tolerance (R10p).

Rebuilds the Phase 1.1 tables in memory with the merged code, then writes aggregates only to
reports/phase1_1/validation.json.

Usage:  python scripts/validate_phase1_1.py
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from fpdna.audit.checks import PAPER_TABLE1
from fpdna.audit.minutes import period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.foundation.events import clean_events
from fpdna.foundation.player_match import DEFAULT_TOLERANCE, build_player_match
from fpdna.foundation.profiles import PROVISIONAL_MIN_MINUTES, build_profiles
from fpdna.foundation.timebase import BASES, col, per90
from fpdna.paths import reports_dir

MINUTE_GROUPS = [0, 450, 900, 1500, np.inf]
MINUTE_LABELS = ["<450", "450-900", "900-1500", ">=1500"]


def _r(x, n=4):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def _flag(pm, f):
    return pm["dq_flags"].str.split(",").map(lambda v: f in v)


def _rates(prof, suffix=""):
    out = {}
    for b in BASES:
        out[b] = per90(prof, col("n_open_play", b) if not suffix else
                       f"n_open_play{suffix}__{b}",
                       col("minutes", b) if not suffix else f"minutes{suffix}__{b}")
    return out


# ------------------------------------------------------------------------------------------
# 1. Event reconciliation
# ------------------------------------------------------------------------------------------
def reconcile(all_events: pd.DataFrame, ev_clean: pd.DataFrame) -> dict:
    raw = all_events.groupby("file_key")["event_id"].size()
    clean = ev_clean.groupby("file_key")["event_id"].size()
    rows = []
    for k in raw.index:
        rows.append({"competition": k, "phase0_raw": int(raw[k]),
                     "paper_table1": PAPER_TABLE1[k]["events"],
                     "phase1_1_clean": int(clean.get(k, 0)),
                     "included": k in DOMESTIC_LEAGUES})
    dom_ids = set(all_events.loc[all_events["file_key"].isin(DOMESTIC_LEAGUES), "event_id"])
    int_ids = set(all_events.loc[~all_events["file_key"].isin(DOMESTIC_LEAGUES), "event_id"])
    clean_ids = set(ev_clean["event_id"])
    return {
        "by_competition": rows,
        "total_phase0": int(len(all_events)),
        "total_phase1_1": int(len(ev_clean)),
        "difference": int(len(all_events) - len(ev_clean)),
        "international_events": len(int_ids),
        "clean_ids_equal_domestic_raw_ids": clean_ids == dom_ids,
        "clean_ids_overlapping_international": len(clean_ids & int_ids),
        "domestic_raw_ids_missing_from_clean": len(dom_ids - clean_ids),
        "duplicate_ids_in_clean": int(ev_clean["event_id"].duplicated().sum()),
        "rows_flagged_r01_kept_in_table": int(ev_clean["dq_r01_duplicate"].sum()),
    }


# ------------------------------------------------------------------------------------------
# 2. Missing substitution records
# ------------------------------------------------------------------------------------------
def minute_bounds(pm: pd.DataFrame, tolerance: float) -> pd.DataFrame:
    """Lower/upper bounds on minutes in team-matches with an R08 orphan.

    * Orphan (R08): entry is at or before its first event, and after the replaced player's last
      event. Lower bound = default (entry at first event, floored); upper bound = entry at the
      earliest last event among replacement candidates.
    * Candidate (could be the unrecorded replaced player): played to full time per the record
      and has no event after the orphan's first event (+ tolerance). Upper bound = recorded
      minutes; lower bound = on the pitch until its own last event.
    * Everyone else in the team-match: their events prove they were on after the orphan
      entered, so their recorded minutes stand (lower = upper = default).
    """
    pm = pm.copy()
    for b in BASES:
        pm[f"min_lo__{b}"] = pm[col("minutes", b)]
        pm[f"min_hi__{b}"] = pm[col("minutes", b)]
    pm["r08_role"] = "unaffected"
    orphan = _flag(pm, "R08")
    tm_keys = pm.loc[orphan, ["match_id", "team_id"]].drop_duplicates()
    diag = []
    for mid, tid in tm_keys.itertuples(index=False):
        g = pm[(pm["match_id"] == mid) & (pm["team_id"] == tid)]
        orph = g[_flag(g, "R08")]
        first_orphan = orph["first_actual"].max()
        on_pitch = g[(g["minutes__actual"] > 0) & ~_flag(g, "R08")
                     & (g["end_reason"] == "full_time")]
        last = on_pitch["last_actual"].fillna(on_pitch[col("start_effective", "actual")])
        cand = on_pitch[last <= first_orphan + tolerance]
        pm.loc[g.index, "r08_role"] = "teammate_exact"
        pm.loc[orph.index, "r08_role"] = "orphan"
        pm.loc[cand.index, "r08_role"] = "candidate"
        for i in cand.index:
            r = pm.loc[i]
            lo_a = (r["last_actual"] if pd.notna(r["last_actual"])
                    else r[col("start_effective", "actual")]) - r[col("start_effective", "actual")]
            lo_r = (r["last_nominal"] if pd.notna(r["last_nominal"])
                    else r[col("start_effective", "regulation")]) \
                - r[col("start_effective", "regulation")]
            pm.loc[i, "min_lo__actual"] = max(0.0, lo_a)
            pm.loc[i, "min_lo__regulation"] = max(0.0, min(lo_r, r["minutes__regulation"]))
        if len(cand):
            earliest_a = cand["last_actual"].fillna(cand[col("start_effective", "actual")]).min()
            earliest_n = cand["last_nominal"].fillna(
                cand[col("start_effective", "regulation")]).min()
            for i in orph.index:
                r = pm.loc[i]
                pm.loc[i, "min_hi__actual"] = r[col("end_effective", "actual")] - min(
                    earliest_a, r[col("start_effective", "actual")])
                pm.loc[i, "min_hi__regulation"] = r[col("end_effective", "regulation")] - min(
                    earliest_n, r[col("start_effective", "regulation")])
        diag.append({"match_id": mid, "team_id": tid, "orphans": len(orph),
                     "candidates": len(cand)})
    pm.attrs["diag"] = pd.DataFrame(diag)
    return pm


def substitution_sensitivity(pm: pd.DataFrame, prof: pd.DataFrame, tolerance: float) -> dict:
    out: dict = {}
    r08 = _flag(pm, "R08")
    affected_tm = pm.loc[r08, ["match_id", "team_id", "league", "side"]].drop_duplicates()
    out["team_matches"] = int(len(affected_tm))
    out["team_matches_by_league"] = affected_tm["league"].value_counts().to_dict()
    total_tm = pm[["match_id", "team_id", "league"]].drop_duplicates()["league"].value_counts()
    out["share_of_team_matches_by_league"] = {
        k: _r(v / total_tm[k]) for k, v in affected_tm["league"].value_counts().items()}
    out["distinct_teams"] = int(affected_tm["team_id"].nunique())
    out["max_affected_team_matches_for_one_team"] = int(
        affected_tm["team_id"].value_counts().max())
    out["teams_with_3plus_affected_matches"] = int(
        (affected_tm["team_id"].value_counts() >= 3).sum())
    out["side"] = affected_tm["side"].value_counts().to_dict()

    # (a) Exclusion variant, as in the Phase 1.1 report.
    in_tm = pm.set_index(["match_id", "team_id"]).index.isin(
        affected_tm.set_index(["match_id", "team_id"]).index)
    pm_x = pm.copy()
    pm_x.loc[in_tm, "include_default"] = False
    prof_x = build_profiles(pm_x)
    j = prof.merge(prof_x, on="profile_id", how="left", suffixes=("", "_x")) \
        .set_index("profile_id")
    for b in BASES:
        j[f"minutes_x__{b}"] = j[f"{col('minutes', b)}_x"].fillna(0.0)
        j[f"n_open_play_x__{b}"] = j[f"{col('n_open_play', b)}_x"].fillna(0)
    j["changed"] = (j["minutes__regulation"] - j["minutes_x__regulation"]).abs() > 1e-6
    j["group"] = pd.cut(j["minutes__regulation"], MINUTE_GROUPS, labels=MINUTE_LABELS,
                        right=False)
    j["elig"] = j["minutes__regulation"] >= PROVISIONAL_MIN_MINUTES
    j["elig_x"] = j["minutes_x__regulation"] >= PROVISIONAL_MIN_MINUTES
    j["outfield"] = j["role_code"] != "GK"
    r0 = per90(j, "n_open_play__regulation", "minutes__regulation")
    r1 = per90(j, "n_open_play_x__regulation", "minutes_x__regulation")
    j["rel_rate_change"] = (r1 - r0) / r0
    j["minutes_lost"] = j["minutes__regulation"] - j["minutes_x__regulation"]

    def summarise(df):
        ch = df[df["changed"]]
        el = df[df["elig"] & df["changed"]]
        return {
            "profiles": int(len(df)), "profiles_changed": int(len(ch)),
            "share_changed": _r(len(ch) / len(df)) if len(df) else None,
            "median_minutes_lost_if_changed": _r(ch["minutes_lost"].median(), 1),
            "max_minutes_lost": _r(ch["minutes_lost"].max(), 1) if len(ch) else 0.0,
            "lose_900_eligibility": int((df["elig"] & ~df["elig_x"]).sum()),
            "eligible_changed": int(len(el)),
            "eligible_median_abs_rel_rate_change": _r(el["rel_rate_change"].abs().median()),
            "eligible_max_abs_rel_rate_change": _r(el["rel_rate_change"].abs().max()),
            "eligible_mean_signed_rel_rate_change": _r(el["rel_rate_change"].mean()),
        }

    ex = {"all": summarise(j)}
    ex["by_league"] = {k: summarise(g) for k, g in j.groupby("league")}
    ex["by_role_outfield"] = {k: summarise(g) for k, g in j[j["outfield"]].groupby("role_code")}
    ex["by_minutes_group"] = {str(k): summarise(g) for k, g in j.groupby("group",
                                                                         observed=True)}
    out["exclusion_variant"] = ex

    # (b) Interval alternative: keep the records, bound the uncertain minutes.
    pmb = minute_bounds(pm, tolerance)
    diag = pmb.attrs["diag"]
    out["replacement_candidates_per_team_match"] = diag["candidates"].value_counts() \
        .sort_index().to_dict()
    out["team_matches_with_single_candidate"] = int((diag["candidates"] == 1).sum())
    # No compatible candidate: the events contradict the record (every full-time player acts
    # after the unrecorded substitute's first event). Bounds cannot be computed there, so
    # those team-matches are marked unresolved rather than treated as exact.
    unresolved = diag[diag["candidates"] == 0][["match_id", "team_id"]]
    un_idx = pmb.set_index(["match_id", "team_id"]).index.isin(
        unresolved.set_index(["match_id", "team_id"]).index)
    pmb.loc[un_idx, "r08_role"] = "unresolved"
    out["unresolved_team_matches"] = int(len(unresolved))
    out["player_matches_by_r08_role"] = pmb["r08_role"].value_counts().to_dict()
    inc = pmb[pmb["include_default"]]
    keys = ["player_id", "league", "competition_id", "season_id"]
    bnd = inc.groupby(keys)[[f"min_lo__{b}" for b in BASES]
                            + [f"min_hi__{b}" for b in BASES]].sum().reset_index()
    pb = prof.merge(bnd, on=keys, how="left")
    unres = inc[inc["r08_role"] == "unresolved"].groupby(keys).size().rename("n_unresolved")
    pb = pb.merge(unres.reset_index(), on=keys, how="left").fillna({"n_unresolved": 0})
    width = pb["min_hi__regulation"] - pb["min_lo__regulation"]
    pb["status_900"] = np.select(
        [pb["n_unresolved"] > 0,
         pb["min_lo__regulation"] >= PROVISIONAL_MIN_MINUTES,
         pb["min_hi__regulation"] < PROVISIONAL_MIN_MINUTES],
        ["unresolved_record_conflict", "certainly_eligible", "certainly_not_eligible"],
        default="uncertain")
    out["profiles_touching_unresolved_team_matches"] = int((pb["n_unresolved"] > 0).sum())
    out["eligible_900_profiles_touching_unresolved"] = int(
        ((pb["n_unresolved"] > 0) & (pb["minutes__regulation"] >= PROVISIONAL_MIN_MINUTES)
         & (pb["role_code"] != "GK")).sum())
    of = pb["role_code"] != "GK"
    out["interval_alternative"] = {
        "profiles_with_uncertain_minutes": int((width > 1e-6).sum()),
        "interval_width_regulation_quantiles_if_uncertain": [
            _r(q, 1) for q in width[width > 1e-6].quantile([0, .5, .9, 1])],
        "outfield_status_at_900": pb.loc[of, "status_900"].value_counts().to_dict(),
        "outfield_status_at_900_by_league": pb[of].groupby("league")["status_900"]
        .value_counts().unstack(fill_value=0).to_dict("index"),
    }
    lost = set(j.index[j["elig"] & ~j["elig_x"] & j["outfield"]])
    st = pb.set_index("profile_id").loc[list(lost), "status_900"] if lost else pd.Series([])
    out["interval_status_of_profiles_that_exclusion_makes_ineligible"] = \
        st.value_counts().to_dict()
    return out


# ------------------------------------------------------------------------------------------
# 3. Two-minute tolerance (R10p)
# ------------------------------------------------------------------------------------------
def tolerance_impact(pm: pd.DataFrame, ev: pd.DataFrame, prof: pd.DataFrame) -> dict:
    p = _flag(pm, "R10p")
    sub = pm[p].copy()
    out: dict = {"player_matches": int(p.sum())}
    for b in BASES:
        added = sub[col("minutes", b)] - sub[col("minutes_recorded", b)]
        rel = added / sub[col("minutes_recorded", b)].where(sub[col("minutes_recorded", b)] > 0)
        out[f"minutes_added__{b}"] = {
            "total": _r(added.sum(), 1),
            "share_of_all_default_minutes": _r(
                added.sum() / pm.loc[pm["include_default"], col("minutes", b)].sum(), 6),
            "per_player_match_quantiles": [_r(q, 3) for q in
                                           added.quantile([0, .5, .9, .99, 1])],
            "relative_to_recorded_quantiles": [_r(q, 4) for q in
                                               rel.quantile([.5, .9, .99, 1])],
            "player_matches_relative_change_over_10pct": int((rel > 0.10).sum()),
            "player_matches_zero_recorded_minutes": int(
                (sub[col("minutes_recorded", b)] <= 0).sum()),
        }
    # Counterfactual: recorded windows, counting only events inside them (consistent).
    c = ev[ev["countable"]][["match_id", "player_id", "t_actual", "t_nominal", "in_regulation",
                             "open_play"]]
    w = sub[["match_id", "player_id", "start_recorded__actual", "end_recorded__actual",
             "start_recorded__regulation", "end_recorded__regulation"]]
    jj = c.merge(w, on=["match_id", "player_id"])
    in_a = jj["t_actual"].between(jj["start_recorded__actual"], jj["end_recorded__actual"])
    in_r = jj["in_regulation"] & jj["t_nominal"].between(jj["start_recorded__regulation"],
                                                         jj["end_recorded__regulation"])
    cnt = jj.assign(op_a=in_a & jj["open_play"], op_r=in_r & jj["open_play"]).groupby(
        ["match_id", "player_id"])[["op_a", "op_r"]].sum()
    pm_cf = pm.copy().set_index(["match_id", "player_id"])
    idx = sub.set_index(["match_id", "player_id"]).index
    pm_cf.loc[idx, "n_open_play__actual"] = cnt["op_a"].reindex(idx).fillna(0).to_numpy()
    pm_cf.loc[idx, "n_open_play__regulation"] = cnt["op_r"].reindex(idx).fillna(0).to_numpy()
    for b in BASES:
        pm_cf.loc[idx, col("minutes", b)] = pm_cf.loc[idx, col("minutes_recorded", b)]
    pm_cf = pm_cf.reset_index()
    out["open_play_events_added_by_extension"] = {
        b: int(pm.loc[p, col("n_open_play", b)].sum()
               - pm_cf.loc[p.to_numpy(), col("n_open_play", b)].sum()) for b in BASES}
    prof_cf = build_profiles(pm_cf)
    j = prof.merge(prof_cf, on="profile_id", how="left", suffixes=("", "_cf")) \
        .set_index("profile_id")
    el = j[(j["minutes__regulation"] >= PROVISIONAL_MIN_MINUTES) & (j["role_code"] != "GK")]
    out["eligibility_crossings_900"] = int(
        ((j["minutes__regulation"] >= PROVISIONAL_MIN_MINUTES)
         != (j["minutes__regulation_cf"] >= PROVISIONAL_MIN_MINUTES)).sum())
    for b in BASES:
        r0 = per90(el, col("n_open_play", b), col("minutes", b))
        r1 = per90(el.rename(columns={f"{col('n_open_play', b)}_cf": "x__" + b,
                                      f"{col('minutes', b)}_cf": "m__" + b}), "x__" + b,
                   "m__" + b)
        rel = (r0 - r1) / r1
        rho = {}
        for (lg, role), g in el.assign(r0=r0, r1=r1).groupby(["league", "role_code"]):
            rho[f"{lg}/{role}"] = _r(g["r0"].rank().corr(g["r1"].rank()), 5)
        out[f"eligible_open_play_p90__{b}"] = {
            "profiles": int(len(el)),
            "profiles_changed": int((rel.abs() > 1e-12).sum()),
            "abs_rel_change_quantiles": [_r(q, 5) for q in rel.abs().quantile([.5, .9, .99, 1])],
            "mean_signed_rel_change": _r(rel.mean(), 6),
            "by_league_mean_signed_rel_change": {
                k: _r(v, 6) for k, v in rel.groupby(el["league"]).mean().items()},
            "min_spearman_within_league_role": min(rho.values()),
        }
    cols_kept = ["start_recorded__actual", "end_recorded__actual",
                 "start_effective__actual", "end_effective__actual",
                 "start_recorded__regulation", "start_effective__regulation", "dq_flags",
                 "minutes_outside_before_start", "minutes_outside_after_end"]
    out["provenance_columns_present"] = {c_: c_ in pm.columns for c_ in cols_kept}
    out["r10p_effective_start_le_recorded"] = bool(
        (sub["start_effective__actual"] <= sub["start_recorded__actual"] + 1e-9).all())
    out["r10p_effective_end_ge_recorded"] = bool(
        (sub["end_effective__actual"] >= sub["end_recorded__actual"] - 1e-9).all())
    return out


def main() -> None:
    t0 = time.time()
    all_events = load_all_events()
    mt = load_matches()
    players = load_players()
    ev_dom = all_events[all_events["file_key"].isin(DOMESTIC_LEAGUES)]
    m = mt["matches"][mt["matches"]["file_key"].isin(DOMESTIC_LEAGUES)]
    ids = set(m["match_id"])
    apps = mt["appearances"][mt["appearances"]["match_id"].isin(ids)]
    subs = mt["substitutions"][mt["substitutions"]["match_id"].isin(ids)]
    tms = mt["team_matches"][mt["team_matches"]["match_id"].isin(ids)]
    lengths = period_lengths(ev_dom)
    ev = clean_events(ev_dom, lengths)
    pm = build_player_match(ev, apps, subs, lengths, m, tms, players)
    prof = build_profiles(pm)

    res = {
        "event_reconciliation": reconcile(all_events, ev),
        "missing_substitution_records": substitution_sensitivity(pm, prof, DEFAULT_TOLERANCE),
        "two_minute_tolerance": tolerance_impact(pm, ev, prof),
        "runtime_seconds": round(time.time() - t0, 1),
    }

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

    path = reports_dir() / "phase1_1" / "validation.json"
    path.write_text(json.dumps(conv(res), indent=2), encoding="utf-8")
    print(f"wrote {path} in {res['runtime_seconds']} s")


if __name__ == "__main__":
    main()
