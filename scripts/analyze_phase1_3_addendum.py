"""Phase 1.3 addendum: evidence for three open Gate 1 questions (descriptive only).

Requested at the Gate 1 review (2026-11-13). Feature-level and minutes-level statistics only:
no player-to-player distances, similarity, nearest neighbours, clustering or rankings. Nothing
is adopted and the feature table is not modified.

* AD1 location block: how much of the 3 x 3 grid is depth (C3), width (C4) and side (C5); a
  left/right-folded grid (3 depth bands x {central, wide}); the effective dimension of each
  feature block, and each block's share of total variance under two weightings.
* AD2 individual signal: reliability after removing the teammates' mean (leave-one-out, other
  players' season values, so a player's own data never enters their team mean), next to raw
  reliability, for every candidate feature.
* AD3 D1 raw against on-ball possession-scaled: within-team reliability, and agreement of a
  player's values at two teams (movers) for raw, scaled and team-centred values.

Reads Phase 1.2b outputs only; never loads events. Writes reports/phase1_3/addendum.json
(aggregates only). Success is marked by "STAGE addendum DONE".

Usage:  python -u scripts/analyze_phase1_3_addendum.py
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
import build_phase1_2b as P12  # noqa: E402

from fpdna.features import team_context as T  # noqa: E402
from fpdna.features import validation as V  # noqa: E402
from fpdna.features.compute import (  # noqa: E402
    DUEL_FREE,
    FEATURES,
    GRID_FEATURES,
    aggregate,
    compute,
)
from fpdna.paths import reports_dir  # noqa: E402

SEED = 20261114
B = "regulation"
EST = f"on_ball_share__{B}"
REPS = 5
N_BOOT = 1000
MOVER_MINUTES = (300, 450, 600)
GRID = [f"C1_3x3_{i}{j}" for i in range(3) for j in range(3)]       # i = depth third, j = side
FOLDED = [f"C1f_{i}{k}" for i in range(3) for k in ("c", "w")]      # c = central, w = wide
BLOCKS = {
    "A_action_mix": ["A1", "A2", "A3", "A5", "A6"],
    "B_passing": ["B1", "B2", "B3", "B4", "B6", "B7", "B8"],
    "D_volume": ["D1", "D2"],
}
LOCATION_VARIANTS = {
    "grid3x3_plus_C3_C4_C5": GRID + ["C3", "C4", "C5"],
    "folded_plus_C3_C4_C5": FOLDED + ["C3", "C4", "C5"],
    "C3_C4_C5_only": ["C3", "C4", "C5"],
}
CANDIDATES = (sum(BLOCKS.values(), []) + ["C3", "C4", "C5"] + FOLDED
              + ["A4", "B5", "C2", "D3", "D4", "D5", "D6", "A5nd", "D2nd"])
FEATS = {f.fid: f for f in FEATURES + DUEL_FREE + GRID_FEATURES["3x3"]}
COMPUTED = tuple(FEATS[f] for f in sorted(
    {c for c in CANDIDATES if c in FEATS} | set(GRID)))
r = P12.r
log = P12.log


def col(fid: str) -> str:
    return f"{fid}__{B}"


def add_folded(df: pd.DataFrame) -> pd.DataFrame:
    """Left/right-folded grid: shares share one denominator, so cells can be summed."""
    for i in range(3):
        df[col(f"C1f_{i}c")] = df[col(f"C1_3x3_{i}1")]
        df[col(f"C1f_{i}w")] = df[col(f"C1_3x3_{i}0")] + df[col(f"C1_3x3_{i}2")]
    return df


def group_features(sub: pd.DataFrame, locs: pd.DataFrame, pos: pd.DataFrame,
                   keys: list[str]) -> pd.DataFrame:
    """Features, C3/C4 and on-ball possession per ``keys`` (profile_id plus a split column)."""
    f = compute(aggregate(sub.drop(columns=[c for c in P12.DROP if c not in keys]), keys),
                COMPUTED)
    f = add_folded(f)
    split_cols = ["match_id", "player_id", *[k for k in keys if k != "profile_id"]]
    lq = locs.drop(columns="team_id").merge(sub[split_cols], on=["match_id", "player_id"])
    lh = lq.groupby(keys)[["D", "C"]].mean()
    f[col("C3")], f[col("C4")] = lh["D"], lh["C"]
    f["poss"] = T.exposure_weighted_possession(sub, pos, EST, keys)
    return f


def rank_z_within_role(df: pd.DataFrame, role: pd.Series) -> pd.DataFrame:
    rr = role.reindex(df.index)
    return df.groupby(rr).transform(lambda s: (s.rank() - s.rank().mean()) / s.rank().std())


def participation_ratio(df: pd.DataFrame) -> float:
    ev = np.linalg.eigvalsh(df.fillna(0).corr().to_numpy())
    ev = np.clip(ev, 0, None)
    return float(ev.sum() ** 2 / (ev ** 2).sum())


def r2_on(y: pd.Series, X: pd.DataFrame) -> float:
    m = pd.concat([y.rename("_y"), X], axis=1).dropna()
    A = np.column_stack([np.ones(len(m)), m.drop(columns="_y").to_numpy(float)])
    b, *_ = np.linalg.lstsq(A, m["_y"].to_numpy(float), rcond=None)
    res = m["_y"].to_numpy(float) - A @ b
    return float(1 - res.var() / m["_y"].var(ddof=0))


class TeamCentre:
    """Role-centring and leave-one-out teammate means fitted on season values of other players."""

    def __init__(self, season: pd.DataFrame, role: pd.Series, team: pd.Series):
        self.role, self.team = role, team
        self.role_mean = season.groupby(role.reindex(season.index)).mean()
        rc = season - self.role_mean.reindex(role.reindex(season.index)).set_axis(season.index)
        self.loo = {}
        for c in season.columns:
            centred, _ = T.loo_team_centre(rc[c], team, min_others=A13.MIN_OTHERS)
            self.loo[c] = rc[c] - centred            # mean of the teammates' season values
        self.team_mean = rc.groupby(team.reindex(rc.index)).mean()

    def rc(self, values: pd.Series, c: str) -> pd.Series:
        return values - self.role.reindex(values.index).map(self.role_mean[c])

    def v2(self, values: pd.Series, c: str) -> pd.Series:
        return self.rc(values, c) - self.loo[c].reindex(values.index)


def scaled(v: pd.Series, p: pd.Series) -> pd.Series:
    return T.possession_scale(v, p, defending=False, k=1.0)


def addendum() -> None:  # noqa: C901 - one linear analysis script
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    log("start phase 1.3 addendum")
    pmc, pos, prof = A13.load()
    locs = pd.read_parquet(P12.inter_dir() / "location_30min_15act.parquet")
    log("inputs loaded")

    outfield = prof["role_code"] != "GK"
    cons = outfield & (prof[f"elig_eligibility_900__{B}"] == "certainly_eligible")
    ids = prof.index[cons]
    single = prof.index[cons & prof["single_team"]]
    role = prof["role_code"]
    prof = add_folded(prof.copy())
    season_poss = T.exposure_weighted_possession(pmc, pos, EST, ["profile_id"])
    prof["D1s__regulation"] = scaled(prof[col("D1")], season_poss)
    rep: dict = {"seed": SEED, "basis": B, "population": "conservative at 900 regulation minutes",
                 "n_conservative": int(len(ids)), "n_single_team": int(len(single)),
                 "status": "descriptive evidence for the Gate 1 review; nothing adopted"}

    # ---------------- AD1: location block ------------------------------------------------------
    Z = rank_z_within_role(prof.loc[ids, [col(c) for c in CANDIDATES + GRID]], role)
    Z.columns = [c.split("__")[0] for c in Z.columns]
    Xloc = pd.concat([Z[["C3", "C4", "C5"]], Z[["C3", "C4", "C5"]].pow(2).add_suffix("_sq")],
                     axis=1)
    ad1: dict = {"standardisation": "rank z-score within coarse role (season values)",
                 "grid_index": "C1_3x3_ij: i = depth third (0 own, 2 attacking), j = side "
                               "(0 left, 2 right); folded: c = central (j = 1), w = wide (j = 0+2)",
                 "cell_r2_on_C3_C4_C5_and_squares": {
                     c: r(r2_on(Z[c], Xloc)) for c in GRID + FOLDED},
                 "cell_spearman_with_C3_C4_C5": {
                     c: {k: r(Z[c].corr(Z[k])) for k in ("C3", "C4", "C5")} for c in GRID + FOLDED},
                 "effective_dimension": {}, "variance_share": {}}
    for name, cols_ in {**BLOCKS, **{f"C_{k}": v for k, v in LOCATION_VARIANTS.items()}}.items():
        ad1["effective_dimension"][name] = {"columns": len(cols_),
                                            "participation_ratio": r(participation_ratio(Z[cols_]))}
    for lname, lcols in LOCATION_VARIANTS.items():
        blocks = {**BLOCKS, "C_location": lcols}
        allc = sum(blocks.values(), [])
        pr = {b: participation_ratio(Z[c]) for b, c in blocks.items()}
        ad1["variance_share"][lname] = {
            "total_columns": len(allc),
            "total_participation_ratio": r(participation_ratio(Z[allc])),
            "equal_column_weights": {b: r(len(c) / len(allc)) for b, c in blocks.items()},
            "block_weight_proportional_to_effective_dimension": {
                b: r(pr[b] / sum(pr.values())) for b in blocks}}
    log("AD1 location block done")

    # ---------------- Splits: odd/even and disjoint 900-minute samples ------------------------
    order = pmc.sort_values("dateutc").groupby("profile_id").cumcount() % 2
    splits = [("odd_even", group_features(pmc.assign(half=order.reindex(pmc.index).to_numpy()),
                                          locs, pos, ["profile_id", "half"]))]
    per_match = pmc[pmc["profile_id"].isin(ids)][["profile_id", "match_id",
                                                  "minutes_mid__regulation"]]
    for i in range(REPS):
        smp = V.disjoint_minute_samples(per_match, 900, rng)
        sub = pmc.merge(smp[["profile_id", "match_id", "sample"]].rename(
            columns={"sample": "half"}), on=["profile_id", "match_id"])
        splits.append((f"disjoint_{i}", group_features(sub, locs, pos, ["profile_id", "half"])))
        log(f"disjoint sample {i} done")

    # ---------------- AD2: raw against within-team reliability --------------------------------
    feats = CANDIDATES + ["D1s"]
    season = prof.loc[single, [col(c) for c in feats]]
    tc = TeamCentre(season, role, prof.loc[single, "team_id"])
    rr = role.reindex(single)

    def half_values(f: pd.DataFrame, c: str) -> tuple[pd.Series, pd.Series]:
        out = []
        for h in (0, 1):
            x = f.xs(h, level="half").reindex(single)
            out.append(scaled(x[col("D1")], x["poss"]) if c == "D1s" else x[col(c)])
        return out[0], out[1]

    ad2 = {}
    for c in feats:
        res: dict = {}
        for view in ("raw", "within_team"):
            oe, dj = None, []
            for name, f in splits:
                a, b = half_values(f, c)
                if view == "within_team":
                    a, b = tc.v2(a, col(c)), tc.v2(b, col(c))
                rho = V.within_strata(a, b, rr)
                if name == "odd_even":
                    oe = V.spearman_brown(rho)
                else:
                    dj.append(rho)
            res[view] = {"sb_odd_even_within_role": r(oe),
                         "disjoint_900_within_role": r(float(np.nanmean(dj)))}
        res["team_share_of_reliable_signal_disjoint"] = r(
            1 - res["within_team"]["disjoint_900_within_role"]
            / res["raw"]["disjoint_900_within_role"])
        ad2[c] = res
    rep["ad2_individual_signal"] = {
        "population": "conservative single-team profiles",
        "within_team": "role-centred value minus the leave-one-out mean of teammates' season "
                       "values (other players only; all roles); teammates >= 5 always",
        "team_share_of_reliable_signal_disjoint": "1 - within-team / raw disjoint reliability; "
                                                  "a rough summary, not a variance component",
        "features": ad2}
    log("AD2 individual signal done")

    # ---------------- AD3: D1 raw against scaled, and movers -----------------------------------
    d1 = {k: ad2[k] for k in ("D1", "D1s")}
    d_within = d1["D1s"]["within_team"]["disjoint_900_within_role"] - \
        d1["D1"]["within_team"]["disjoint_900_within_role"]
    ad3: dict = {"within_team_reliability": d1,
                 "within_team_disjoint_change_scaled_minus_raw": r(d_within)}

    movers = prof.index[cons & ~prof["single_team"]]
    sub = pmc[pmc["profile_id"].isin(movers)].assign(stint=lambda d: d["team_id"])
    stints = group_features(sub, locs, pos, ["profile_id", "stint"])
    stints["minutes"] = sub.groupby(["profile_id", "stint"])["minutes_mid__regulation"].sum()
    stints["first_date"] = sub.groupby(["profile_id", "stint"])["dateutc"].min()
    stints[col("D1s")] = scaled(stints[col("D1")], stints["poss"])
    sd = {c: tc.rc(season[col(c)], col(c)).std() for c in feats}
    mv: dict = {"multi_team_conservative_profiles": int(len(movers)),
                "note": "exploratory; moves are not random and samples are small"}
    for thr in MOVER_MINUTES:
        st = stints[stints["minutes"] >= thr].reset_index()
        st = st.sort_values("minutes", ascending=False).groupby("profile_id").head(2)
        st = st.groupby("profile_id").filter(lambda g: len(g) == 2).sort_values(
            ["profile_id", "first_date"])
        st = st[st["stint"].isin(tc.team_mean.index)]
        st = st.groupby("profile_id").filter(lambda g: len(g) == 2)
        n = int(st["profile_id"].nunique())
        res: dict = {"profiles": n}
        if n >= 10:
            st = st.set_index(["profile_id", "stint"])
            pids = st.index.get_level_values(0)
            rl = pd.Series(role.reindex(pids).to_numpy(), index=st.index)
            for c in feats:
                raw_rc = st[col(c)] - rl.map(tc.role_mean[col(c)])
                tm = pd.Series(tc.team_mean[col(c)].reindex(
                    st.index.get_level_values(1)).to_numpy(), index=st.index)
                views = {"raw": raw_rc / sd[c], "team_centred": (raw_rc - tm) / sd[c]}
                out = {}
                for vname, v in views.items():
                    vv = v.reset_index(drop=True)
                    g = pd.Series(pids)
                    first, second = vv.iloc[0::2].to_numpy(), vv.iloc[1::2].to_numpy()
                    out[vname] = {
                        "icc_across_teams": r(V.icc1(vv, g)),
                        "spearman_first_vs_second_team": r(V.spearman(pd.Series(first),
                                                                      pd.Series(second))),
                        "mean_abs_change_sd": r(float(np.mean(np.abs(second - first))))}
                    out[f"_pairs_{vname}"] = (first, second)
                # Paired bootstrap for the ICC difference team-centred minus raw.
                f_r, s_r = out.pop("_pairs_raw")
                f_t, s_t = out.pop("_pairs_team_centred")
                diffs = []
                for _ in range(N_BOOT):
                    k = rng.integers(0, len(f_r), len(f_r))
                    diffs.append(_icc_pairs(f_t[k], s_t[k]) - _icc_pairs(f_r[k], s_r[k]))
                out["icc_difference_team_centred_minus_raw_95"] = [
                    r(q) for q in np.nanquantile(diffs, [0.025, 0.975])]
                res[c] = out
            # D1 scaled against raw, paired.
            a, b = res["D1"]["raw"], res["D1s"]["raw"]
            res["D1_scaled_minus_raw_icc_across_teams"] = r(
                b["icc_across_teams"] - a["icc_across_teams"])
        mv[f"min_{thr}_minutes_at_each_team"] = res
    ad3["movers"] = mv
    rep["ad3_d1_scaling_and_movers"] = ad3
    rep["ad1_location_block"] = ad1
    log("AD3 movers done")

    rep["memory"] = P12.MEM_LOG
    rep["runtime_seconds"] = round(time.time() - t0, 1)
    out_dir = reports_dir() / "phase1_3"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "addendum.json").write_text(json.dumps(_conv(rep), indent=2), encoding="utf-8")
    log("addendum written")
    print("STAGE addendum DONE", flush=True)


def _icc_pairs(a: np.ndarray, b: np.ndarray) -> float:
    """ICC(1) for k pairs (one-way, two measurements per player)."""
    x = np.column_stack([a, b])
    x = x[~np.isnan(x).any(axis=1)]
    k = len(x)
    if k < 3:
        return np.nan
    m = x.mean(axis=1)
    msb = 2 * ((m - x.mean()) ** 2).sum() / (k - 1)
    msw = ((x - m[:, None]) ** 2).sum() / k
    return float((msb - msw) / (msb + msw)) if msb + msw > 0 else np.nan


def _conv(o):
    if isinstance(o, dict):
        return {str(k): _conv(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [_conv(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating | float):
        return None if np.isnan(o) else float(o)
    return o


if __name__ == "__main__":
    addendum()
