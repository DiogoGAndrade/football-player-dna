"""WP9: exploratory reliability diagnostics for player-to-player neighbourhoods.

Implements docs/wp9_exploratory_protocol_draft.md (v0.2, APPROVED) through configs/wp9_config.json.
EXPLORATORY and hypothesis-generating: nothing here can change, rescue or replace the frozen WP8
verdict. The WP6/WP7/WP8 infrastructure is reused unchanged (scripts/run_wp6.py, run_wp7.py,
run_wp8.py, src/fpdna/retrieval/); the WP9 logic lives in src/fpdna/retrieval/wp9.py.

Modes (exactly one):
  --check    metadata only: protocol/config consistency, the five arms' labels, the harmonised
             population H, identical pools, per-part exposure, home shares, match-sharing exposure,
             exposure-curve feasibility, stop conditions. NO distance is computed.
             Writes data/interim/wp9/check.json (ignored by Git).
  --dryrun   the full pipeline with EVERY HALF-LEVEL FEATURE REPLACED BY NOISE. Technical only:
             it carries no information about the real features. Writes
             data/interim/wp9/dryrun.json and dryrun_local.json (ignored by Git).
  --execute  the real WP9 exploratory run (W9.8b). REFUSES to run unless configs/wp9_config.json has
             "execution_authorised": true with a recorded authorisation, the working tree is clean
             and the protocol blob and scientific-configuration hash match. The guard runs BEFORE
             any feature table is loaded. Aggregates only go to reports/wp9/wp9_results.json;
             player-level files go to data/interim/wp9 (ignored).

Success is marked by "STAGE <mode> DONE" and a logged Python exit code 0.

Usage:  python -u scripts/run_wp9.py --check | --dryrun | --execute
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_phase1_2b as P12  # noqa: E402
import run_wp6 as W  # noqa: E402
import run_wp7 as X  # noqa: E402
import run_wp8 as R8  # noqa: E402

from fpdna.data import load as L  # noqa: E402
from fpdna.features import validation as V  # noqa: E402
from fpdna.paths import PROJECT_ROOT, data_dir, reports_dir  # noqa: E402
from fpdna.retrieval import similarity as S  # noqa: E402
from fpdna.retrieval import wp9 as N  # noqa: E402

CFG = json.loads((PROJECT_ROOT / "configs" / "wp9_config.json").read_text(encoding="utf-8"))
log = P12.log
r = P12.r
INTERIM = data_dir() / "interim" / "wp9"
ARMS = ("E0", "E1", "E1star", "E2", "E3")
K = CFG["representation"]["k"]
POOL = CFG["representation"]["gallery"]
PRIMARY = CFG["representation"]["configuration"]
NOT_SCIENTIFIC = {"execution_authorised", "execution_authorisation", "execution_history",
                  "scientific_config_sha256", "note"}


# ==============================================================================================
# Guards and provenance
# ==============================================================================================
def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def scientific_hash(cfg: dict) -> str:
    """SHA-256 of the canonical JSON of every scientific key (authorisation fields excluded, so
    recording an authorisation later changes neither the protocol transcription nor this hash)."""
    body = {k: v for k, v in cfg.items() if k not in NOT_SCIENTIFIC}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
                          ).hexdigest()


def check_protocols() -> dict:
    """WP9 protocol blob and scientific-config hash, plus the frozen WP6/WP7/WP8 blobs; the frozen
    WP8 guard must still be closed (WP9 cannot be a back door to rerun WP8)."""
    blob = git("hash-object", CFG["protocol_path"])
    if blob != CFG["protocol_git_blob"]:
        raise RuntimeError(f"WP9 protocol changed: blob {blob} != pinned "
                           f"{CFG['protocol_git_blob']}")
    digest = scientific_hash(CFG)
    if digest != CFG["scientific_config_sha256"]:
        raise RuntimeError(f"WP9 scientific configuration changed: sha256 {digest} != pinned "
                           f"{CFG['scientific_config_sha256']}")
    must_be = CFG["frozen_inputs"]["wp8_execution_authorised_must_be"]
    if R8.CFG["execution_authorised"] is not must_be:
        raise RuntimeError("the frozen WP8 execution guard is open: WP9 refuses to run")
    check_config_consistency()
    return {"wp9_protocol_blob": blob, "wp9_scientific_config_sha256": digest,
            **R8.check_protocols()}


def check_config_consistency() -> None:
    """The transcription must agree with the inherited settings it reuses."""
    if CFG["bootstrap"]["n"] != X.CFG7["bootstrap"]["n"] or \
            CFG["bootstrap"]["seed"] != X.CFG7["bootstrap"]["seed"]:
        raise RuntimeError("bootstrap settings differ from the WP6/WP7/WP8 matrix")
    if CFG["population"]["per_part_min_minutes_lo"] != X.CFG7["r2"]["per_part_min_minutes_lo"]:
        raise RuntimeError("per-part minimum differs from the WP7 gap split")
    if CFG["representation"]["k"] != R8.CFG["k"] or CFG["representation"]["configuration"] != \
            R8.CFG["primary_representation"]:
        raise RuntimeError("representation differs from the frozen WP8 primary configuration")
    if set(CFG["arms"]) != set(ARMS):
        raise RuntimeError("arm list differs from the protocol")


def guard_execute() -> None:
    """Refuse a real-data execution unless every authorisation condition holds. Called first in
    main(), before any feature table is read."""
    if not CFG["execution_authorised"]:
        raise SystemExit("WP9 execution is not authorised (configs/wp9_config.json: "
                         "execution_authorised is false; W9.8b needs Diogo's approval).")
    text = CFG.get("execution_authorisation")
    if not text:
        raise SystemExit("execution_authorised is true but the execution_authorisation is empty.")
    if "W9.8b" not in str(text):
        raise SystemExit("the recorded authorisation does not name W9.8b.")
    if git("status", "--porcelain") != "":
        raise SystemExit("working tree is not clean: commit before the authorised execution.")
    if W.NOISE:
        raise SystemExit("noise mode is active; an execution must use the real features.")


def provenance() -> dict:
    files = ["scripts/run_wp9.py", "src/fpdna/retrieval/wp9.py", "configs/wp9_config.json",
             "docs/wp9_exploratory_protocol_draft.md", "scripts/run_wp8.py", "scripts/run_wp7.py",
             "scripts/run_wp6.py", "src/fpdna/retrieval/similarity.py",
             "src/fpdna/retrieval/wp7.py", "src/fpdna/retrieval/core.py",
             "src/fpdna/retrieval/inference.py", "src/fpdna/features/validation.py",
             "configs/wp8_config.json", "configs/wp7_config.json", "configs/wp6_config.json",
             "docs/phase3_similarity_protocol.md"]
    return {"git_head": git("rev-parse", "HEAD"),
            "git_branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "working_tree_clean": git("status", "--porcelain") == "",
            "file_blobs": {f: git("hash-object", f) for f in files},
            "python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__,
            "command": "python -u scripts/run_wp9.py " + " ".join(sys.argv[1:]),
            "seeds": {**CFG["seeds"], "bootstrap": CFG["bootstrap"]["seed"]}}


def clean(o):
    return R8.clean(o)


def assert_no_identifiers(results: dict, forbidden: set[str]) -> None:
    """Aggregate outputs must contain no player, profile, match or team identifier: every key and
    every string value is compared with the forbidden set (run before any aggregate is written)."""
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if str(k) in forbidden:
                    raise AssertionError(f"identifier {k!r} found as a key in aggregate output")
                walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)
        elif isinstance(o, str) and o in forbidden:
            raise AssertionError(f"identifier {o!r} found as a value in aggregate output")
    walk(results)


# ==============================================================================================
# Design: arms, harmonised population, one pool mask
# ==============================================================================================
def home_flags(pmc: pd.DataFrame) -> np.ndarray:
    """True where the player-match row was played at home (from the raw match files' side field;
    metadata only)."""
    tm = L.load_matches()["team_matches"][["match_id", "team_id", "side"]]
    j = pmc[["match_id", "team_id"]].merge(tm, on=["match_id", "team_id"], how="left")
    if len(j) != len(pmc) or j["side"].isna().any():
        raise RuntimeError("home/away side could not be matched for every player-match row")
    return (j["side"] == "home").to_numpy()


def build_design(ctx: X.Ctx) -> SimpleNamespace:
    """The five arms' labels, per-part tables, the harmonised population H and the single pool
    mask. Metadata only: no feature, distance or list is computed here."""
    pmc = ctx.pmc
    labels = N.build_arm_labels(pmc, W.odd_even(pmc), ctx.gap, ctx.ctl, CFG["seeds"]["e2"],
                                CFG["seeds"]["e1star"])
    used = {a: labels[a] >= 0 for a in ARMS}
    for a in ("E1", "E1star", "E2"):                      # section 3: same rows as E3
        if not np.array_equal(used[a], used["E3"]):
            raise AssertionError(f"{a} does not use exactly the E3 rows")
    if pmc[["profile_id", "match_id"]].duplicated().any():
        raise AssertionError("duplicate player-match rows")
    tables = {a: N.part_table(pmc, labels[a]) for a in ARMS}
    cand = ctx.cons[ctx.attrs.loc[ctx.cons, "single"].to_numpy()]
    minimum = CFG["population"]["per_part_min_minutes_lo"]
    ids, per_arm = N.eligible_in_all(tables, cand, minimum)
    sc = R8.Scenario(ctx, ctx.H, ids)
    pools = sc.pools(POOL)
    return SimpleNamespace(labels=labels, tables=tables, cand=cand, ids=ids, per_arm=per_arm,
                           sc=sc, pools=pools, mask=pools.mask(), minimum=minimum,
                           home=home_flags(pmc))


def population_report(ctx: X.Ctx, d: SimpleNamespace) -> dict:
    """n by role and the overlap with the WP8 C1 and gap populations (section 2)."""
    a = ctx.attrs
    wp8_c1 = R8.population(ctx)
    e3 = d.tables["E3"].reindex(d.cand).fillna(0.0)
    wp8_gap = d.cand[((e3["minutes_0"] >= d.minimum) & (e3["minutes_1"] >= d.minimum)).to_numpy()]
    role = a.loc[d.ids, "role"]
    return {"H": int(len(d.ids)), "by_role": {g: int((role == g).sum()) for g in N.ROLES},
            "teams": int(a.loc[d.ids, "team"].nunique()),
            "eligible_alone_by_arm": d.per_arm, "candidates_before_harmonisation": int(len(d.cand)),
            "wp8_c1_population": int(len(wp8_c1)),
            "overlap_with_wp8_c1": int(len(d.ids.intersection(wp8_c1))),
            "wp8_gap_population_recomputed": int(len(wp8_gap)),
            "overlap_with_wp8_gap": int(len(d.ids.intersection(wp8_gap))),
            "expected_wp8_gap_population": CFG["population"]["wp8_gap_population"]}


def pool_report(ctx: X.Ctx, d: SimpleNamespace) -> dict:
    sc, m = d.sc, d.mask
    return {"sizes": S.check_pools(m, np.arange(sc.n), K, CFG["stop_conditions"]["minimum_pool"]),
            "self_in_pool": bool(np.diag(m).any()),
            "teammate_in_pool": bool((m & (sc.team[:, None] == sc.team[None, :])).any()),
            "same_person_in_pool": bool((m & (sc.player[:, None] == sc.player[None, :])).any()),
            "candidates_after_dedup": int(sc.cand.sum()),
            "bootstrap_resamples_nonempty": bool(
                (ctx.bs.K[:, np.unique(sc.cluster)].sum(1) > 0).all())}


def stop_conditions(pop: dict, pools: dict, e2_home: dict) -> dict:
    """Section 7 stop conditions that need no result (the noise bound is checked in --dryrun)."""
    sc = CFG["stop_conditions"]
    lo, hi = sc["e2_home_share_range"]
    homes = [e2_home[f"part{p}"] for p in (0, 1)]
    out = {"population_at_least_1000": pop["H"] >= sc["minimum_population"],
           "each_role_at_least_100": all(v >= sc["minimum_per_role"]
                                         for v in pop["by_role"].values()),
           "every_pool_at_least_20": pools["sizes"]["min"] >= sc["minimum_pool"],
           "e2_home_share_in_range": all(h is not None and lo <= h <= hi for h in homes)}
    out["all_clear"] = all(out.values())
    return out


# ==============================================================================================
# --check: metadata only
# ==============================================================================================
def arm_metadata(ctx: X.Ctx, d: SimpleNamespace) -> dict:
    sc = d.sc
    out = {}
    for arm in ARMS:
        out[arm] = {**N.arm_part_descriptives(d.tables[arm], sc.ids, sc.role, ctx.pmc,
                                              d.labels[arm], d.home),
                    "match_sharing": N.match_sharing(ctx.pmc, d.labels[arm], sc.ids, d.mask)}
    return out


def design_integrity(d: SimpleNamespace, ctx: X.Ctx) -> dict:
    """Exact structural properties of the labels (by construction; checked on the metadata)."""
    pm = ctx.pmc
    e2, e1s = d.labels["E2"], d.labels["E1star"]
    ok = pm["profile_id"].isin(d.ids).to_numpy()
    glob = pd.DataFrame({"m": pm["match_id"].to_numpy(), "l": e2})
    glob = glob[glob["l"] >= 0]
    per_match = glob.groupby("m")["l"].nunique()
    sizes = {}
    for nm, lab in (("E2", e2), ("E1star", e1s)):
        sub = pd.DataFrame({"p": pm["profile_id"].to_numpy(), "l": lab})
        sub = sub[(sub["l"] >= 0) & ok]
        sizes[nm] = sub.groupby(["p", "l"]).size().unstack("l").fillna(0)
    return {"e2_every_match_in_one_part": bool((per_match == 1).all()),
            "e1star_keeps_e2_part_sizes_per_player": bool(sizes["E2"].equals(sizes["E1star"])),
            "e1star_differs_from_e2_somewhere": bool((e1s != e2).any()),
            "e1_e1star_e2_use_e3_rows": bool(
                np.array_equal(d.labels["E1"] >= 0, d.labels["E3"] >= 0)
                and np.array_equal(e1s >= 0, d.labels["E3"] >= 0)
                and np.array_equal(e2 >= 0, d.labels["E3"] >= 0))}


def curve_feasibility(ctx: X.Ctx, ids: pd.Index) -> dict:
    """Which H profiles can fill two disjoint samples at every target and repeat (counts only)."""
    cfgc = CFG["exposure_curve"]
    cand, draws = curve_draws(ctx, ids)
    role = ctx.attrs.loc[cand, "role"]
    return {"min_total_minutes_mid": cfgc["min_total_minutes_mid"],
            "profiles_with_enough_total_minutes": int(len(draws["_enough"])),
            "feasible_at_every_target_and_repeat": int(len(cand)),
            "dropped_for_infeasible_sample": int(len(draws["_enough"]) - len(cand)),
            "by_role": {g: int((role == g).sum()) for g in N.ROLES}}


def check_mode(ctx: X.Ctx) -> dict:
    d = build_design(ctx)
    pop = population_report(ctx, d)
    pools = pool_report(ctx, d)
    arms = arm_metadata(ctx, d)
    out = {"population": pop, "pools": pools, "design_integrity": design_integrity(d, ctx),
           "arms": arms, "exposure_curve": curve_feasibility(ctx, d.ids),
           "stop_conditions": stop_conditions(pop, pools, arms["E2"]["home_share"]),
           "resource_estimate_mb": S.check_memory_budget(len(d.ids), 23,
                                                         CFG["resources"]["ceiling_mb"]),
           "distances_computed": False}
    return out


# ==============================================================================================
# Exposure curve (section 3, A)
# ==============================================================================================
def curve_draws(ctx: X.Ctx, ids: pd.Index) -> tuple[pd.Index, dict]:
    """The 15 seeded disjoint-sample draws on the H profiles with >= 1,200 total mid-point minutes;
    the curve population is the set of those profiles for which EVERY draw is feasible (the sampler
    drops a profile whose first sample overshoots too far). Metadata only."""
    cfgc = CFG["exposure_curve"]
    col = "minutes_mid__regulation"
    pm = ctx.pmc[ctx.pmc["profile_id"].isin(ids)][["profile_id", "match_id", col]]
    tot = pm.groupby("profile_id")[col].sum()
    enough = ids[ids.isin(tot.index[tot >= cfgc["min_total_minutes_mid"]])]
    per_match = pm[pm["profile_id"].isin(enough)]
    feasible = set(enough)
    draws: dict = {"_enough": enough}
    for target in cfgc["targets_minutes_per_part"]:
        for rep in range(1, cfgc["repeats"] + 1):
            rng = np.random.default_rng(CFG["seeds"]["curve_base"] + target + rep)
            smp = V.disjoint_minute_samples(per_match, target, rng)
            feasible &= set(smp["profile_id"].unique())
            draws[(target, rep)] = smp
    cand = enough[enough.isin(list(feasible))]
    return cand, draws


def curve_block(ctx: X.Ctx, d: SimpleNamespace) -> dict:
    """S_5 against minutes per part (300, 450, 600) on the fixed curve population, 5 seeded repeats
    per target. Repeats are summarised as mean and range and are NEVER pooled as independent
    observations; the interval uses the repeat-averaged per-query excess and the team bootstrap."""
    cfgc = CFG["exposure_curve"]
    cand, draws = curve_draws(ctx, d.ids)
    if len(cand) == 0:
        raise ValueError("empty exposure-curve population")
    role = ctx.attrs.loc[cand, "role"].to_numpy()
    cluster = ctx.cluster.loc[cand].to_numpy(int)
    targets, reps = cfgc["targets_minutes_per_part"], cfgc["repeats"]
    per = {t: [] for t in targets}
    loto = {t: [] for t in targets}
    mask = None
    pools = None
    teams = None
    names = None
    for t in targets:
        for rep in range(1, reps + 1):
            smp = draws[(t, rep)]
            smp = smp[smp["profile_id"].isin(cand)]
            sub = ctx.pmc.merge(smp[["profile_id", "match_id", "sample"]],
                                on=["profile_id", "match_id"])
            Hs = W.build_halves(sub.drop(columns="sample"), sub["sample"].to_numpy(), ctx.locs,
                                ctx.pos)
            sc = R8.Scenario(ctx, Hs, cand)
            if mask is None:
                pools = sc.pools(POOL)
                mask = pools.mask()
                teams = np.unique(sc.team)
                S.check_pools(mask, np.arange(sc.n), K, CFG["stop_conditions"]["minimum_pool"])
            e = sc.emb(PRIMARY)
            res = S.reproducibility(e[0]["D"], e[1]["D"], mask, K)
            per[t].append(res.e)
            names, mat = N.loto_by_group(e[0]["D"], e[1]["D"], pools, sc.team, teams, res.rows, K,
                                         sc.role)
            loto[t].append(mat)
            log(f"curve {t} min repeat {rep} done")
    levels: dict = {}
    for t in targets:
        arr = np.vstack(per[t])                              # (repeats, n)
        s_rep = arr.mean(axis=1)
        e_bar = arr.mean(axis=0)
        jk = np.mean(loto[t], axis=0)                        # (teams, 1 + roles), repeat-averaged
        lv = {"S5_mean_of_repeats": float(s_rep.mean()), "S5_repeat_min": float(s_rep.min()),
              "S5_repeat_max": float(s_rep.max()), "S5_by_repeat": [float(x) for x in s_rep],
              "interval_of_repeat_average": R8.interval_of(e_bar, cluster, ctx),
              "jackknife_se_of_repeat_average": S.jackknife_se(jk[~np.isnan(jk[:, 0]), 0]),
              "by_role": {}}
        for g in N.ROLES:
            sel = role == g
            if not sel.any():
                continue
            lv["by_role"][g] = {"n": int(sel.sum()),
                                "S5_mean_of_repeats": float(arr[:, sel].mean()),
                                "S5_repeat_min": float(arr[:, sel].mean(axis=1).min()),
                                "S5_repeat_max": float(arr[:, sel].mean(axis=1).max()),
                                "interval_of_repeat_average": R8.interval_of(e_bar[sel],
                                                                             cluster[sel], ctx)}
        levels[f"minutes_{t}"] = lv
    e_lo, e_hi = np.vstack(per[targets[0]]).mean(axis=0), np.vstack(per[targets[-1]]).mean(axis=0)
    jlo, jhi = np.mean(loto[targets[0]], axis=0), np.mean(loto[targets[-1]], axis=0)
    contrast = {"label": CFG["contrasts"]["curve"], "overall": {
        **N.paired_contrast(e_hi, e_lo, cluster, ctx.bs),
        "jackknife_se": N.jackknife_of_difference(jhi[:, 0], jlo[:, 0])}, "by_role": {}}
    for j, g in enumerate(names):
        sel = role == g
        contrast["by_role"][g] = {**N.paired_contrast_safe(e_hi[sel], e_lo[sel], cluster[sel],
                                                           ctx.bs),
                                  "jackknife_se": N.jackknife_of_difference(jhi[:, 1 + j],
                                                                            jlo[:, 1 + j])}
    block = {"population": {"n": int(len(cand)), "by_role": {g: int((role == g).sum())
                                                              for g in N.ROLES},
                            "teams": int(len(np.unique(ctx.attrs.loc[cand, "team"]))),
                            "dropped_for_infeasible_sample": int(len(draws["_enough"])
                                                                 - len(cand)),
                            "pool_sizes": S.check_pools(mask, np.arange(len(cand)), K,
                                                        CFG["stop_conditions"]["minimum_pool"])},
             "levels_minutes_per_part": levels, "contrast_S5_hi_minus_lo": contrast,
             "note": "repeats are mean and range only; the curve population (>= 1,200 minutes) "
                     "differs from H; random match samples are not date-ordered"}
    return block


# ==============================================================================================
# The registered analyses (shared by --dryrun and --execute)
# ==============================================================================================
def analyse_arm(arm: str, ctx: X.Ctx, d: SimpleNamespace, Hs: pd.DataFrame,
                ) -> tuple[dict, SimpleNamespace]:
    sc = R8.Scenario(ctx, Hs, d.ids)
    mask = d.mask
    e = sc.emb(PRIMARY)
    res = S.reproducibility(e[0]["D"], e[1]["D"], mask, K)
    out: dict = {"S5": R8.interval_of(res.e, sc.cluster[res.rows], ctx),
                 "S5_by_role": R8.group_effects(res, sc.role, ctx, sc.cluster),
                 "descriptives_k5": S.overlap_descriptives(res), "k_table": {}}
    priv = SimpleNamespace(sc=sc, res=res, res10=None, consensus=None)
    for k in CFG["k_values"]:
        rk = res if k == K else S.reproducibility(e[0]["D"], e[1]["D"], mask, k)
        m = rk.m[rk.rows]
        out["k_table"][f"k{k}"] = {
            "overall": N.overlap_summary(rk.c, m, k),
            "by_role": {g: {**N.overlap_summary(rk.c[sc.role == g], m[sc.role == g], k),
                            "hypergeometric_share_ge_3": N.hypergeometric_share(
                                m[sc.role == g], k, 3)}
                        for g in N.ROLES if (sc.role == g).any()},
            "hypergeometric_share_ge_3": N.hypergeometric_share(m, k, 3)}
        if k == CFG["usability"]["k"]:
            priv.res10 = rk
            priv.consensus = N.consensus_sizes(rk)
    names, mat = N.loto_by_group(e[0]["D"], e[1]["D"], d.pools, sc.team, np.unique(sc.team),
                                 res.rows, K, sc.role)
    priv.loto_names, priv.loto = names, mat
    out["jackknife_se"] = {"overall": S.jackknife_se(mat[~np.isnan(mat[:, 0]), 0]),
                           "by_role": {g: S.jackknife_se(mat[~np.isnan(mat[:, 1 + j]), 1 + j])
                                       for j, g in enumerate(names)}}
    return out, priv


def contrasts_block(ctx: X.Ctx, priv: dict[str, SimpleNamespace]) -> dict:
    out = {}
    for name, pair in CFG["contrasts"].items():
        if not isinstance(pair, list):
            continue
        a, b = pair
        pa, pb = priv[a], priv[b]
        sc = pa.sc
        rows = pa.res.rows
        if not (np.array_equal(pa.res.e0, pb.res.e0) and np.array_equal(pa.res.m, pb.res.m)):
            raise AssertionError("arms do not share identical pools")
        cluster = sc.cluster[rows]
        entry = {"arms": [a, b], "overall": {
            **N.paired_contrast(pa.res.e, pb.res.e, cluster, ctx.bs),
            "jackknife_se": N.jackknife_of_difference(pa.loto[:, 0], pb.loto[:, 0])},
            "by_role": {}}
        for j, g in enumerate(pa.loto_names):
            sel = sc.role[rows] == g
            entry["by_role"][g] = {
                **N.paired_contrast_safe(pa.res.e[sel], pb.res.e[sel], cluster[sel], ctx.bs),
                "jackknife_se": N.jackknife_of_difference(pa.loto[:, 1 + j], pb.loto[:, 1 + j])}
        out[name] = entry
    return out


def d1_block(ctx: X.Ctx, d: SimpleNamespace, halves: dict, arm: str) -> dict:
    """D1: per-column reliability by role (raw half-level values), the 23 primary columns."""
    cfg = ctx.configs[PRIMARY]
    cols = [W.column_name(f, cfg) for f in (f for cs in cfg["blocks"].values() for f in cs)]
    x0 = halves[arm].xs(0, level="half").reindex(d.ids)[cols]
    x1 = halves[arm].xs(1, level="half").reindex(d.ids)[cols]
    role = pd.Series(d.sc.role, index=d.ids)
    return N.feature_reliability_by_role(x0, x1, role)


def d2_block(ctx: X.Ctx, d: SimpleNamespace, sc: R8.Scenario, p: SimpleNamespace) -> dict:
    """D2: S_5 with each block left out and the change from the full model, overall and by role."""
    out = {}
    for name in [k for k in ctx.configs if k.startswith("drop_")]:
        e = sc.emb(name)
        res = S.reproducibility(e[0]["D"], e[1]["D"], d.mask, K)
        cl = sc.cluster[res.rows]
        out[name] = {
            "S5": R8.interval_of(res.e, cl, ctx),
            "change_from_full": N.paired_contrast(res.e, p.res.e, cl, ctx.bs),
            "by_role": {g: {"S5": float(res.e[sc.role == g].mean()),
                            "change_from_full": N.paired_contrast_safe(
                                res.e[sc.role == g], p.res.e[sc.role == g], cl[sc.role == g],
                                ctx.bs)}
                        for g in N.ROLES if (sc.role == g).any()}}
        sc._emb.pop(name, None)
    return out


def d4_block(ctx: X.Ctx, d: SimpleNamespace, halves: dict, arm: str, sc: R8.Scenario,
             p: SimpleNamespace) -> dict:
    """D4: Z_loc / Z_team alignment overall and by role, width-class change rate between the two
    parts by role, and S_5 by role x season-width cell."""
    res, mask = p.res, d.mask
    cluster = sc.cluster[res.rows]
    comparators = {"Z_loc": [e["D"] for e in sc.emb("X2_location_only")], "Z_team": sc.z_team_D()}
    align = {}
    for name, (d0, d1) in comparators.items():
        z0, _ = S.tie_weights(d0, mask, K, res.rows)
        z1, _ = S.tie_weights(d1, mask, K, res.rows)
        vals = S.alignment_values(res, z0, z1)
        entry = {"overall": S.alignment_summary(vals, res, ctx.bs, sc.cluster), "by_role": {}}
        for g in N.ROLES:
            sel = sc.role[res.rows] == g
            if sel.any():
                entry["by_role"][g] = {"AG_Z": R8.interval_of(vals["AG"][sel], cluster[sel], ctx),
                                       "S_5_Z": R8.interval_of(vals["S_Z"][sel], cluster[sel],
                                                               ctx)}
        align[name] = entry
    change = {}
    for ref, qry in ((0, 1), (1, 0)):
        gw, qw = X.half_width(ctx, halves[arm], d.ids, ref, qry)
        diff = (gw.reindex(d.ids) != qw.reindex(d.ids)).to_numpy()
        change[f"direction_{ref}to{qry}"] = {
            "overall": float(diff.mean()),
            **{g: float(diff[sc.role == g].mean()) for g in N.ROLES if (sc.role == g).any()}}
    cells = {}
    for g in N.ROLES:
        for w in sorted(pd.unique(sc.width)):
            sel = (sc.role[res.rows] == g) & (sc.width[res.rows] == w)
            if sel.any():
                cells[f"{g}|{w}"] = {"n": int(sel.sum()),
                                     **R8.interval_of(res.e[sel], cluster[sel], ctx)}
    return {"alignment": align, "width_class_change_rate": change,
            "S5_by_role_x_width": cells}


def shortlist_block(ctx: X.Ctx, d: SimpleNamespace, p: SimpleNamespace) -> dict:
    sc = p.sc
    cons = p.consensus
    return {"weighted_c10": {"overall": N.size_distribution(cons["weighted"]),
                             "by_role": {g: N.size_distribution(cons["weighted"][sc.role == g])
                                         for g in N.ROLES if (sc.role == g).any()}},
            "candidates_in_both_top10_any_weight": {
                "overall": N.size_distribution(cons["any"]),
                "by_role": {g: N.size_distribution(cons["any"][sc.role == g])
                            for g in N.ROLES if (sc.role == g).any()}}}


def bands_block(ctx: X.Ctx, d: SimpleNamespace, p3: SimpleNamespace) -> tuple[dict, dict]:
    sc = p3.sc
    c10 = p3.res10.c
    t = d.tables["E3"].reindex(sc.ids)
    minpart = np.minimum(t["minutes_0"], t["minutes_1"]).to_numpy()
    stab, expo = N.stability_band(c10, tuple(CFG["bands"]["stability_cuts_c10"])), \
        N.exposure_band(minpart)
    block = {"stability_cuts_c10": CFG["bands"]["stability_cuts_c10"],
             "exposure_definition": CFG["bands"]["exposure"],
             "counts_role_stability_exposure": N.band_crosstab(stab, expo, sc.role),
             "share_stable_by_exposure_band": {
                 b: float((stab[expo == b] == "stable").mean()) for b in ("low", "mid", "high")
                 if (expo == b).any()}}
    return block, {"stability": stab, "exposure": expo}


def explanation_block(sc: R8.Scenario, p3: SimpleNamespace, mask: np.ndarray) -> dict:
    """Block-level explanation of the E3 top-10 neighbours (aggregate, existing decompose)."""
    return R8.explanation_block(sc, p3.res10, mask)


def local_files(ctx: X.Ctx, d: SimpleNamespace, p3: SimpleNamespace, bands: dict) -> dict:
    """Player-level, LOCAL ONLY (data/interim/wp9). Never part of the aggregate report."""
    sc = p3.sc
    res = p3.res10
    ids = sc.ids
    recs = []
    for pos in range(sc.n):
        cons = np.flatnonzero((res.w0[pos] > 0) & (res.w1[pos] > 0))
        recs.append({"profile_id": str(ids[pos]), "role": str(sc.role[pos]),
                     "c10_E3": float(res.c[pos]), "stability_band": str(bands["stability"][pos]),
                     "exposure_band": str(bands["exposure"][pos]),
                     "consensus_candidates_E3": [str(ids[j]) for j in cons]})
    return {"note": "player-level, ignored by Git, never committed", "queries": recs}


def run_analyses(ctx: X.Ctx, mode: str) -> tuple[dict, dict, set]:
    d = build_design(ctx)
    pop = population_report(ctx, d)
    pools = pool_report(ctx, d)
    arms_meta = arm_metadata(ctx, d)
    stops = stop_conditions(pop, pools, arms_meta["E2"]["home_share"])
    if not stops["all_clear"]:
        raise RuntimeError(f"stop condition(s) violated before any result: {stops}")
    S.check_memory_budget(d.sc.n, 23, CFG["resources"]["ceiling_mb"])
    forbidden = {str(x) for x in d.ids} | {str(x) for x in ctx.attrs["team"].dropna().unique()} \
        | {str(x) for x in ctx.attrs["player"].dropna().unique()} \
        | {str(x) for x in ctx.pmc["match_id"].unique()}
    log("setup done")
    results: dict = {"population": pop, "pools": pools,
                     "design_integrity": design_integrity(d, ctx), "stop_conditions": stops}
    # ---- arms ------------------------------------------------------------------------------------
    ctx.configs.update(N.block_drop_configs(ctx.configs[PRIMARY]))
    halves, arms, priv = {}, {}, {}
    for arm in ARMS:
        halves[arm] = ctx.halves(d.labels[arm])
        arms[arm], priv[arm] = analyse_arm(arm, ctx, d, halves[arm])
        arms[arm]["design"] = arms_meta[arm]
        log(f"arm {arm} done")
    results["arms"] = arms
    results["contrasts"] = contrasts_block(ctx, priv)
    log("STAGE arms and contrasts DONE")
    # ---- exposure curve --------------------------------------------------------------------------
    results["exposure_curve"] = curve_block(ctx, d)
    log("STAGE exposure curve DONE")
    # ---- defender diagnostics (D1-D4), practical usability ----------------------------------
    diag: dict = {"status": "descriptive; exploratory; no outcome-driven feature changes"}
    for arm in CFG["diagnostics"]["D1"]["arms"]:
        diag.setdefault("D1_feature_reliability_by_role", {})[arm] = d1_block(ctx, d, halves, arm)
        diag.setdefault("D2_block_ablation", {})[arm] = d2_block(ctx, d, priv[arm].sc, priv[arm])
        diag.setdefault("D4_team_and_deployment", {})[arm] = d4_block(
            ctx, d, halves, arm, priv[arm].sc, priv[arm])
        log(f"diagnostics {arm} done")
    diag["D3_exposure"] = {"curve_by_role": "see exposure_curve.levels_minutes_per_part.by_role",
                           "per_part_by_role": {a: results["arms"][a]["design"]["by_role"]
                                                for a in ARMS}}
    results["defender_diagnostics"] = diag
    p3 = priv["E3"]
    bands, band_arrays = bands_block(ctx, d, p3)
    cfgu = CFG["usability"]
    results["practical_usability"] = {
        "floor": N.usability_floor(p3.res10.c, p3.sc.role, p3.sc.cluster, ctx.bs,
                                   cfgu["min_shared_neighbours"], cfgu["floor_share"],
                                   cfgu["roles_required"]),
        "floor_definition": {k_: cfgu[k_] for k_ in ("arm", "k", "min_shared_neighbours",
                                                      "floor_share", "roles_required", "status")},
        "random_list_reference_share_c10_ge_3_by_role": {
            g: v["hypergeometric_share_ge_3"]
            for g, v in results["arms"]["E3"]["k_table"]["k10"]["by_role"].items()},
        "k_table_by_arm": {a: results["arms"][a]["k_table"] for a in ("E0", "E1", "E3")},
        "consensus_shortlist": {a: shortlist_block(ctx, d, priv[a]) for a in ("E1", "E3")},
        "flags": bands, "block_explanation_E3_top10": explanation_block(p3.sc, p3, d.mask),
        "caveat": "part-level overlap measures lists built from about a third to a half of the "
                  "season, so it understates full-season stability"}
    log("STAGE diagnostics DONE")
    results["limitations"] = limitations()
    local = local_files(ctx, d, p3, band_arrays)
    if mode == "dryrun":
        results["synthetic_expectations"] = synthetic_expectations(results)
    assert_no_identifiers(results, forbidden)
    return results, local, forbidden


def limitations() -> dict:
    return {"status": "exploratory and hypothesis-generating; cannot change, rescue or replace the "
                      "frozen WP8 verdict (C1 inconclusive, S5 = 0.988)",
            "E1star_vs_E2": "a design contrast, not a causally isolated estimate of shared-match "
                            "dependence",
            "temporal": "confounded with player change, coaching, deployment, opposition, form, "
                        "injuries and season phase",
            "inference": "the team-cluster bootstrap ignores candidate-side and shared-match "
                         "dependence, so its intervals are descriptive with uncalibrated coverage; "
                         "the full-deletion jackknife SE is a conservative marker (about twice the "
                         "empirical SD under synthetic noise); no p-values",
            "style": "reproducibility of neighbourhoods says nothing about genuine playing-style "
                     "similarity"}


# ==============================================================================================
# Dry run: synthetic expectations (every feature is noise)
# ==============================================================================================
def synthetic_expectations(res: dict) -> dict:
    """What each statistic SHOULD be when every half-level feature is independent noise.

    Hard (registered stop condition, section 7): overall S_5 of every arm, every overall contrast
    and the exposure curve within +-0.05 of 0. Soft (reported, never a stop): role-level values must
    be consistent with 0 given their own bootstrap interval (about 5% will not be), Z_loc alignment
    about 0, Z_team S_5^Z consistent with 0 given its own interval (every member of a team shares
    one vector, so only about 98 independent random vectors exist per half and its team-bootstrap SE
    is about 0.05; with uneven team sizes the structural excess over k^2/m exists but is negligible
    for the few same-class members per team in G_rw pools), the width-class
    change rate about 0.5 (C4 is independent noise per part), E2 crossing exactly 0, and the
    usability share close to the ROLE-SPECIFIC random-list hypergeometric share (far below 20%;
    smaller pools, e.g. forwards, give a larger random-list share)."""
    tol = CFG["stop_conditions"]["noise_dryrun_abs_tolerance"]
    hard, soft = {}, {}
    for a, v in res["arms"].items():
        hard[f"S5_{a}"] = abs(v["S5"]["estimate"]) <= tol
        for g, s in v["S5_by_role"].items():
            soft[f"S5_{a}_{g}_ci_contains_0"] = _contains0(s)
    for n_, v in res["contrasts"].items():
        hard[f"contrast_{n_}"] = abs(v["overall"]["estimate"]) <= tol
        for g, s in v["by_role"].items():
            soft[f"contrast_{n_}_{g}_ci_contains_0"] = _contains0(s)
    for t, lv in res["exposure_curve"]["levels_minutes_per_part"].items():
        hard[f"curve_S5_{t}"] = abs(lv["S5_mean_of_repeats"]) <= tol
    hard["curve_contrast"] = abs(res["exposure_curve"]["contrast_S5_hi_minus_lo"]["overall"]
                                 ["estimate"]) <= tol
    dg = res["defender_diagnostics"]
    for arm, blocks in dg["D2_block_ablation"].items():
        for name, v in blocks.items():
            soft[f"D2_{arm}_{name}_change_ci_contains_0"] = _contains0(v["change_from_full"])
    for arm, v in dg["D4_team_and_deployment"].items():
        for dirn, rates in v["width_class_change_rate"].items():
            soft[f"D4_{arm}_{dirn}_width_change_near_half"] = abs(rates["overall"] - 0.5) <= 0.1
        loc = v["alignment"]["Z_loc"]["overall"]
        soft[f"D4_{arm}_Z_loc_AG_ci_contains_0"] = _contains0(loc["AG_Z"])
        soft[f"D4_{arm}_Z_team_AG_ci_contains_0"] = _contains0(
            v["alignment"]["Z_team"]["overall"]["AG_Z"])
        soft[f"D4_{arm}_Z_team_S5Z_ci_contains_0"] = _contains0(
            v["alignment"]["Z_team"]["overall"]["S_5_Z"])
    for arm in ("E1", "E3"):
        for col, row in dg["D1_feature_reliability_by_role"][arm].items():
            for role, val in row.items():
                if val is not None:
                    n = res["population"]["by_role"][role]
                    bound = 4 / np.sqrt(max(n - 1, 1))
                    soft[f"D1_{arm}_{col}_{role}_within_4_se"] = abs(val) <= bound
    pu = res["practical_usability"]
    soft["usability_trigger_false"] = pu["floor"]["trigger_two_of_three"] is False
    ref = res["arms"]["E3"]["k_table"]["k10"]["by_role"]
    for g, v in pu["floor"]["roles"].items():
        h = ref[g]["hypergeometric_share_ge_3"]          # role-specific pools: FW pools are smaller
        bound = 4 * np.sqrt(h * (1 - h) / max(v["eligible"], 1)) + 0.01
        soft[f"usability_{g}_share_within_4_binomial_sd_of_random_list"] = \
            abs(v["share"] - h) <= bound
    for a in ("E2",):
        soft[f"match_sharing_{a}_crossing_exactly_0"] = \
            res["arms"][a]["design"]["match_sharing"]["share_crossing_B2"] == 0.0
    out = {"hard_stop_checks": hard, "soft_reported_checks": soft,
           "all_hard_checks_pass": all(hard.values()),
           "soft_checks_failed": sorted(k for k, v in soft.items() if not v),
           "n_soft_checks": len(soft)}
    if not out["all_hard_checks_pass"]:
        raise RuntimeError("noise dry run outside the registered +-0.05 bound (stop condition): "
                           f"{sorted(k for k, v in hard.items() if not v)}")
    return out


def _contains0(stat: dict) -> bool:
    ci = stat.get("ci95")
    return True if ci is None else bool(ci[0] <= 0 <= ci[1])


# ==============================================================================================
def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    for flag in ("--check", "--dryrun", "--execute"):
        g.add_argument(flag, action="store_true")
    args = ap.parse_args(argv)
    mode = "check" if args.check else "dryrun" if args.dryrun else "execute"
    if mode == "execute":
        guard_execute()                                   # before ANY feature table is loaded
    t0 = time.time()
    blobs = check_protocols()
    if mode != "execute":
        W.NOISE.append(np.random.default_rng(CFG["seeds"]["noise"]))
    log(f"start wp9 {mode}; {blobs}")
    ctx = R8.context()
    if mode != "execute":
        R8.assert_noise_features(ctx.H)
    log("inputs loaded")
    rep: dict = {"mode": mode, **blobs, **provenance(),
                 "execution_authorised": CFG["execution_authorised"]}
    INTERIM.mkdir(parents=True, exist_ok=True)
    violated = False
    if mode == "check":
        rep["status"] = "metadata-only check; no distance computed"
        rep["check"] = check_mode(ctx)
        violated = not rep["check"]["stop_conditions"]["all_clear"]
        path = INTERIM / "check.json"
    else:
        results, local, _ = run_analyses(ctx, mode)
        rep["results"] = results
        rep["result_digest_sha256"] = hashlib.sha256(json.dumps(
            clean(results), sort_keys=True).encode()).hexdigest()
        if mode == "dryrun":
            rep["status"] = ("TECHNICAL DRY RUN: every half-level feature replaced by noise; not a "
                             "result")
            path = INTERIM / "dryrun.json"
            (INTERIM / "dryrun_local.json").write_text(json.dumps(clean(local), indent=1),
                                                       encoding="utf-8")
        else:
            rep["status"] = ("WP9 exploratory execution: hypothesis-generating diagnostics; "
                             "aggregates only")
            (INTERIM / "wp9_player_level_LOCAL_ONLY.json").write_text(
                json.dumps(clean(local), indent=1), encoding="utf-8")
            path = reports_dir() / "wp9" / "wp9_results.json"
            path.parent.mkdir(parents=True, exist_ok=True)
    rep["memory"], rep["runtime_seconds"] = P12.MEM_LOG, r(time.time() - t0)
    path.write_text(json.dumps(clean(rep), indent=1), encoding="utf-8")
    log(f"STAGE {mode} DONE")
    if violated:
        raise SystemExit("a registered stop condition is violated (see the check output)")


if __name__ == "__main__":
    main()
