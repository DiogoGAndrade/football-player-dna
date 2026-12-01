# ruff: noqa: E501, E402, B905  (one-off metadata audit; long lines kept for readability)
"""Metadata-only audit of candidate-gallery sizes for the Phase 3 protocol draft (WP8-1 review, 2026-11-19).
NO distances, NO similarity, NO neighbour lists: only role, team, league, player id, width class and minutes.
Usage: python scripts/audit_phase3_galleries.py [output.json]   (default reports/phase3_gallery_audit/gallery_audit.json)
"""
import json
import sys
import warnings

warnings.filterwarnings("ignore")
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
import run_wp7 as X

ctx = X.Ctx()
a, H = ctx.attrs, ctx.H
single = ctx.Q[a.loc[ctx.Q, "single"].to_numpy()]
n = len(single)
role = a.loc[single, "role"].to_numpy()
team = a.loc[single, "team"].to_numpy()
league = a.loc[single, "league"].to_numpy()
player = a.loc[single, "player"].to_numpy()
print("population", n)

base_ok = (team[:, None] != team[None, :]) & (player[:, None] != player[None, :])   # teammates and same person out
same_role = role[:, None] == role[None, :]


def tertile(minutes: pd.Series, groups: np.ndarray) -> np.ndarray:
    out = np.zeros(len(minutes), dtype=int)
    for g in np.unique(groups):
        idx = np.where(groups == g)[0]
        r = minutes.iloc[idx].rank(method="first")
        out[idx] = np.minimum(2, ((r - 1) * 3 / len(idx)).astype(int))
    return out


def bins(m):
    m = np.asarray(m)
    return {"n": int(len(m)), "min": int(m.min()), "p05": float(np.percentile(m, 5)), "median": float(np.median(m)),
            "p95": float(np.percentile(m, 95)), "max": int(m.max()),
            "share_le5": round(float((m <= 5).mean()), 4), "share_6_10": round(float(((m > 5) & (m <= 10)).mean()), 4),
            "share_11_20": round(float(((m > 10) & (m <= 20)).mean()), 4),
            "share_21_50": round(float(((m > 20) & (m <= 50)).mean()), 4), "share_gt50": round(float((m > 50).mean()), 4)}


def chance(m, k):
    """Exact expected overlap fraction for two independent uniform k-subsets of an m-pool = k/m (needs m >= k);
    for m < k the lists are both the whole pool: overlap fraction = m/k with certainty."""
    m = np.asarray(m, float)
    return np.where(m >= k, k / np.maximum(m, 1), np.where(m > 0, 1.0, np.nan))


out = {"population": int(n)}

# ---- season-level covariates (identical pool in both directions) -----------------------------------
sw = X.season_width(ctx).reindex(single).to_numpy()
mins = ctx.prof["minutes_mid__regulation"].reindex(single)
ten = tertile(mins, role)
designs = {
    "G_role": same_role,
    "G_role_width": same_role & (sw[:, None] == sw[None, :]),
    "G_role_tertile": same_role & (ten[:, None] == ten[None, :]),
    "G_role_width_tertile (G-ctx)": same_role & (sw[:, None] == sw[None, :]) & (ten[:, None] == ten[None, :]),
    "G_role_league (league-restricted)": same_role & (league[:, None] == league[None, :]),
    "G_role_width_league": same_role & (sw[:, None] == sw[None, :]) & (league[:, None] == league[None, :]),
}
out["season_level_pools"] = {}
for name, M in designs.items():
    m = (M & base_ok).sum(axis=1)
    out["season_level_pools"][name] = {**bins(m), "mean_chance_overlap_k5": round(float(np.nanmean(chance(m, 5))), 4),
                                        "mean_chance_overlap_k10": round(float(np.nanmean(chance(m, 10))), 4),
                                        "mean_chance_overlap_k20": round(float(np.nanmean(chance(m, 20))), 4),
                                        "share_pool_lt_k5": round(float((m < 5).mean()), 4),
                                        "share_pool_lt_k10": round(float((m < 10).mean()), 4),
                                        "share_pool_lt_k20": round(float((m < 20).mean()), 4)}
Mctx = designs["G_role_width_tertile (G-ctx)"] & base_ok
mctx = Mctx.sum(axis=1)
cov = {}
for lg in sorted(set(league)):
    for ro in ("DF", "MD", "FW"):
        sel = (league == lg) & (role == ro)
        cov[f"{lg}|{ro}"] = {"queries": int(sel.sum()), "median_pool": float(np.median(mctx[sel])), "min_pool": int(mctx[sel].min()),
                              "share_le10": round(float((mctx[sel] <= 10).mean()), 3)}
out["G_ctx_coverage_by_query_league_role"] = cov
out["G_ctx_by_role"] = {ro: bins(mctx[role == ro]) for ro in ("DF", "MD", "FW")}
out["G_ctx_cell_sizes_before_exclusions"] = pd.Series(
    [f"{r}|{w}|{t}" for r, w, t in zip(role, sw, ten)]).value_counts().sort_index().to_dict()

# ---- half-level covariates (DEV-1 style): pools can differ between the two directions -------------
def half_cov(h):
    Hh = H.xs(h, level="half").reindex(single)
    c4 = Hh["C4"]
    thr = c4.groupby(a.loc[single, "role"].to_numpy()).median()
    wid = np.where(c4.to_numpy() >= pd.Series(role).map(thr).to_numpy(), "wide", "central")
    return wid, tertile(Hh["minutes_lo"], role)


w0, t0 = half_cov(0)
w1, t1 = half_cov(1)
out["class_changes_between_halves"] = {"width_changed": round(float((w0 != w1).mean()), 4),
                                       "tertile_changed": round(float((t0 != t1).mean()), 4),
                                       "either_changed": round(float(((w0 != w1) | (t0 != t1)).mean()), 4)}
# list A: query half 0, candidates half 1 ; list B: query half 1, candidates half 0
PA = same_role & (w0[:, None] == w1[None, :]) & (t0[:, None] == t1[None, :]) & base_ok       # query class half0 vs cand class half1
PB = same_role & (w1[:, None] == w0[None, :]) & (t1[:, None] == t0[None, :]) & base_ok
mA, mB, c = PA.sum(axis=1), PB.sum(axis=1), (PA & PB).sum(axis=1)
differ = (PA != PB).any(axis=1)
half_res = {"share_queries_with_different_pools_A_vs_B": round(float(differ.mean()), 4),
            "poolA": bins(mA), "poolB": bins(mB), "intersection": bins(c),
            "mean_jaccard_pools": round(float(np.mean(c / np.maximum(1, mA + mB - c))), 4)}
for k in (5, 10, 20):
    valid = (mA >= k) & (mB >= k)
    e0 = np.where(valid, c * k / np.maximum(1, mA * mB), np.nan)           # exact: sum_j (k/mA)(k/mB) over common candidates, / k
    omax = np.minimum(k, c) / k
    half_res[f"k{k}"] = {"valid_queries_pool>=k_both": int(valid.sum()),
                         "mean_exact_chance_overlap_fraction": round(float(np.nanmean(e0)), 4),
                         "mean_fixed_gallery_formula_k_over_mA": round(float(np.nanmean(np.where(valid, k / np.maximum(1, mA), np.nan))), 4),
                         "mean_max_attainable_overlap": round(float(np.nanmean(np.where(valid, omax, np.nan))), 4),
                         "share_valid_with_max_attainable_lt_1": round(float((omax[valid] < 1).mean()), 4)}
out["half_level_pools_DEV1_style"] = half_res

# ---- sanity: identity exclusions -------------------------------------------------------------------
out["identity_checks"] = {
    "self_in_any_pool": bool(np.diag(designs["G_role"] & base_ok).any()),
    "same_person_pairs_in_population": int(((player[:, None] == player[None, :]) & ~np.eye(n, dtype=bool)).sum() // 2),
    "teammate_in_G_ctx": bool(((team[:, None] == team[None, :]) & Mctx).any()),
    "pool_symmetry_season_level": bool((Mctx == Mctx.T).all()),
}
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "reports" / "phase3_gallery_audit" / "gallery_audit.json"
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
print("done")
