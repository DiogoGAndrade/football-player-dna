"""WP7: robustness of identity retrieval (Phase 2b), protocol docs/phase2b_robustness_protocol.md.

Modes:
  --stage0   counts, exposures, cell sizes and missingness only. No distance is computed.
             Writes reports/phase2b_stage0/stage0.json (aggregates only).
  --dryrun   technical dry run of R1-R4 with every feature replaced by noise. Writes only to
             data/interim/phase2b/dryrun.json (ignored by Git). Carries no information about the
             real features.
  --execute  the frozen R1-R4 experiments. REFUSES to run unless configs/wp7_config.json has
             "execution_authorised": true (set only after Diogo's explicit authorisation).

The WP6 representation, preprocessing, distance and inference code are reused unchanged
(scripts/run_wp6.py, src/fpdna/retrieval/). Success is marked by "STAGE <mode> DONE" and a logged
Python exit code 0.

Usage:  python -u scripts/run_wp7.py --stage0 | --dryrun | --execute
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_phase1_3 as A13  # noqa: E402
import build_phase1_2b as P12  # noqa: E402
import run_wp6 as W  # noqa: E402

from fpdna.features import validation as V  # noqa: E402
from fpdna.paths import PROJECT_ROOT, data_dir, reports_dir  # noqa: E402
from fpdna.retrieval import core as C  # noqa: E402
from fpdna.retrieval import inference as I  # noqa: E402
from fpdna.retrieval import wp7 as R  # noqa: E402

CFG7 = json.loads((PROJECT_ROOT / "configs" / "wp7_config.json").read_text(encoding="utf-8"))
CFG6 = W.CFG
log = P12.log
r = P12.r
OUT_INTERIM = data_dir() / "interim" / "phase2b"


# ==============================================================================================
# Setup
# ==============================================================================================
def check_protocols() -> dict:
    blob = subprocess.run(["git", "hash-object", CFG7["protocol_path"]], cwd=PROJECT_ROOT,
                          capture_output=True, text=True, check=True).stdout.strip()
    if blob != CFG7["protocol_git_blob"]:
        raise RuntimeError(f"WP7 protocol changed: {blob} != {CFG7['protocol_git_blob']}")
    return {"wp7_protocol_blob": blob, "wp6_protocol_blob": W.check_protocol()}


def provenance() -> dict:
    """Exact code and configuration versions of this run (recorded in the results file)."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    files = ["scripts/run_wp7.py", "scripts/run_wp6.py", "src/fpdna/retrieval/wp7.py",
             "src/fpdna/retrieval/core.py", "src/fpdna/retrieval/inference.py",
             "configs/wp7_config.json", "configs/wp6_config.json"]
    return {"git_head": git("rev-parse", "HEAD"), "git_branch": git("rev-parse",
                                                                     "--abbrev-ref", "HEAD"),
            "working_tree_clean": git("status", "--porcelain") == "",
            "file_blobs": {f: git("hash-object", f) for f in files},
            "python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__,
            "command": "python -u scripts/run_wp7.py " + " ".join(sys.argv[1:]),
            "seeds": {"bootstrap": CFG7["bootstrap"]["seed"],
                      "r4_split_base": CFG7["r4"]["split_seed_base"],
                      "r4_sample_base": CFG7["r4"]["sample_seed_base"]}}


class Ctx:
    """Data and shared objects for one run."""

    def __init__(self):
        self.pmc, self.pos, self.prof = A13.load()
        locs = pd.read_parquet(P12.inter_dir() / "location_30min_15act.parquet")
        self.locs = locs.drop(columns=[c for c in ("team_id", "profile_id") if c in locs.columns])
        prof = self.prof
        outfield = prof["role_code"] != "GK"
        self.cons = prof.index[outfield & prof["elig_eligibility_900__regulation"].isin(
            CFG6["eligibility"]["state"])]
        self.attrs = W.profile_attrs(prof, self.pmc, self.cons)
        self.teams = pd.Index(sorted(self.attrs.loc[prof.index[outfield], "team"].dropna()
                                     .unique()))
        self.cluster = self.attrs["team"].map(pd.Series(np.arange(len(self.teams)),
                                                        index=self.teams))
        K = I.cluster_counts(len(self.teams), CFG7["bootstrap"]["n"], CFG7["bootstrap"]["seed"])
        self.bs = I.ClusterBootstrap(K)
        self.configs = W.make_configs()
        self.H = W.build_halves(self.pmc, W.odd_even(self.pmc), self.locs, self.pos)
        self.Q = W.qualifying(self.H, self.cons, CFG6["per_half_min_minutes_lo"])
        self.gap = R.gap_labels(self.pmc)
        self.ctl = R.matched_control_labels(self.pmc, self.gap)

    def halves(self, labels: np.ndarray) -> pd.DataFrame:
        keep = labels >= 0
        return W.build_halves(self.pmc[keep], labels[keep], self.locs, self.pos)


def q(x, qs=(0, 0.01, 0.05, 0.25, 0.5, 0.75, 1)) -> dict:
    x = pd.Series(x).dropna()
    return {str(k): r(float(x.quantile(k))) for k in qs}


def season_width(ctx: Ctx) -> pd.Series:
    """Registered R1 definition (sensitivity after DEV-1): season C4 against the role median
    over the 1,492 conservative profiles."""
    c4 = ctx.prof.loc[ctx.cons, "C4__regulation"]
    thr = R.width_thresholds(c4, ctx.prof["role_code"])
    return R.width_class(c4, ctx.prof["role_code"], thr)


def half_width(ctx: Ctx, H: pd.DataFrame, ids: pd.Index, ref_half: int, qry_half: int):
    """DEV-1 (primary): thresholds and gallery classes from the reference half only; the query's
    class from its own query half. A query whose class differs from its own reference-half class
    cannot be scored (its true candidate is outside the cell)."""
    role = ctx.prof["role_code"]
    c4r = H.xs(ref_half, level="half").reindex(ids)["C4"]
    c4q = H.xs(qry_half, level="half").reindex(ids)["C4"]
    thr = R.width_thresholds(c4r, role)
    return R.width_class(c4r, role, thr), R.width_class(c4q, role, thr)


# ==============================================================================================
# Stage 0
# ==============================================================================================
def cell_summary(cells: pd.Series, attrs: pd.DataFrame) -> dict:
    """Sizes of team x role x width cells for single-team profiles (no team identifiers)."""
    a = attrs.loc[cells.index]
    key = pd.DataFrame({"team": a["team"], "role": a["role"], "width": cells,
                        "league": a["league"]})
    sizes = key.groupby(["league", "team", "role", "width"]).size()
    per_profile = key.groupby(["team", "role", "width"])["role"].transform("size")
    valid = per_profile >= CFG7["r1"]["min_cell"]
    out = {
        "single_team_profiles": int(len(key)),
        "cells": int(len(sizes)),
        "cell_size_distribution": {str(k): int(v) for k, v in
                                   sizes.value_counts().sort_index().items()},
        "singleton_cells": int((sizes == 1).sum()),
        "profiles_in_valid_cells": int(valid.sum()),
        "profiles_excluded_singletons": int((~valid).sum()),
        "valid_by_role": key[valid].groupby("role").size().to_dict(),
        "excluded_by_role": key[~valid].groupby("role").size().to_dict(),
        "valid_by_league": key[valid].groupby("league").size().to_dict(),
        "valid_by_role_width": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                key[valid].groupby(["role", "width"]).size().items()},
        "gallery_size_per_valid_profile": q(per_profile[valid]),
        "every_cell_size_by_league_role_width": {
            f"{lg}|{ro}|{wi}": sorted(int(x) for x in g.to_numpy())
            for (lg, ro, wi), g in sizes.groupby(level=["league", "role", "width"])},
    }
    return out


def stage0(ctx: Ctx) -> dict:
    a, prof = ctx.attrs, ctx.prof
    rep: dict = {}
    single_q = ctx.Q[a.loc[ctx.Q, "single"].to_numpy()]

    # ---- R1 ---------------------------------------------------------------------------------
    sw = season_width(ctx)
    r1 = {"population": "WP6 primary: single-team qualifying profiles (odd/even, >= 450 min)",
          "season_definition_sensitivity": cell_summary(sw.loc[single_q], a)}
    hb = {}
    valid_both = pd.Series(True, index=single_q)
    for ref, qry in ((0, 1), (1, 0)):
        gw, qw = half_width(ctx, ctx.H, ctx.Q, ref, qry)
        changed = (gw != qw).loc[single_q]
        cs = cell_summary(gw.loc[single_q], a)
        key = pd.DataFrame({"team": a.loc[single_q, "team"], "role": a.loc[single_q, "role"],
                            "w": gw.loc[single_q]})
        size = key.groupby(["team", "role", "w"])["w"].transform("size")
        ok = (~changed) & (size >= CFG7["r1"]["min_cell"])
        valid_both &= ok
        hb[f"direction_{ref}to{qry}"] = {
            "queries_whose_class_differs_between_halves": int(changed.sum()),
            "valid_queries": int(ok.sum()), "gallery_cells": cs}
    hb["valid_in_both_directions"] = int(valid_both.sum())
    hb["valid_both_by_role"] = a.loc[valid_both.index[valid_both], "role"].value_counts().to_dict()
    r1["reference_half_definition_primary_DEV1"] = hb
    r1["season_vs_half_class_agreement"] = {
        f"half{h}": r(float((sw.loc[single_q] == R.width_class(
            ctx.H.xs(h, level="half").reindex(single_q)["C4"], prof["role_code"],
            R.width_thresholds(ctx.H.xs(h, level="half").reindex(ctx.Q)["C4"],
                               prof["role_code"]))).mean())) for h in (0, 1)}
    rep["R1"] = r1
    log("stage0 R1 done")

    # ---- R2 ---------------------------------------------------------------------------------
    pm = ctx.pmc.assign(_gap=ctx.gap, _ctl=ctx.ctl)
    if (pm.loc[pm["_gap"] == R.MIDDLE, "_ctl"] != R.MIDDLE).any():
        raise AssertionError("middle rows leaked into the control")
    if pm.duplicated(["profile_id", "match_id"]).any():
        raise AssertionError("duplicate player-match rows")
    cons_pm = pm[pm["profile_id"].isin(ctx.cons)]
    part = cons_pm.groupby(["profile_id", "_gap"]).agg(
        lo=("minutes_lo__regulation", "sum"), hi=("minutes_hi__regulation", "sum"),
        matches=("match_id", "size")).unstack("_gap")
    lo = part["lo"].reindex(columns=[0, 1]).fillna(0)
    hi = part["hi"].reindex(columns=[0, 1]).fillna(0)
    mt = part["matches"].reindex(columns=[0, 1]).fillna(0)
    minimum = CFG7["r2"]["per_part_min_minutes_lo"]
    qual = (lo >= minimum).all(axis=1)
    unc = (~qual) & (hi >= minimum).all(axis=1)
    Q2 = qual.index[qual]
    ctl = cons_pm[cons_pm["_ctl"] >= 0].groupby(["profile_id", "_ctl"])[
        "minutes_lo__regulation"].sum().unstack("_ctl").reindex(Q2)
    Hg = ctx.halves(ctx.gap)
    Hc = ctx.halves(ctx.ctl)
    prim = [W.column_name(f, ctx.configs["primary"]) for c in CFG6["blocks"].values() for f in c]
    miss = {}
    for name, HH in (("gap", Hg), ("control", Hc)):
        x = pd.concat([HH.xs(h, level="half").reindex(Q2)[prim] for h in (0, 1)])
        miss[name] = int(x.isna().sum().sum())
    t03 = Hg.reindex(pd.MultiIndex.from_product([Q2, [0, 1]]))
    rep["R2"] = {
        "conservative": int(len(ctx.cons)),
        "qualifying_300_each_part": int(len(Q2)),
        "excluded": int((~qual).sum()),
        "uncertain_fail_lower_pass_upper": int(unc.sum()),
        "qualifying_by_role": a.loc[Q2, "role"].value_counts().to_dict(),
        "qualifying_by_league": a.loc[Q2, "league"].value_counts().to_dict(),
        "single_team_qualifying": int(a.loc[Q2, "single"].sum()),
        "overlap_with_wp6_population": int(len(Q2.intersection(ctx.Q))),
        "minutes_lo_early": q(lo.loc[Q2, 0]), "minutes_lo_late": q(lo.loc[Q2, 1]),
        "matches_early": q(mt.loc[Q2, 0]), "matches_late": q(mt.loc[Q2, 1]),
        "late_share_of_total": q(lo.loc[Q2, 1] / lo.loc[Q2].sum(axis=1)),
        "control_minutes_lo_part0": q(ctl[0]), "control_minutes_lo_part1": q(ctl[1]),
        "control_profiles_below_300_in_a_part": int((ctl < minimum).any(axis=1).sum()),
        "missing_primary_cells": miss,
        "gap_halves_C3_present": int(t03["C3"].notna().sum()),
        "rows": {"early": int((cons_pm["_gap"] == 0).sum()),
                 "late": int((cons_pm["_gap"] == 1).sum()),
                 "middle_excluded": int((cons_pm["_gap"] == -1).sum())},
    }
    log("stage0 R2 done")

    # ---- R3 ---------------------------------------------------------------------------------
    r3 = {}
    for h in (0, 1):
        t = ctx.H.xs(h, level="half").reindex(ctx.Q)["team"]
        r3[f"half{h}"] = {"teams": int(t.nunique()), "team_sizes": q(t.value_counts())}
    rep["R3"] = r3

    # ---- R4 ---------------------------------------------------------------------------------
    team_league = a.loc[ctx.cons].groupby("team")["league"].first()
    splits = R.league_stratified_splits(team_league, CFG7["r4"]["n_splits"],
                                        CFG7["r4"]["split_seed_base"])
    again = R.league_stratified_splits(team_league, CFG7["r4"]["n_splits"],
                                       CFG7["r4"]["split_seed_base"])
    mid = ctx.prof["minutes_mid__regulation"]
    rows = []
    for A in splits:
        cross = R.cross_group_profiles(ctx.pmc, A)          # DEV-2
        inA = a.loc[ctx.cons, "team"].isin(A)
        consA = ctx.cons[inA.to_numpy()].difference(cross)
        rows.append({
            "cross_group_conservative_excluded": len(cross & set(ctx.cons)),
            "teams_A": len(A), "teams_B": int(len(team_league) - len(A)),
            "teams_A_by_league": pd.Series(team_league.loc[sorted(A)]).value_counts().to_dict(),
            "qualifying_A": int(len(ctx.Q[a.loc[ctx.Q, "team"].isin(A).to_numpy()]
                                    .difference(cross))),
            "qualifying_B": int(len(ctx.Q[~a.loc[ctx.Q, "team"].isin(A).to_numpy()]
                                    .difference(cross))),
            "reliability_eligible_A_1800min": int((mid.loc[consA] >= 1800).sum()),
        })
    digest = hashlib.sha1(json.dumps([sorted(map(int, s)) for s in splits]).encode()).hexdigest()
    rep["R4"] = {"splits": rows, "reproducible": splits == again,
                 "assignment_sha1": digest,
                 "qualifying_A_range": [min(x["qualifying_A"] for x in rows),
                                        max(x["qualifying_A"] for x in rows)],
                 "reliability_eligible_A_range": [
                     min(x["reliability_eligible_A_1800min"] for x in rows),
                     max(x["reliability_eligible_A_1800min"] for x in rows)]}
    log("stage0 R4 done")
    return rep


# ==============================================================================================
# Experiments (guarded)
# ==============================================================================================
def masked_ranks(pop, cfg, ref, qry, mask_fn):
    zr, zq, w, _ = W.embed(pop, cfg, ref, qry)
    D = C.distances(zq, zr, w, cfg["metric"])
    M = mask_fn(ref, qry)
    tc = np.arange(len(pop.q_ids))
    rk = W.ranks(D, tc, M)
    m = M.sum(axis=1)
    ok = M[tc, tc] & (m >= CFG7["r1"]["min_cell"])
    single_q = pop.attrs.loc[pop.q_ids, "single"].to_numpy().astype(bool)
    return pd.DataFrame({"rank": np.where(ok, rk, np.nan),
                         "null": np.where(ok, [C.harmonic_rr(int(x)) if x > 0 else np.nan
                                               for x in m], np.nan), "m": m,
                         # correct candidate outside the cell; multi-team profiles are not R1
                         # queries at all (empty mask), so they are never "mismatched"
                         "mismatch": single_q & ~M[tc, tc]},
                        index=pop.q_ids)


def module_stats(ctx: Ctx, s: pd.Series, null: pd.Series) -> dict:
    idx = s.dropna().index.intersection(null.dropna().index)
    d = (s - null).loc[idx]
    c = ctx.cluster.loc[idx].to_numpy()
    out = {"n": int(len(idx)), "teams": int(ctx.cluster.loc[idx].nunique()),
           "MRR": r(float(s.loc[idx].mean())), "null_MRR": r(float(null.loc[idx].mean())),
           "Delta": I.summarise(float(d.mean()), ctx.bs.means(d.to_numpy(), c)),
           "nu": I.summarise(I.nu_stat(d.to_numpy(), null.loc[idx].to_numpy()),
                             I.nu_boot(ctx.bs, d.to_numpy(), null.loc[idx].to_numpy(), c))}
    return out


def descriptive_stats(ctx: Ctx, s: pd.Series, null: pd.Series) -> dict:
    """module_stats for a stratum; a stratum whose resamples can be empty gets no interval."""
    try:
        return module_stats(ctx, s, null)
    except ValueError as e:
        idx = s.dropna().index.intersection(null.dropna().index)
        return {"n": int(len(idx)), "MRR": r(float(s.loc[idx].mean())),
                "null_MRR": r(float(null.loc[idx].mean())), "interval": f"not computed ({e})"}


def r1_strata(ctx: Ctx, s: pd.Series, null: pd.Series, m01: pd.Series, m10: pd.Series,
              ok: pd.Series) -> dict:
    """ADD-3 (descriptive, reporting only): R1 by candidate-gallery size and by role.

    Gallery size = cell size averaged over the two directions (self included), rounded; sizes of
    5 or more are pooled. Each stratum has its own exact null, so nu is on its own scale."""
    m = ((m01 + m10) / 2).round().where(ok)
    size = m.clip(upper=5)
    out = {"by_gallery_size": {}, "by_role": {}}
    for k in sorted(size.dropna().unique()):
        idx = size.index[size == k]
        out["by_gallery_size"][f"{int(k)}{'+' if k == 5 else ''}"] = descriptive_stats(
            ctx, s.loc[idx], null.loc[idx])
    role = ctx.attrs["role"]
    for k in ("DF", "MD", "FW"):
        idx = ok.index[ok & (role.reindex(ok.index) == k)]
        out["by_role"][k] = descriptive_stats(ctx, s.loc[idx], null.loc[idx])
    return out


def r1_selection_check(ctx: Ctx) -> dict:
    """ADD-3 (descriptive, post hoc): does the stable-width selection (DEV-1) favour easy players?
    WP6 primary representation in its WP6 within-team gallery G1, for single-team queries inside
    and outside the R1 primary population. Reuses the WP6 evaluation code unchanged."""
    a = ctx.attrs
    single = ctx.Q[a.loc[ctx.Q, "single"].to_numpy()]
    valid = pd.Series(True, index=single)
    for ref, qry in ((0, 1), (1, 0)):
        gw, qw = half_width(ctx, ctx.H, ctx.Q, ref, qry)
        key = pd.DataFrame({"team": a.loc[single, "team"], "role": a.loc[single, "role"],
                            "w": gw.loc[single]})
        size = key.groupby(["team", "role", "w"])["w"].transform("size")
        valid &= (gw == qw).loc[single] & (size >= CFG7["r1"]["min_cell"])
    Rr, _, _ = W.evaluate(ctx.H, ctx.Q, [], a, ctx.configs["primary"])
    st = W.Stats(ctx.bs, ctx.cluster)
    out = {}
    for name, ids in (("in_R1_primary_population", valid.index[valid]),
                      ("single_team_queries_outside_R1_population", valid.index[~valid])):
        cs = W.config_stats(Rr, st, ids)
        out[name] = {"n": int(len(ids)), **cs["within_team"], "nu": cs["nu"]}
    return out


def r1(ctx: Ctx, width_def: str) -> dict:
    a = ctx.attrs
    pop = W.Population(ctx.H, ctx.Q, [], a)
    sw = season_width(ctx)

    def frame(ids, width):
        return pd.DataFrame({"team": a.loc[ids, "team"].to_numpy(),
                             "role": a.loc[ids, "role"].to_numpy(),
                             "single": a.loc[ids, "single"].to_numpy(),
                             "width": width.loc[ids].to_numpy()})

    if width_def not in ("season", "reference_half"):
        raise ValueError(width_def)

    def mask_fn(ref, qry):
        if width_def == "season":
            gw = qw = sw.reindex(ctx.Q)
        else:                                  # DEV-1: thresholds and gallery classes from ref
            gw, qw = half_width(ctx, ctx.H, ctx.Q, ref, qry)
        return R.deployment_mask(frame(ctx.Q, qw), frame(ctx.Q, gw))

    cfgs = {"X3_registered": ctx.configs["X3_non_location"], "primary": ctx.configs["primary"]}
    sb = json.loads(json.dumps(ctx.configs["primary"]))
    sb["blocks"]["C_location"] = [f for f in sb["blocks"]["C_location"] if f != "C5"]
    cfgs["primary_side_blind"] = sb
    out = {}
    for name, cfg in cfgs.items():
        d01 = masked_ranks(pop, cfg, 0, 1, mask_fn)
        d10 = masked_ranks(pop, cfg, 1, 0, mask_fn)
        s = I.direction_average(1 / d01["rank"], 1 / d10["rank"])
        null = I.direction_average(d01["null"], d10["null"])
        out[name] = module_stats(ctx, s, null)
        ok = s.notna()
        out[name]["top1"] = r(float(I.direction_average(d01["rank"] <= 1, d10["rank"] <= 1)
                                    .where(ok).mean()))
        out[name]["top5"] = r(float(I.direction_average(d01["rank"] <= 5, d10["rank"] <= 5)
                                    .where(ok).mean()))
        # ADD-3 (descriptive): exact chance values of top-1 / top-5 in cells of m candidates
        out[name]["null_top1"] = r(float(I.direction_average(
            1 / d01["m"].where(ok), 1 / d10["m"].where(ok)).mean()))
        out[name]["null_top5"] = r(float(I.direction_average(
            np.minimum(5, d01["m"]) / d01["m"].where(ok),
            np.minimum(5, d10["m"]) / d10["m"].where(ok)).mean()))
        out[name]["strata_ADD3_descriptive"] = r1_strata(ctx, s, null, d01["m"], d10["m"], ok)
        if name == "X3_registered" and width_def == "reference_half":
            # ADD-2 (descriptive lower bound): absent correct candidates scored as failures.
            rr01, n01 = R.zero_fill(1 / d01["rank"], d01["null"], d01["mismatch"])
            rr10, n10 = R.zero_fill(1 / d10["rank"], d10["null"], d10["mismatch"])
            zs = I.direction_average(rr01, rr10)
            zn = I.direction_average(n01, n10)
            out["X3_zero_filled_lower_bound_ADD2"] = module_stats(ctx, zs, zn)
            zero_dirs = (d01["mismatch"] | d10["mismatch"]).loc[zs.dropna().index]
            out["X3_zero_filled_lower_bound_ADD2"]["profiles_with_a_zero_filled_direction"] = \
                int(zero_dirs.sum())
    return out


def r2(ctx: Ctx) -> dict:
    a = ctx.attrs
    Hg, Hc = ctx.halves(ctx.gap), ctx.halves(ctx.ctl)
    Q2 = W.qualifying(Hg, ctx.cons, CFG7["r2"]["per_part_min_minutes_lo"])
    h1 = Q2[a.loc[Q2, "single"].to_numpy()]
    st = W.Stats(ctx.bs, ctx.cluster)
    Rg, _, _ = W.evaluate(Hg, Q2, [], a, ctx.configs["primary"])
    Rc, _, _ = W.evaluate(Hc, Q2, [], a, ctx.configs["primary"])
    out = {"gap": W.config_stats(Rg, st, h1), "matched_interleaved_control": W.config_stats(
        Rc, st, h1), "n": int(len(Q2))}
    common = h1
    dg = (Rg.loc[common, "s_G1"] - Rg.loc[common, "W0_rr"])
    dc = (Rc.loc[common, "s_G1"] - Rc.loc[common, "W0_rr"])
    out["gap_minus_control_Delta1"] = st.mean(dg - dc)
    # ADD-3 (descriptive): population and results by league (protocol D, secondary)
    out["teams"] = int(ctx.cluster.loc[h1].nunique())
    out["by_league_ADD3_descriptive"] = {}
    for lg in sorted(a.loc[Q2, "league"].unique()):
        ids = Q2[(a.loc[Q2, "league"] == lg).to_numpy()]
        sub = Rg.loc[ids]
        h = sub.index[a.loc[sub.index, "single"].to_numpy()]
        d1 = sub.loc[h, "s_G1"] - sub.loc[h, "W0_rr"]
        out["by_league_ADD3_descriptive"][lg] = {
            "n": int(len(ids)), "full_MRR": r(float(sub["s_full"].mean())),
            "within_team_MRR": r(float(sub.loc[h, "s_G1"].mean())),
            "nu": r(I.nu_stat(d1.dropna().to_numpy(),
                              sub.loc[d1.dropna().index, "W0_rr"].to_numpy()))}
    return out


def r3(ctx: Ctx) -> dict:
    pop = W.Population(ctx.H, ctx.Q, [], ctx.attrs)
    cfg = ctx.configs["primary"]
    res = {}
    for ref, qry in ((0, 1), (1, 0)):
        zr, zq, w, _ = W.embed(pop, cfg, ref, qry)
        tr = ctx.H.xs(ref, level="half").reindex(ctx.Q)["team"].to_numpy()
        tq = ctx.H.xs(qry, level="half").reindex(ctx.Q)["team"].to_numpy()
        zr_t, zq_t = R.team_only_vectors(zr, tr), R.team_only_vectors(zq, tq)
        D = C.distances(zq_t, zr_t, w)
        mk = W.masks(pop, ref, qry)
        tc = np.arange(len(ctx.Q))
        res[f"rank{ref}{qry}"] = W.ranks(D, tc, mk["full"])
        res[f"team_hit{ref}{qry}"] = R.nearest_team(zq_t, zr_t, tr, w) == tq
        res[f"B3_{ref}{qry}"] = W.baselines(mk, tc)["B3_rr"].to_numpy()
    s = I.direction_average(1 / res["rank01"], 1 / res["rank10"])
    b3 = I.direction_average(res["B3_01"], res["B3_10"])
    return {"MRR": r(float(np.mean(s))), "B3_MRR": r(float(np.mean(b3))),
            "bound_respected": bool(np.mean(s) <= np.mean(b3) + 1e-9),
            "team_top1_accuracy": r(float(np.mean(
                I.direction_average(res["team_hit01"], res["team_hit10"]))))}


def point(R_: pd.DataFrame, a: pd.DataFrame) -> dict:
    h = R_.index[a.loc[R_.index, "single"].to_numpy()]
    d1 = (R_.loc[h, "s_G1"] - R_.loc[h, "W0_rr"]).dropna()
    return {"n": int(len(R_)), "MRR_full": r(float(R_["s_full"].mean())),
            "MRR_G1": r(float(R_.loc[h, "s_G1"].mean())), "Delta1": r(float(d1.mean())),
            "nu": r(I.nu_stat(d1.to_numpy(), R_.loc[d1.index, "W0_rr"].to_numpy())),
            "Delta2": r(float((R_["s_full"] - R_["B1_rr"]).mean()))}


def r4_reliability(ctx: Ctx, ids: pd.Index, cols: list[str], seed: int) -> dict:
    """Phase 1.2b method: within-role Spearman of two disjoint 900-minute samples, 5 repeats."""
    rng = np.random.default_rng(seed)
    per_match = ctx.pmc[ctx.pmc["profile_id"].isin(ids)][
        ["profile_id", "match_id", "minutes_mid__regulation"]]
    role = ctx.prof["role_code"]
    vals: dict[str, list[float]] = {c: [] for c in cols}
    for _ in range(CFG7["r4"]["reliability_repeats"]):
        smp = V.disjoint_minute_samples(per_match, CFG7["r4"]["reliability_target_minutes"], rng)
        sub = ctx.pmc.merge(smp[["profile_id", "match_id", "sample"]],
                            on=["profile_id", "match_id"])
        Hs = W.build_halves(sub.drop(columns="sample"), sub["sample"].to_numpy(), ctx.locs,
                            ctx.pos)
        both = Hs.xs(0, level="half").index.intersection(Hs.xs(1, level="half").index)
        for c in cols:
            x0 = Hs.xs(0, level="half").loc[both, c]
            x1 = Hs.xs(1, level="half").loc[both, c]
            vals[c].append(V.within_strata(x0, x1, role.reindex(both)))
    return {c: float(np.nanmean(v)) for c, v in vals.items()}


def r4(ctx: Ctx) -> dict:
    a = ctx.attrs
    team_league = a.loc[ctx.cons].groupby("team")["league"].first()
    splits = R.league_stratified_splits(team_league, CFG7["r4"]["n_splits"],
                                        CFG7["r4"]["split_seed_base"])
    base = ctx.configs["primary"]
    pool = {b: list(c) for b, c in base["blocks"].items()}
    for f, b in CFG7["r4"]["candidates_added_to_primary"].items():
        pool[b].append(f)
    fids = [f for c in pool.values() for f in c]
    gate1 = [f for c in base["blocks"].values() for f in c]
    freq = dict.fromkeys(fids, 0)
    rows = []
    for k, A in enumerate(splits, start=1):
        cross = R.cross_group_profiles(ctx.pmc, A)          # DEV-2: excluded from both groups
        consA = ctx.cons[a.loc[ctx.cons, "team"].isin(A).to_numpy()].difference(cross)
        rel = r4_reliability(ctx, consA, [W.column_name(f, base) for f in fids],
                             CFG7["r4"]["sample_seed_base"] + k)
        rel = {f: rel[W.column_name(f, base)] for f in fids}
        sel = R.screen(rel, CFG7["r4"]["threshold"])
        for f in sel:
            freq[f] += 1
        QA = ctx.Q[a.loc[ctx.Q, "team"].isin(A).to_numpy()].difference(cross)
        QB = ctx.Q[~a.loc[ctx.Q, "team"].isin(A).to_numpy()].difference(cross)
        row = {"split": k, "selected": sel, "cross_group_profiles_excluded": len(cross),
               "equals_gate1": sorted(sel) == sorted(gate1),
               "jaccard_with_gate1": r(len(set(sel) & set(gate1)) / len(set(sel) | set(gate1)))
               if sel else 0.0}
        RA, _, _ = W.evaluate(ctx.H, QA, [], a, base)
        RB, _, _ = W.evaluate(ctx.H, QB, [], a, base)
        row["gate1_on_A"], row["gate1_on_B"] = point(RA, a), point(RB, a)
        blocks = R.restrict_blocks(pool, sel)
        if blocks:
            cfg = json.loads(json.dumps(base))
            cfg["blocks"] = blocks
            cfg["weights"] = {b: 1 / len(blocks) for b in blocks}
            RS, _, _ = W.evaluate(ctx.H, QB, [], a, cfg)
            row["selected_on_B"] = point(RS, a)
        else:
            row["selected_on_B"] = None
        rows.append(row)
        log(f"R4 split {k} done")
    return {"selection_frequency": freq, "splits": rows}


def verdicts(r1_stats: dict, r2_stats: dict) -> dict:
    p = {"R1": r1_stats["nu"]["p_one_sided_gt0"], "R2": r2_stats["nu"]["p_one_sided_gt0"]}
    rej = I.holm(p, CFG7["alpha"])
    out = {}
    for k, s in (("R1", r1_stats["nu"]), ("R2", r2_stats["nu"])):
        if rej[k] and s["lower_one_sided_95"] >= CFG7["delta_min"]:
            v = "robust"
        elif s["ci95"][1] < CFG7["delta_min"]:
            v = "not robust"
        else:
            v = "inconclusive"
        out[k] = {"p": p[k], "holm_rejected": rej[k], "verdict": v}
    return out


def experiments(ctx: Ctx) -> dict:
    primary_def = CFG7["r1"]["width_definition_primary"]          # DEV-1: reference half
    sens_def = CFG7["r1"]["width_definition_sensitivity"]         # registered season version
    rep = {"R1_width_definition": primary_def, "R1_deviation": CFG7["r1"]["deviation"]}
    rep["R1"] = r1(ctx, primary_def)
    rep["R1_sensitivity_season_definition"] = r1(ctx, sens_def)
    rep["R1_selection_check_ADD3_descriptive"] = r1_selection_check(ctx)
    log("R1 done")
    rep["R2"] = r2(ctx)
    log("R2 done")
    rep["verdicts"] = verdicts(rep["R1"]["X3_registered"], rep["R2"]["gap"])
    rep["R3"] = r3(ctx)
    log("R3 done")
    rep["R4"] = r4(ctx)
    log("R4 done")
    return rep


# ==============================================================================================
def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--stage0", action="store_true")
    g.add_argument("--dryrun", action="store_true")
    g.add_argument("--execute", action="store_true")
    args = ap.parse_args()
    if args.execute and not CFG7["execution_authorised"]:
        raise SystemExit("WP7 execution is not authorised (configs/wp7_config.json).")
    t0 = time.time()
    blobs = check_protocols()
    if args.dryrun:
        W.NOISE.append(np.random.default_rng(12345))
    mode = "stage0" if args.stage0 else "dryrun" if args.dryrun else "execute"
    log(f"start wp7 {mode}; {blobs}")
    ctx = Ctx()
    log("inputs loaded")
    rep: dict = {"mode": mode, **blobs, **provenance()}
    if args.stage0:
        rep["status"] = "Stage 0: counts, exposures and cell sizes only; no distance computed"
        rep.update(stage0(ctx))
        out = reports_dir() / "phase2b_stage0"
        out.mkdir(parents=True, exist_ok=True)
        rep["memory"], rep["runtime_seconds"] = P12.MEM_LOG, r(time.time() - t0)
        (out / "stage0.json").write_text(json.dumps(rep, indent=1, default=str),
                                         encoding="utf-8")
        log("STAGE stage0 DONE")
        return
    rep.update(experiments(ctx))
    rep["memory"], rep["runtime_seconds"] = P12.MEM_LOG, r(time.time() - t0)
    OUT_INTERIM.mkdir(parents=True, exist_ok=True)
    if args.dryrun:
        rep["status"] = "TECHNICAL DRY RUN: all features replaced by noise; not a result"
        (OUT_INTERIM / "dryrun.json").write_text(json.dumps(rep, indent=1, default=str),
                                                 encoding="utf-8")
        log("STAGE dryrun DONE")
        return
    out = reports_dir() / "phase2b"
    out.mkdir(parents=True, exist_ok=True)
    (out / "wp7_results.json").write_text(json.dumps(rep, indent=1, default=str),
                                          encoding="utf-8")
    log("STAGE execute DONE")


if __name__ == "__main__":
    main()
