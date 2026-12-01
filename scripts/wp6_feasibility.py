"""WP6 Stage 0 pre-check: split feasibility and missingness (descriptive only).

Requested at the Gate 2 review (2026-11-15), before the WP6 protocol is frozen. Counts of
profiles, minutes and matches per split half, per-half feature missingness, denominators, ties,
and the variance share each feature block receives under the proposed weighting.

**No player-to-player distance, retrieval score, ranking, nearest neighbour or similarity is
computed.** Nothing here depends on retrieval performance. Reads Phase 1.2b tables only; never
loads events. Writes reports/phase2_feasibility/feasibility.json (aggregates only: no player,
profile or team identifiers). Success is marked by "STAGE feasibility DONE".

Usage:  python -u scripts/wp6_feasibility.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_phase1_3 as A13  # noqa: E402
import analyze_phase1_3_addendum as AD  # noqa: E402
import build_phase1_2b as P12  # noqa: E402

from fpdna.features.compute import aggregate, compute  # noqa: E402
from fpdna.paths import reports_dir  # noqa: E402

B = "regulation"
SEED_BASE = 20261120
N_RANDOM = 20
MINUTES = (300, 360, 400, 450, 500, 600)
MATCHES = (0, 3, 4, 5)
PRIMARY_MIN, PRIMARY_MATCHES = 450, 4
FOLDED = AD.FOLDED
BLOCKS = {
    "A_action_mix": ["A1", "A2", "A3", "A5", "A6"],
    "B_passing": ["B1", "B2", "B3", "B4", "B6", "B7", "B8"],
    "C_location": FOLDED + ["C3", "C4", "C5"],
    "D_volume": ["D1", "D2"],
}
PRIMARY = sum(BLOCKS.values(), [])
SENS = ["A5nd", "D2nd", "D3", "D5", "D6"] + AD.GRID
DENOM = {"A1": "act", "A2": "act", "A3": "act", "A5": "act", "A6": "act", "A5nd": "act_no_duel",
         "B1": "nc_pass_coord", "B2": "nc_pass_coord", "B6": "nc_pass_coord",
         "B7": "nc_pass_coord", "B3": "pass", "B4": "pass", "B8": "pass", "C5": "act_coord",
         **{c: "act_coord" for c in FOLDED + AD.GRID}}
r = P12.r
log = P12.log


def half_features(pmc: pd.DataFrame, labels: np.ndarray, locs: pd.DataFrame) -> pd.DataFrame:
    """Features, denominators, minutes, matches and T03-qualifying matches per (profile, half)."""
    sub = pmc.assign(half=labels)
    agg = aggregate(sub.drop(columns=P12.DROP), ["profile_id", "half"])
    f = AD.add_folded(compute(agg, AD.COMPUTED))
    for d in set(DENOM.values()):
        f[f"den_{d}"] = agg[f"{d}__{B}"]
    f["minutes_lo"] = agg[f"minutes_lo__{B}"]
    f["minutes_hi"] = agg[f"minutes_hi__{B}"]
    f["matches"] = sub.groupby(["profile_id", "half"]).size()
    lq = locs.merge(sub[["match_id", "player_id", "profile_id", "half"]],
                    on=["match_id", "player_id"])
    lh = lq.groupby(["profile_id", "half"])[["D", "C"]].agg(["mean", "size"])
    f[AD.col("C3")] = lh[("D", "mean")]
    f[AD.col("C4")] = lh[("C", "mean")]
    f["t03_matches"] = lh[("D", "size")].reindex(f.index).fillna(0)
    return f


def per_half(f: pd.DataFrame, field: str, ids: pd.Index) -> pd.DataFrame:
    return pd.DataFrame({h: f[field].xs(h, level="half").reindex(ids) for h in (0, 1)})


def qualifies(f: pd.DataFrame, ids: pd.Index, minutes: float, matches: int,
              field: str = "minutes_lo") -> pd.Series:
    m = per_half(f, field, ids).fillna(0)
    n = per_half(f, "matches", ids).fillna(0)
    return ((m >= minutes) & (n >= matches)).all(axis=1)


def odd_even(pmc: pd.DataFrame) -> np.ndarray:
    order = pmc.sort_values(["dateutc", "match_id"]).groupby("profile_id").cumcount() % 2
    return order.reindex(pmc.index).to_numpy()


def temporal(pmc: pd.DataFrame) -> np.ndarray:
    s = pmc.sort_values(["dateutc", "match_id"])
    m = s[f"minutes_lo__{B}"].astype(float)
    cum_before = m.groupby(s["profile_id"]).cumsum() - m
    total = m.groupby(s["profile_id"]).transform("sum")
    return (cum_before >= total / 2).astype(int).reindex(pmc.index).to_numpy()


def random_split(pmc: pd.DataFrame, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    key = pd.Series(rng.random(len(pmc)), index=pmc.index)
    order = key.groupby(pmc["profile_id"]).rank(method="first").astype(int) % 2
    return order.reindex(pmc.index).to_numpy()


def rank_z_ref(ref: pd.Series, role: pd.Series) -> pd.Series:
    """Mid-rank normal scores within role, fitted and applied on the same (reference) half."""
    from statistics import NormalDist
    inv = np.vectorize(NormalDist().inv_cdf)
    out = pd.Series(np.nan, index=ref.index)
    for _, idx in ref.groupby(role.reindex(ref.index)).groups.items():
        v = ref.loc[idx].dropna()
        u = v.rank(method="average") / (len(v) + 1)
        out.loc[v.index] = inv(u.to_numpy())
    return out


def main() -> None:  # noqa: C901 - one linear audit script
    t0 = time.time()
    log("start wp6 feasibility")
    pmc, _pos, prof = A13.load()
    locs = pd.read_parquet(P12.inter_dir() / "location_30min_15act.parquet")
    locs = locs.drop(columns=[c for c in ("team_id", "profile_id") if c in locs.columns])
    log("inputs loaded")

    outfield = prof["role_code"] != "GK"
    cons = outfield & (prof[f"elig_eligibility_900__{B}"] == "certainly_eligible")
    perm = outfield & prof[f"elig_eligibility_900__{B}"].isin(
        ["certainly_eligible", "uncertain"])
    ids = prof.index[cons]
    role, league = prof["role_code"], prof["league"]
    rep: dict = {
        "status": "descriptive Stage 0 pre-check; no distances, retrieval or similarity",
        "basis": B, "n_conservative": int(len(ids)),
        "eligibility_states_900": prof.loc[outfield, f"elig_eligibility_900__{B}"]
        .value_counts().to_dict(),
    }

    # ---- 1. Players with more than one profile -------------------------------------------
    n_prof = prof.loc[outfield].groupby("player_id").size()
    multi_players = n_prof.index[n_prof > 1]
    in_cons = prof.loc[ids].groupby("player_id").size()
    multi_cons = in_cons.index[in_cons > 1]
    pairs = (prof.loc[ids][prof.loc[ids, "player_id"].isin(multi_cons)]
             .groupby("player_id")["league"].apply(lambda s: " + ".join(sorted(s))))
    rep["multiple_profiles"] = {
        "outfield_players_with_2plus_profiles": int(len(multi_players)),
        "outfield_profiles_belonging_to_them": int(prof.loc[outfield, "player_id"]
                                                   .isin(multi_players).sum()),
        "conservative_players_with_2plus_conservative_profiles": int(len(multi_cons)),
        "conservative_profiles_belonging_to_them": int(
            prof.loc[ids, "player_id"].isin(multi_cons).sum()),
        "conservative_profiles_whose_player_has_another_outfield_profile": int(
            prof.loc[ids, "player_id"].isin(multi_players).sum()),
        "league_pairs_among_conservative": pairs.value_counts().to_dict(),
        "max_profiles_per_player": int(n_prof.max()),
    }
    rep["multi_team_conservative_profiles"] = int((~prof.loc[ids, "single_team"]).sum())
    log("identity counts done")

    # ---- 2. Split feasibility --------------------------------------------------------------
    oe = half_features(pmc, odd_even(pmc), locs)
    q_primary = qualifies(oe, ids, PRIMARY_MIN, PRIMARY_MATCHES)
    q_hi = qualifies(oe, ids, PRIMARY_MIN, PRIMARY_MATCHES, "minutes_hi")
    feas = q_primary.index[q_primary]
    rep["odd_even"] = {
        "qualifying": int(q_primary.sum()),
        "excluded": int((~q_primary).sum()),
        "uncertain_fail_on_lower_pass_on_upper_bound": int((~q_primary & q_hi).sum()),
        "by_league": q_primary.groupby(league.reindex(ids)).agg(["sum", "size"])
        .rename(columns={"sum": "qualifying", "size": "conservative"}).to_dict("index"),
        "by_role": q_primary.groupby(role.reindex(ids)).agg(["sum", "size"])
        .rename(columns={"sum": "qualifying", "size": "conservative"}).to_dict("index"),
        "by_league_role_qualifying": {f"{lg}|{ro}": int(v) for (lg, ro), v in q_primary.groupby(
            [league.reindex(ids), role.reindex(ids)]).sum().items()},
        "by_league_role_retained_share_min": r(float(q_primary.groupby(
            [league.reindex(ids), role.reindex(ids)]).mean().min())),
    }
    mins = per_half(oe, "minutes_lo", ids)
    nm = per_half(oe, "matches", ids)
    rep["odd_even"]["smaller_half_minutes_lo_quantiles"] = {
        str(q): r(float(mins.min(axis=1).quantile(q))) for q in (0, 0.05, 0.25, 0.5, 0.75)}
    rep["odd_even"]["smaller_half_matches_quantiles"] = {
        str(q): r(float(nm.min(axis=1).quantile(q))) for q in (0, 0.05, 0.25, 0.5)}
    exc = ids[~q_primary]
    rep["odd_even"]["excluded_profile"] = {
        "binding_minutes_only": int(((mins.loc[exc].min(axis=1) < PRIMARY_MIN)
                                     & (nm.loc[exc].min(axis=1) >= PRIMARY_MATCHES)).sum()),
        "binding_matches_only": int(((mins.loc[exc].min(axis=1) >= PRIMARY_MIN)
                                     & (nm.loc[exc].min(axis=1) < PRIMARY_MATCHES)).sum()),
        "by_role": role.reindex(exc).value_counts().to_dict(),
        "by_league": league.reindex(exc).value_counts().to_dict(),
        "multi_team": int((~prof.loc[exc, "single_team"]).sum()),
        "total_minutes_lo_median": r(float(prof.loc[exc, f"minutes_lo__{B}"].median())),
        "total_minutes_lo_median_retained": r(float(prof.loc[feas, f"minutes_lo__{B}"].median())),
    }
    grid = {}
    for m in MINUTES:
        for k in MATCHES:
            grid[f"{m}min_{k}matches"] = int(qualifies(oe, ids, m, k).sum())
    rep["odd_even"]["alternative_minimums"] = grid
    rep["odd_even"]["alternative_minimums_by_role_at"] = {
        f"{m}min_4matches": qualifies(oe, ids, m, 4).groupby(role.reindex(ids)).sum().to_dict()
        for m in (300, 400, 450, 600)}
    # Permissive scenario at the primary rule.
    pids = prof.index[perm]
    rep["odd_even"]["permissive_qualifying"] = int(
        qualifies(oe, pids, PRIMARY_MIN, PRIMARY_MATCHES).sum())
    log("odd/even feasibility done")

    tf = half_features(pmc, temporal(pmc), locs)
    rep["temporal"] = {"qualifying": int(qualifies(tf, ids, PRIMARY_MIN, PRIMARY_MATCHES).sum()),
                       "qualifying_300min_4matches": int(qualifies(tf, ids, 300, 4).sum())}
    rnd_q = []
    always = pd.Series(True, index=ids)
    for i in range(1, N_RANDOM + 1):
        rf = half_features(pmc, random_split(pmc, SEED_BASE + i), locs)
        q = qualifies(rf, ids, PRIMARY_MIN, PRIMARY_MATCHES)
        rnd_q.append(int(q.sum()))
        always &= q
    rep["random_20"] = {"qualifying_min": min(rnd_q), "qualifying_median": float(np.median(rnd_q)),
                        "qualifying_max": max(rnd_q),
                        "qualifying_in_every_repeat": int(always.sum()),
                        "odd_even_qualifiers_qualifying_in_every_repeat":
                            int(always.reindex(feas).sum())}
    log("temporal and random feasibility done")

    # ---- 3. Identity and team structure in the feasible set ---------------------------------
    pf = prof.loc[feas]
    n_in_feas = pf.groupby("player_id").size()
    single = pf.index[pf["single_team"]]
    team_sizes = pf.loc[single].groupby("team_id").size()
    tr = pf.loc[single].groupby(["team_id", "role_code"]).size()
    rep["feasible_set_structure"] = {
        "players_with_2_profiles": int((n_in_feas > 1).sum()),
        "profiles_belonging_to_them": int(pf["player_id"].isin(n_in_feas.index[n_in_feas > 1])
                                          .sum()),
        "multi_team_profiles": int((~pf["single_team"]).sum()),
        "single_team_profiles": int(len(single)),
        "teams": int(len(team_sizes)),
        "teammates_gallery_size_quantiles": {str(q): r(float(team_sizes.quantile(q)))
                                             for q in (0, 0.1, 0.5, 0.9, 1)},
        "team_role_cells_with_3plus": int((tr >= 3).sum()),
        "team_role_cells_total": int(len(tr)),
        "single_team_profiles_in_cells_with_3plus": int(tr[tr >= 3].sum()),
    }
    log("structure done")

    # ---- 4. Missingness, denominators, ties ---------------------------------------------------
    miss, den_low, zeros, varz = {}, {}, {}, {}
    for c in PRIMARY + SENS:
        v = per_half(oe, AD.col(c), feas)
        miss[c] = {f"half{h}": int(v[h].isna().sum()) for h in (0, 1)}
        zeros[c] = r(float((v == 0).to_numpy().mean()))
        if c in DENOM:
            d = per_half(oe, f"den_{DENOM[c]}", feas)
            den_low[c] = {"min": int(d.min().min()), "below_30": int((d < 30).sum().sum()),
                          "zero": int((d == 0).sum().sum())}
    for h in (0, 1):
        for c in PRIMARY:
            v = oe[AD.col(c)].xs(h, level="half").reindex(feas)
            sd = v.groupby(role.reindex(feas)).std()
            varz.setdefault(c, []).append(r(float(sd.min())))
    t03 = per_half(oe, "t03_matches", feas)
    rep["missingness_odd_even_feasible"] = {
        "missing_cells_by_feature": miss,
        "denominators": den_low,
        "share_exact_zero_values": zeros,
        "min_within_role_sd_half0_half1": varz,
        "t03_qualifying_matches_per_half_quantiles": {
            str(q): r(float(t03.min(axis=1).quantile(q))) for q in (0, 0.01, 0.05, 0.5)},
        "halves_without_t03_match": int((t03 == 0).sum().sum()),
        "unreliable_exposure_profiles": int(prof.loc[feas, "elig_any_unreliable_exposure"].sum()),
    }
    for name, (m, k) in {"300min_4matches": (300, 4), "eligible600_300min_4matches": (300, 4)}\
            .items():
        if name.startswith("eligible600"):
            e600 = outfield & (prof[f"elig_eligibility_600__{B}"] == "certainly_eligible")
            idx = prof.index[e600]
        else:
            idx = ids
        fz = qualifies(oe, idx, m, k)
        fz = fz.index[fz]
        rep["missingness_odd_even_feasible"][f"sensitivity_{name}"] = {
            "profiles": int(len(fz)),
            "missing_cells_primary": int(sum(per_half(oe, AD.col(c), fz).isna().sum().sum()
                                             for c in PRIMARY)),
            "share_denominator_cells_below_30": {
                c: int((per_half(oe, f"den_{DENOM[c]}", fz) < 30).sum().sum())
                for c in PRIMARY if c in DENOM},
        }
    log("missingness done")

    # ---- 5. Block weighting check (variances only, reference half 0) ------------------------
    Z = pd.DataFrame({c: rank_z_ref(oe[AD.col(c)].xs(0, level="half").reindex(feas), role)
                      for c in PRIMARY})
    var = Z.var(ddof=0)
    w = {c: 0.25 / len(cols) for cols in BLOCKS.values() for c in cols}
    total_w = sum(w[c] * var[c] for c in PRIMARY)
    total_u = float(var.sum())
    rep["block_weight_check_reference_half0"] = {
        "column_variance_min_max": [r(float(var.min())), r(float(var.max()))],
        "trace_share_equal_block_weights": {
            b: r(sum(w[c] * var[c] for c in cols) / total_w) for b, cols in BLOCKS.items()},
        "trace_share_equal_column_weights": {
            b: r(float(var[cols].sum()) / total_u) for b, cols in BLOCKS.items()},
    }

    # ---- 6. Threshold evidence already measured (re-reported from Phase 1.2b) ---------------
    p12 = json.loads((reports_dir() / "phase1_2b" / "report.json").read_text(encoding="utf-8"))
    spw = p12["set_piece_windows"]
    rep["t08_set_piece_window_primary_features_min_spearman"] = {
        w_: r(min(v[w_]["within_role_spearman"] for k, v in spw.items()
                  if k.split("__")[0] in PRIMARY and w_ in v)) for w_ in ("5s", "10s")}
    rep["t08_set_piece_window_by_feature"] = {
        k.split("__")[0]: {w_: v[w_]["within_role_spearman"] for w_ in ("5s", "10s") if w_ in v}
        for k, v in spw.items() if k.split("__")[0] in PRIMARY + AD.GRID}
    rep["t03_location_qualification_variants"] = p12["location_qualification_variants"]

    rep["runtime_seconds"] = r(time.time() - t0)
    out = reports_dir() / "phase2_feasibility"
    out.mkdir(parents=True, exist_ok=True)
    (out / "feasibility.json").write_text(json.dumps(rep, indent=1, default=str),
                                          encoding="utf-8")
    log("STAGE feasibility DONE")


if __name__ == "__main__":
    main()
