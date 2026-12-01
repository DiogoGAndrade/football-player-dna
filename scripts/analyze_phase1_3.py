"""Phase 1.3: context evaluation (descriptive only). Scope: docs/phase1_3_scope.md.

Reads only Phase 1.2b outputs (data/processed/profile_features.parquet and
data/interim/phase1_2b/); never loads events. Writes aggregates to reports/phase1_3/.

Work packages computed here:
* WP1 team context: raw, possession-scaled, leave-one-out team-centred and location-adjusted
  team-centred variants of the team-affected features, and what each one removes.
* WP2 possession estimate: both estimates, full and dampened scaling, for family D.
* WP3 feature redundancy: within-role feature-to-feature correlations.
* WP4 reliability curve on a fixed player set (no survivorship) and positional uncertainty.

No similarity, distances, clustering, embeddings or rankings. No variant is written back to the
feature table and none is adopted. Success is marked by "STAGE analyze DONE".

Usage:  python -u scripts/analyze_phase1_3.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_phase1_2b as P12  # noqa: E402  (shared loaders and memory guard)

from fpdna.features import team_context as T  # noqa: E402
from fpdna.features import validation as V  # noqa: E402
from fpdna.features.compute import DUEL_FREE, FEATURES, aggregate, compute  # noqa: E402
from fpdna.paths import data_dir, reports_dir  # noqa: E402

SEED = 20261113
B = "regulation"
WP1 = ("A1", "A5", "B8", "D1", "B1", "B3", "D2")
D_FEATS = ("D1", "D2", "D3", "D4", "D5", "D6", "D2nd")
DEFENDING = {"D2", "D3", "D2nd"}          # scaled by opponent possession
ESTIMATES = ("pass_share", "on_ball_share")
KS = (0.5, 1.0)
MIN_OTHERS = 5                            # proposed, not approved
MOVER_MINUTES = (300, 450, 600)
FIXED_SET_MINUTES = 2500                  # 2 x 1,200 plus a buffer for whole matches
CURVE_TARGETS = (300, 450, 600, 900, 1200)
CURVE_REPS = 5
N_BOOT = 100
REDUNDANCY_FLAG = 0.8                     # proposed, not approved
MECHANICAL = (("A2", "D5"), ("B4", "D6"), ("A6", "D3"), ("A4", "D4"), ("A5", "D2"),
              ("A1", "D1"))
STYLE = tuple(f for f in FEATURES if f.role == "style")
FEATS = {f.fid: f for f in FEATURES + DUEL_FREE}
r = P12.r
log = P12.log


def col(fid: str, basis: str = B) -> str:
    return f"{fid}__{basis}"


def load():
    src = P12.inter_dir()
    pm = pd.read_parquet(src / "player_match.parquet")
    counts = pd.read_parquet(src / "counts_w0.parquet")
    pos = pd.read_parquet(src / "possession.parquet")
    prof = pd.read_parquet(data_dir() / "processed" / "profile_features.parquet")
    rows = pm[pm["in_primary_rates"] & (pm["minutes_hi__actual"] > 0)]
    pmc = P12.with_counts(rows, counts)
    return pmc, pos, prof


def split_features(pmc: pd.DataFrame, labels: pd.Series | pd.DataFrame, pos: pd.DataFrame,
                   fids) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Features and exposure-weighted possession per (profile, half) for a 0/1 labelling.

    ``labels`` is either a Series aligned with ``pmc`` or a frame of (profile_id, match_id,
    half) selecting a subset of matches.
    """
    if isinstance(labels, pd.Series):
        sub = pmc.assign(half=labels.to_numpy())
    else:
        sub = pmc.merge(labels, on=["profile_id", "match_id"])
    feats = compute(aggregate(sub.drop(columns=P12.DROP), ["profile_id", "half"]),
                    tuple(FEATS[f] for f in fids))
    poss = pd.concat([T.exposure_weighted_possession(sub, pos, c, ["profile_id", "half"])
                      for c in possession_columns()], axis=1)
    return feats, poss


def possession_columns() -> list[str]:
    # Own-team shares only: possession_scale uses 1 - p for out-of-possession features, and
    # the exposure-weighted mean of (1 - p) equals 1 minus the weighted mean of p.
    return [f"{e}__{B}" for e in ESTIMATES]


class Context:
    """Season-level constants that variants subtract or scale by (fitted once, reused on halves)."""

    def __init__(self, prof: pd.DataFrame, ids: pd.Index, single: pd.Index, poss: pd.DataFrame):
        self.ids, self.single = ids, single
        self.role = prof["role_code"]
        self.team = prof.loc[single, "team_id"]
        self.loc = prof[["C3__regulation", "C4__regulation"]]
        self.poss = poss
        self.prof = prof
        self.role_mean: dict[str, pd.Series] = {}
        self.loo_mean: dict[tuple[str, str], pd.Series] = {}
        self.n_others: dict[tuple[str, str], pd.Series] = {}
        self.fitted: dict[str, pd.Series] = {}

    def fit(self, fid: str) -> None:
        v = self.prof.loc[self.ids, col(fid)]
        self.role_mean[fid] = v.groupby(self.role.reindex(self.ids)).mean()
        rc = v - self.role.reindex(self.ids).map(self.role_mean[fid])
        resid = V.residualize(v, self.loc.reindex(self.ids))
        self.fitted[fid] = v - resid
        for name, base in (("V2", rc), ("V3", resid)):
            c, n = T.loo_team_centre(base.reindex(self.single), self.team, MIN_OTHERS)
            self.loo_mean[(fid, name)] = base.reindex(self.single) - c
            self.n_others[(fid, name)] = n

    def variants(self, fid: str, v: pd.Series, p: pd.DataFrame) -> dict[str, pd.Series]:
        """Variants of values ``v`` (season or one half, indexed by profile)."""
        out = {"V0": v}
        rc = v - self.role.reindex(v.index).map(self.role_mean[fid])
        out["V2"] = rc - self.loo_mean[(fid, "V2")].reindex(v.index)
        out["V3"] = (v - self.fitted[fid].reindex(v.index)) - \
            self.loo_mean[(fid, "V3")].reindex(v.index)
        if fid.startswith("D"):
            for est in ESTIMATES:
                for k in KS:
                    out[f"V1_{est}_k{k}"] = T.possession_scale(
                        v, p[f"{est}__{B}"].reindex(v.index), fid in DEFENDING, k)
        return out


def icc_within_role(v: pd.Series, role: pd.Series, team: pd.Series) -> float:
    return V.icc1(T.role_centre(v, role), team.reindex(v.index))


def league_shift(v: pd.Series, role: pd.Series, league: pd.Series) -> float:
    rc = T.role_centre(v, role)
    m = rc.groupby(league.reindex(rc.index)).mean() / rc.std()
    return float(m.max() - m.min())


def analyze() -> None:  # noqa: C901 - one linear analysis script
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    log("start phase 1.3 analyze")
    pmc, pos, prof = load()
    log("inputs loaded")

    outfield = prof["role_code"] != "GK"
    s900 = prof[f"elig_eligibility_900__{B}"]
    scen = {"conservative": outfield & (s900 == "certainly_eligible"),
            "permissive": outfield & (s900 != "certainly_ineligible") & s900.notna()}
    ids = prof.index[scen["conservative"]]
    single = prof.index[scen["conservative"] & prof["single_team"]]
    role, league = prof["role_code"], prof["league"]
    season_poss = pd.concat([T.exposure_weighted_possession(pmc, pos, c, ["profile_id"])
                             for c in possession_columns()], axis=1)
    rep: dict = {"seed": SEED, "basis": B, "eligibility_scenario": "conservative at 900",
                 "n_conservative": int(len(ids)), "n_single_team": int(len(single)),
                 "proposed_constants_not_approved": {
                     "min_teammates_for_loo_mean": MIN_OTHERS,
                     "redundancy_flag_abs_rho": REDUNDANCY_FLAG,
                     "possession_acceptance": "team ICC must not rise; SB drop <= 0.02"}}

    # ---------------- Reproduction check against Phase 1.2b ------------------------------------
    old = json.loads((reports_dir() / "phase1_2b" / "report.json").read_text("utf-8"))
    team = prof.loc[single, "team_id"]
    team_pos = pos.groupby("team_id")[[f"{e}__{B}" for e in ESTIMATES]].mean()
    repro = {}
    for fid in WP1 + ("D3",):
        v = prof.loc[single, col(fid)]
        got = icc_within_role(v, role, team)
        want = old["team_context"]["features"][col(fid)]["icc_within_role"]
        repro[col(fid)] = {"phase1_2b": want, "recomputed": r(got)}
        if abs(got - want) > 1e-3:
            raise AssertionError(f"ICC for {fid} does not reproduce Phase 1.2b: {got} vs {want}")
        if fid in ("D1", "D2", "D3"):
            for est in ESTIMATES:
                p = team.map(team_pos[f"{est}__{B}"])
                adj = T.possession_scale(v, p, defending=fid != "D1")
                g = icc_within_role(adj, role, team)
                w = old["team_context"]["features"][col(fid)][f"icc_within_role_adjusted_{est}"]
                repro[col(fid)][f"scaled_{est}"] = {"phase1_2b": w, "recomputed": r(g)}
                if abs(g - w) > 1e-3:
                    raise AssertionError(f"scaled ICC for {fid}/{est} does not reproduce")
    rep["reproduction_of_phase1_2b"] = repro
    log("phase 1.2b figures reproduced")

    # ---------------- Season-level variants and their constants -------------------------------
    ctx = Context(prof, ids, single, season_poss)
    for fid in set(WP1) | set(D_FEATS):
        ctx.fit(fid)
    order = pmc.sort_values("dateutc").groupby("profile_id").cumcount() % 2
    h_feats, h_poss = split_features(pmc, order.reindex(pmc.index), pos,
                                     sorted(set(WP1) | set(D_FEATS)))
    h0, h1 = h_feats.xs(0, level="half"), h_feats.xs(1, level="half")
    p0, p1 = h_poss.xs(0, level="half"), h_poss.xs(1, level="half")
    log("odd/even halves computed")

    # Disjoint 900-minute samples (5 repeats), variants computed with the same season constants.
    per_match = pmc[pmc["profile_id"].isin(ids)][["profile_id", "match_id",
                                                  "minutes_mid__regulation"]]
    disjoint = []
    for _ in range(CURVE_REPS):
        smp = V.disjoint_minute_samples(per_match, 900, rng)
        f, p = split_features(pmc, smp[["profile_id", "match_id", "sample"]].rename(
            columns={"sample": "half"}), pos, sorted(set(WP1) | set(D_FEATS)))
        disjoint.append((f.xs(0, level="half"), f.xs(1, level="half"),
                         p.xs(0, level="half"), p.xs(1, level="half")))
    log("disjoint 900-minute samples computed")

    X_loc = pd.concat([T.role_dummies(role.reindex(single)),
                       prof.loc[single, ["C3__regulation", "C4__regulation"]],
                       prof.loc[single, ["C3__regulation", "C4__regulation"]].pow(2)
                       .add_suffix("_sq")], axis=1)
    X_pos = season_poss.reindex(single)[[f"on_ball_share__{B}"]]

    def evaluate(fid: str) -> dict:
        season = ctx.variants(fid, prof.loc[single, col(fid)], season_poss)
        a_var = ctx.variants(fid, h0[col(fid)].reindex(single), p0)
        b_var = ctx.variants(fid, h1[col(fid)].reindex(single), p1)
        dis = [(ctx.variants(fid, a[col(fid)].reindex(single), pa),
                ctx.variants(fid, b[col(fid)].reindex(single), pb))
               for a, b, pa, pb in disjoint]
        raw_rc = T.role_centre(season["V0"], role)
        out = {}
        for name, v in season.items():
            ok = v.dropna().index
            rr = role.reindex(ok)
            rel = V.within_strata(a_var[name].reindex(ok), b_var[name].reindex(ok), rr)
            dj = [V.within_strata(x[name].reindex(ok), y[name].reindex(ok), rr) for x, y in dis]
            rc = T.role_centre(v.reindex(ok), role)
            d = {"n": int(len(ok)),
                 "icc_within_role": r(icc_within_role(v.reindex(ok), role, team)),
                 "sb_odd_even_within_role": r(V.spearman_brown(rel)),
                 "disjoint_900_within_role": r(np.nanmean(dj)),
                 "spearman_with_raw_within_role": r(V.within_strata(
                     v.reindex(ok), season["V0"].reindex(ok), rr)),
                 "league_shift_range_sd": r(league_shift(v.reindex(ok), role, league))}
            if name != "V0":
                if name.startswith("V1"):
                    # Compare in standardised units: the scaled rate has a different spread.
                    z_raw = raw_rc.reindex(ok) / raw_rc.reindex(ok).std()
                    z_var = rc / rc.std()
                else:
                    z_raw, z_var = raw_rc.reindex(ok), rc
                    d["share_of_within_role_variance_removed"] = r(
                        1 - rc.var() / raw_rc.reindex(ok).var())
                d["removed_r2_role_and_location"] = r(T.removed_r2(z_raw, z_var, X_loc))
                d["removed_r2_team_possession"] = r(T.removed_r2(z_raw, z_var, X_pos))
            out[name] = d
        for name in ("V2", "V3"):
            n = ctx.n_others[(fid, name)]
            out[name]["teammates_in_loo_mean"] = {
                "median": int(n.median()), "min": int(n.min()),
                "profiles_below_minimum": int((n < MIN_OTHERS).sum())}
        return out

    rep["wp1_team_context"] = {col(fid): evaluate(fid) for fid in WP1}
    rep["wp1_notes"] = {
        "loo_icc": "After leave-one-out team centring (V2, V3) the team ICC is about "
                   "-1/(teammates) by construction; it is not evidence and is reported only "
                   "for completeness. Compare V2/V3 on reliability, rank retention and what "
                   "is removed.",
        "possession": "Exposure-weighted over each profile's own matches (not the team's "
                      "season mean used in Phase 1.2b); the Phase 1.2b version is reproduced "
                      "separately above.",
        "loo_population": "Teammates are conservative single-team profiles of any role, on "
                          "role-centred values (team x role groups are too small for a "
                          "minimum of 5). Deviation from the scope draft, recorded."}
    log("WP1 variants evaluated")

    # Scenario and basis checks for raw and LOO-centred (V2) ICC.
    chk = {}
    perm_single = prof.index[scen["permissive"] & prof["single_team"]]
    for fid in WP1:
        d = {}
        for lab, idx, basis in (("permissive", perm_single, B),
                                ("actual_basis", single, "actual")):
            v = prof.loc[idx, col(fid, basis)]
            rc = T.role_centre(v, role)
            c, _ = T.loo_team_centre(rc, prof.loc[idx, "team_id"], MIN_OTHERS)
            tm = prof.loc[idx, "team_id"]
            d[lab] = {"icc_raw": r(icc_within_role(v, role, tm)),
                      "icc_loo_centred": r(icc_within_role(c.dropna(), role, tm))}
        chk[col(fid)] = d
    rep["wp1_scenario_and_basis_checks"] = chk

    # Team movers: descriptive only.
    movers = prof.index[scen["conservative"] & ~prof["single_team"]]
    by_team = compute(aggregate(pmc[pmc["profile_id"].isin(movers)].drop(
        columns=["match_id", "player_id", "dateutc"]), ["profile_id", "team_id"]),
        tuple(FEATS[f] for f in WP1))
    mins = aggregate(pmc[pmc["profile_id"].isin(movers)].drop(
        columns=["match_id", "player_id", "dateutc"]), ["profile_id", "team_id"])[
        "minutes_mid__regulation"]
    mv = {"multi_team_conservative_profiles": int(len(movers))}
    for thr in MOVER_MINUTES:
        keep = mins[mins >= thr].reset_index()
        keep = keep.sort_values("minutes_mid__regulation", ascending=False) \
            .groupby("profile_id").head(2)
        two = keep.groupby("profile_id").filter(lambda g: len(g) == 2)
        res = {"profiles": int(two["profile_id"].nunique())}
        if res["profiles"] >= 5:
            for fid in WP1:
                rc_single = T.role_centre(prof.loc[single, col(fid)], role)
                team_mean = rc_single.groupby(prof.loc[single, "team_id"]).mean()
                dp, dt = [], []
                for pid, g in two.groupby("profile_id"):
                    ta, tb = g["team_id"].tolist()
                    va = by_team.loc[(pid, ta), col(fid)]
                    vb = by_team.loc[(pid, tb), col(fid)]
                    if ta in team_mean.index and tb in team_mean.index:
                        dp.append(vb - va)
                        dt.append(team_mean[tb] - team_mean[ta])
                dp_s, dt_s = pd.Series(dp), pd.Series(dt)
                slope = float((dp_s * dt_s).sum() / (dt_s ** 2).sum()) if len(dp) > 2 else None
                res[col(fid)] = {"n": len(dp), "spearman_change_player_vs_team":
                                 r(V.spearman(dp_s, dt_s)), "slope_through_origin": r(slope)}
        mv[f"min_{thr}_minutes_at_each_team"] = res
    rep["wp1_team_movers_exploratory"] = mv
    log("team movers done")

    # ---------------- WP2: possession estimate ------------------------------------------------
    dist = {}
    for e in ESTIMATES:
        tm_ = pos[f"{e}__{B}"]
        ts_ = team_pos[f"{e}__{B}"]
        dist[e] = {"team_match_sd": r(tm_.std()), "team_match_range": [r(tm_.min()), r(tm_.max())],
                   "team_season_sd": r(ts_.std()),
                   "team_season_range": [r(ts_.min()), r(ts_.max())],
                   "own_factor_range_team_season": [r(0.5 / ts_.max()), r(0.5 / ts_.min())],
                   "opp_factor_range_team_season": [r(0.5 / (1 - ts_.min())),
                                                    r(0.5 / (1 - ts_.max()))],
                   "profile_exposure_weighted_sd": r(season_poss[f"{e}__{B}"]
                                                     .reindex(ids).std())}
    dist["team_level_spearman_between_estimates"] = r(V.spearman(
        team_pos[f"pass_share__{B}"], team_pos[f"on_ball_share__{B}"]))
    wp2 = {"distribution": dist, "features": {}}
    for fid in D_FEATS:
        ev = rep["wp1_team_context"].get(col(fid)) or evaluate(fid)
        raw = ev["V0"]
        res = {"raw": {k: raw[k] for k in ("icc_within_role", "sb_odd_even_within_role")}}
        for est in ESTIMATES:
            for k in KS:
                v = ev[f"V1_{est}_k{k}"]
                d_icc = v["icc_within_role"] - raw["icc_within_role"]
                d_sb = v["sb_odd_even_within_role"] - raw["sb_odd_even_within_role"]
                res[f"{est}_k{k}"] = {
                    "icc_within_role": v["icc_within_role"],
                    "sb_odd_even_within_role": v["sb_odd_even_within_role"],
                    "spearman_with_raw_within_role": v["spearman_with_raw_within_role"],
                    "icc_change": r(d_icc), "sb_change": r(d_sb),
                    "meets_proposed_criteria": bool(d_icc <= 0 and d_sb >= -0.02)}
        wp2["features"][col(fid)] = res
    rep["wp2_possession"] = wp2
    log("WP2 possession done")

    # ---------------- WP3: redundancy ----------------------------------------------------------
    wp3 = {}
    for basis in ("regulation", "actual"):
        cols_ = [col(f.fid, basis) for f in STYLE] + (
            ["C3__regulation", "C4__regulation"] if basis == B else [])
        m = T.within_role_matrix(prof.loc[ids, cols_], role)
        wp3[basis] = {"flagged_pairs": [[a, b, r(x)] for a, b, x in
                                        T.flag_pairs(m, REDUNDANCY_FLAG)],
                      "matrix": {a: {b: r(m.loc[a, b], 3) for b in cols_} for a in cols_}}
        if basis == B:
            wp3["mechanical_pairs"] = {f"{a}~{b}": r(m.loc[col(a), col(b)])
                                       for a, b in MECHANICAL}
            wp3["max_abs_rho_per_feature"] = {
                c: r(m.loc[c].drop(c).abs().max()) for c in cols_}
    for a, b in (("A1", "A1nd"), ("A5", "A5nd"), ("D2", "D2nd")):
        wp3[f"{a}~{b}"] = r(V.within_strata(prof.loc[ids, col(a)], prof.loc[ids, col(b)],
                                            role.reindex(ids)))
    rep["wp3_redundancy"] = wp3
    log("WP3 redundancy done")

    # ---------------- WP4: fixed-set reliability curve and positional uncertainty -------------
    per_match_all = pmc[pmc["profile_id"].isin(prof.index[outfield])][
        ["profile_id", "match_id", "minutes_mid__regulation"]]
    tot = per_match_all.groupby("profile_id")["minutes_mid__regulation"].sum()
    fixed = tot.index[tot >= FIXED_SET_MINUTES]
    fixed_pm = per_match_all[per_match_all["profile_id"].isin(fixed)]
    curve = {"fixed_set_rule": f"outfield profiles with >= {FIXED_SET_MINUTES} midpoint "
                               "regulation minutes", "fixed_set_profiles": int(len(fixed)),
             "fixed_set_roles": role.reindex(fixed).value_counts().to_dict(), "targets": {}}
    for target in CURVE_TARGETS:
        per_feat = {f.fid: [] for f in STYLE}
        ns, first = [], None
        for rep_i in range(CURVE_REPS):
            smp = V.disjoint_minute_samples(fixed_pm, target, rng)
            sub = pmc.merge(smp[["profile_id", "match_id", "sample"]],
                            on=["profile_id", "match_id"])
            h = aggregate(sub.drop(columns=P12.DROP).rename(columns={"sample": "half"}),
                          ["profile_id", "half"])
            f = compute(h, STYLE)
            a, b = f.xs(0, level="half"), f.xs(1, level="half")
            ns.append(len(a))
            if rep_i == 0:
                first = (a, b)
            for fe in STYLE:
                per_feat[fe.fid].append(V.within_strata(a[col(fe.fid)], b[col(fe.fid)],
                                                        role.reindex(a.index)))
        means = {k: float(np.nanmean(v)) for k, v in per_feat.items()}
        vals = np.array(list(means.values()))
        a, b = first
        boot = []
        idx = a.index.to_numpy()
        for _ in range(N_BOOT):
            s = rng.choice(idx, size=len(idx), replace=True)
            rr = pd.Series(role.reindex(s).to_numpy())
            meds = [V.within_strata(pd.Series(a.loc[s, col(fe.fid)].to_numpy()),
                                    pd.Series(b.loc[s, col(fe.fid)].to_numpy()), rr)
                    for fe in STYLE]
            boot.append(np.nanmedian(meds))
        curve["targets"][str(target)] = {
            "profiles_min_over_repeats": int(min(ns)),
            "median": r(np.median(vals)), "median_95_interval_rep0": [
                r(q) for q in np.nanquantile(boot, [0.025, 0.975])],
            "features_ge_0.7": int((vals >= 0.7).sum()),
            "features_ge_0.8": int((vals >= 0.8).sum()),
            "per_feature": {col(k): r(v) for k, v in means.items()},
            "phase1_2b_unfixed_median": r(np.median([
                v for k, v in old["stability_by_minutes_within_role"][str(target)].items()
                if k != "n_profiles"]))}
        log(f"fixed-set curve {target} done")
    rep["wp4_fixed_set_reliability_curve"] = curve

    depth = prof.loc[ids, "C3__regulation"]
    near = T.nearest_role(depth, role)
    own = role.reindex(ids)
    other = (near != own) & near.notna()
    cross = pd.crosstab(own, near)
    medians = depth.groupby(own).median()
    rep["wp4_positional_uncertainty"] = {
        "rule": "team-relative depth (C3) nearer another coarse role's median depth than the "
                "profile's own role median (conservative profiles); descriptive, not a label",
        "role_median_depth": {k: r(v) for k, v in medians.items()},
        "profiles_nearer_other_role": int(other.sum()),
        "share_nearer_other_role": r(other.mean()),
        "share_by_role": other.groupby(own).mean().round(4).to_dict(),
        "share_by_league": other.groupby(league.reindex(ids)).mean().round(4).to_dict(),
        "role_by_nearest_role_counts": {k: {c: int(x) for c, x in row.items()}
                                        for k, row in cross.iterrows()},
        "location_missing": int(depth.isna().sum())}
    log("WP4 done")

    rep["memory"] = P12.MEM_LOG
    rep["runtime_seconds"] = round(time.time() - t0, 1)
    out = reports_dir() / "phase1_3"
    out.mkdir(parents=True, exist_ok=True)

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
        if isinstance(o, float) and np.isnan(o):
            return None
        return o

    (out / "report.json").write_text(json.dumps(conv(rep), indent=2), encoding="utf-8")
    log("report written")
    print("STAGE analyze DONE", flush=True)


if __name__ == "__main__":
    analyze()
