"""Phase 1.2b: descriptive playing-style features and their empirical validation.

Two stages, so that memory stays bounded:

* ``prepare``: build the Phase 1.2a foundation once, then process **one league at a time**:
  compute indicators once per league and set-piece window, count them per player-match with
  ``numpy.bincount``, **reconcile every count against the source events**, write intermediate
  tables to data/interim/phase1_2b/ (ignored by Git) and free the memory.
* ``analyze``: read only the intermediate tables (never the events) and run the validation.

Each step logs process memory (working set and committed memory) to the log, unbuffered. The
script aborts with a clear message if committed memory passes FPDNA_MAX_COMMIT_MB (default
7000), instead of paging indefinitely. Success is marked by an explicit "STAGE <name> DONE"
line, not by the exit code alone.

No similarity, distances, clustering, embeddings, rankings or corrections.

Usage:  python -u scripts/build_phase1_2b.py --stage prepare|analyze|all
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import time

import numpy as np
import pandas as pd

from fpdna.audit.minutes import period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.features import validation as V
from fpdna.features.compute import DUEL_FREE, FEATURES, GRID_FEATURES, aggregate, compute
from fpdna.features.counts import (
    SET_PIECE_WINDOWS,
    add_tag_flags,
    indicators,
    location_descriptors,
    player_match_counts,
)
from fpdna.foundation import context
from fpdna.foundation.events import clean_events
from fpdna.foundation.exposure import (
    classify_unrecorded,
    exposure_bounds,
    flag_suspect_events,
    primary_counts,
    profile_bounds,
)
from fpdna.foundation.player_match import DEFAULT_TOLERANCE, build_player_match
from fpdna.foundation.timebase import BASES
from fpdna.paths import data_dir, reports_dir

SEED = 20261111
THRESHOLD = 900
MINUTE_TARGETS = (300, 450, 600, 900, 1200)
MINUTE_REPS = 5
RANDOM_SPLITS = 20
N_BOOT = 200
D_MINS = (0, 10, 20, 30, 50)
QUAL_VARIANTS = {"30min_15act": (30, 15), "20min_10act": (20, 10), "45min_20act": (45, 20)}
ATTACKING = {"D1", "D4", "D5", "D6"}  # possession-scaled by own possession (diagnostic only)
DEFENDING = {"D2", "D3"}              # scaled by opponent possession (diagnostic only)
MAX_COMMIT_MB = float(os.environ.get("FPDNA_MAX_COMMIT_MB", 7000))
EV_COLUMNS = ["event_id", "match_id", "team_id", "player_id", "period", "event_sec",
              "type_name", "subtype_clean", "tags", "x_clean", "y_clean", "end_x_clean",
              "end_y_clean", "countable", "countable_primary", "in_regulation", "in_play",
              "attributed", "file_key", "dq_r01_duplicate", "dq_off_pitch_event",
              "dq_attribution_suspect"]


def inter_dir():
    d = data_dir() / "interim" / "phase1_2b"
    d.mkdir(parents=True, exist_ok=True)
    return d


def memory_mb() -> dict:
    """Working set and committed (private) memory of this process, Windows only."""
    try:
        import ctypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC()
        c.cb = ctypes.sizeof(c)
        # Declare types: on 64-bit Windows an undeclared HANDLE is truncated and the call
        # fails silently, leaving the structure at zero.
        get_proc = ctypes.windll.kernel32.GetCurrentProcess
        get_proc.restype = ctypes.c_void_p
        get_info = ctypes.windll.psapi.GetProcessMemoryInfo
        get_info.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
        get_info.restype = ctypes.c_int
        if not get_info(get_proc(), ctypes.byref(c), c.cb):
            return {}
        mb = 2 ** 20
        return {"ws": c.WorkingSetSize / mb, "peak_ws": c.PeakWorkingSetSize / mb,
                "commit": c.PagefileUsage / mb, "peak_commit": c.PeakPagefileUsage / mb}
    except Exception:  # noqa: BLE001 - non-Windows: memory logging is optional
        return {}


MEM_LOG: list[dict] = []


def log(step: str) -> None:
    m = memory_mb()
    MEM_LOG.append({"step": step, **{k: round(v) for k, v in m.items()}})
    print(f"[{time.strftime('%H:%M:%S')}] {step} | " +
          " ".join(f"{k}={v:.0f}MB" for k, v in m.items()), flush=True)
    if m and m["commit"] > MAX_COMMIT_MB:
        raise MemoryError(f"committed memory {m['commit']:.0f} MB exceeds "
                          f"FPDNA_MAX_COMMIT_MB={MAX_COMMIT_MB:.0f} at step '{step}'")


def r(x, n=4):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


# =============================================================================================
# Stage 1: prepare (league by league, reconciled)
# =============================================================================================
def prepare() -> None:
    out = inter_dir()
    log("start prepare")
    events = load_all_events(DOMESTIC_LEAGUES)
    mt = load_matches()
    players = load_players()
    m = mt["matches"][mt["matches"]["file_key"].isin(DOMESTIC_LEAGUES)]
    ids = set(m["match_id"])
    apps = mt["appearances"][mt["appearances"]["match_id"].isin(ids)]
    subs = mt["substitutions"][mt["substitutions"]["match_id"].isin(ids)]
    tms = mt["team_matches"][mt["team_matches"]["match_id"].isin(ids)]
    lengths = period_lengths(events)
    log("events loaded")
    ev = clean_events(events, lengths)
    del events
    gc.collect()
    log("events cleaned")
    pm = build_player_match(ev, apps, subs, lengths, m, tms, players)
    cls = classify_unrecorded(pm, subs, ev)
    ev = flag_suspect_events(ev, cls)
    pm = primary_counts(exposure_bounds(pm, ev, subs, lengths, cls, DEFAULT_TOLERANCE), ev)
    pm = pm.merge(m[["match_id", "dateutc"]], on="match_id", how="left")
    pm["profile_id"] = (pm["player_id"].astype(str) + "-" + pm["competition_id"].astype(str)
                        + "-" + pm["season_id"].astype(str))
    log("player-match foundation built")
    ev = add_tag_flags(ev[EV_COLUMNS]).drop(columns="tags")
    gc.collect()
    log("events slimmed")

    context.possession_estimates(ev).to_parquet(out / "possession.parquet")
    duels = ev[(ev["type_name"] == "Duel") & ev["in_play"] & ev["in_regulation"]]
    duels.assign(u=~duels["attributed"]).groupby("team_id")["u"].mean() \
        .rename("unattributed_share").to_frame().to_parquet(out / "team_unattributed.parquet")
    log("possession and duel attribution written")

    recon: dict = {"leagues": {}, "checks": {}}
    parts: dict = {w: [] for w in SET_PIECE_WINDOWS}
    loc_parts: dict = {k: [] for k in QUAL_VARIANTS}
    pm_pairs = set(zip(pm["match_id"], pm["player_id"], strict=True))
    for lg in DOMESTIC_LEAGUES:
        e = ev[ev["file_key"] == lg]
        pm_l = pm[pm["league"] == lg]
        lr = {"events": int(len(e))}
        for w in SET_PIECE_WINDOWS:
            ind = indicators(e, w)
            c = player_match_counts(e, w, ind)
            reg = e["in_regulation"].to_numpy(bool)
            mism = [col for col in ind.columns
                    if c[f"{col}__actual"].sum() != int(ind[col].sum())
                    or c[f"{col}__regulation"].sum() != int((ind[col].to_numpy() & reg).sum())]
            dup = int(c.duplicated(["match_id", "player_id"]).sum())
            lr[f"window_{w}s"] = {
                "player_match_rows": int(len(c)), "duplicate_keys": dup,
                "columns_not_reconciled": mism,
                "regulation_exceeds_actual": int(sum(
                    (c[f"{k}__regulation"] > c[f"{k}__actual"]).sum() for k in ind.columns)),
                "open_play_actions": int(ind["act"].sum()),
            }
            if mism or dup:
                raise AssertionError(f"{lg} window {w}: reconciliation failed {lr}")
            parts[w].append(c)
            if w == 0:
                for k, (mm, na) in QUAL_VARIANTS.items():
                    loc_parts[k].append(location_descriptors(e, pm_l, mm, na, ind))
            del ind, c
            gc.collect()
        recon["leagues"][lg] = lr
        del e
        gc.collect()
        log(f"league {lg} counted and reconciled")

    for w, ps in parts.items():
        c = pd.concat(ps, ignore_index=True)
        c.to_parquet(out / f"counts_w{w}.parquet")
        if w == 0:
            keyed = set(zip(c["match_id"], c["player_id"], strict=True))
            attributed = c[c["player_id"] != 0]
            recon["checks"] = {
                "player_match_rows_with_events": int(len(c)),
                "attributed_pairs_missing_from_player_match_table": int(len(
                    set(zip(attributed["match_id"], attributed["player_id"], strict=True))
                    - pm_pairs)),
                "unattributed_rows_with_open_play_actions": int(
                    c.loc[c["player_id"] == 0, "act__actual"].sum()),
                "open_play_actions_total": int(c["act__actual"].sum()),
                "open_play_actions_in_events": int((ev["countable_primary"]
                                                    & ev["type_name"].isin(
                                                        ["Pass", "Duel", "Shot",
                                                         "Others on the ball"])).sum()),
                "distinct_pairs": len(keyed),
            }
    for k, ps in loc_parts.items():
        d = pd.concat(ps, ignore_index=True).merge(
            pm[["match_id", "player_id", "profile_id"]], on=["match_id", "player_id"])
        d.to_parquet(out / f"location_{k}.parquet")
    keep = ["profile_id", "match_id", "player_id", "team_id", "league", "competition_id",
            "season_id", "role_code", "dateutc", "in_primary_rates", "exposure_reliable",
            "exposure_class", "unrecorded_class"] + \
        [f"minutes_{k}__{b}" for k in ("lo", "hi") for b in BASES]
    pm[keep].to_parquet(out / "player_match.parquet")
    pb = profile_bounds(pm)
    pb["profile_id"] = (pb["player_id"].astype(str) + "-" + pb["competition_id"].astype(str)
                        + "-" + pb["season_id"].astype(str))
    pb.to_parquet(out / "profile_bounds.parquet")
    tms.to_parquet(out / "team_matches.parquet")
    c0 = recon["checks"]
    if c0["open_play_actions_total"] != c0["open_play_actions_in_events"] or \
            c0["attributed_pairs_missing_from_player_match_table"] or \
            c0["unattributed_rows_with_open_play_actions"]:
        raise AssertionError(f"global reconciliation failed: {c0}")
    recon["memory"] = MEM_LOG
    (reports_dir() / "phase1_2b").mkdir(parents=True, exist_ok=True)
    (reports_dir() / "phase1_2b" / "reconciliation.json").write_text(
        json.dumps(recon, indent=2), encoding="utf-8")
    log("intermediate tables written")
    print("STAGE prepare DONE", flush=True)


# =============================================================================================
# Stage 2: analyze (no events in memory)
# =============================================================================================
def with_counts(rows: pd.DataFrame, counts: pd.DataFrame) -> pd.DataFrame:
    keep = ["profile_id", "match_id", "player_id", "team_id", "dateutc"] + \
        [f"minutes_{k}__{b}" for k in ("lo", "hi") for b in BASES]
    out = rows[keep].merge(counts, on=["match_id", "player_id"], how="left")
    num = [c for c in counts.columns if c.endswith(("__regulation", "__actual"))]
    out[num] = out[num].fillna(0)
    for b in BASES:
        out[f"minutes_mid__{b}"] = (out[f"minutes_lo__{b}"] + out[f"minutes_hi__{b}"]) / 2
    return out


DROP = ["match_id", "player_id", "team_id", "dateutc"]


def profile_table(pm: pd.DataFrame, pmc: pd.DataFrame, features) -> pd.DataFrame:
    agg = aggregate(pmc.drop(columns=DROP), ["profile_id"])
    feats = compute(agg, features)
    keys = pm.drop_duplicates("profile_id").set_index("profile_id")[
        ["player_id", "league", "competition_id", "season_id", "role_code"]]
    extra = [c for c in agg.columns if c.startswith(
        ("act__", "pass__", "cross__", "nc_pass_coord__", "act_coord__", "shot__",
         "duel_outcome__", "pass_acc_den__", "minutes_"))]
    return feats.join(keys).join(agg[extra])


def analyze() -> None:  # noqa: C901 - one linear analysis script
    t0 = time.time()
    src = inter_dir()
    rng = np.random.default_rng(SEED)
    log("start analyze")
    pm = pd.read_parquet(src / "player_match.parquet")
    tms = pd.read_parquet(src / "team_matches.parquet")
    counts = {w: pd.read_parquet(src / f"counts_w{w}.parquet") for w in SET_PIECE_WINDOWS}
    locs = {k: pd.read_parquet(src / f"location_{k}.parquet") for k in QUAL_VARIANTS}
    pos = pd.read_parquet(src / "possession.parquet")
    team_unat = pd.read_parquet(src / "team_unattributed.parquet")["unattributed_share"]
    pb = pd.read_parquet(src / "profile_bounds.parquet").set_index("profile_id")
    log("intermediates loaded")

    rows = pm[pm["in_primary_rates"] & (pm["minutes_hi__actual"] > 0)].copy()
    style = tuple(f for f in FEATURES if f.role == "style")
    all_feats = FEATURES + DUEL_FREE + GRID_FEATURES["6x4"] + GRID_FEATURES["3x3"]
    pmc = with_counts(rows, counts[0])
    prof = profile_table(pm, pmc, all_feats)
    prof = prof.join(pb[[f"eligibility_{t}__{b}" for t in (600, 900, 1500) for b in BASES]
                        + ["any_unreliable_exposure", "minutes_lo__regulation",
                           "minutes_hi__regulation"]].add_prefix("elig_"))
    team_mode = rows.groupby("profile_id")["team_id"].agg(lambda s: s.mode().iloc[0])
    n_teams = rows.groupby("profile_id")["team_id"].nunique()
    prof["team_id"], prof["single_team"] = team_mode, n_teams == 1
    loc = locs["30min_15act"].groupby("profile_id")[["D", "C"]].mean()
    prof["C3__regulation"], prof["C4__regulation"] = loc["D"], loc["C"]
    log("profile features computed")

    outfield = prof["role_code"] != "GK"
    s900 = prof[f"elig_eligibility_{THRESHOLD}__regulation"]
    scen = {"conservative": outfield & (s900 == "certainly_eligible"),
            "permissive": outfield & (s900 != "certainly_ineligible") & s900.notna()}
    E = prof[scen["conservative"]]
    role = prof["role_code"]
    location = prof[["C3__regulation", "C4__regulation"]]
    ids_c = prof.index[scen["conservative"]]
    rep: dict = {"seed": SEED, "eligible": {k: int(v.sum()) for k, v in scen.items()},
                 "table_dimensions": {
                     "player_match_rows_in_rates": int(len(pmc)),
                     "profiles": int(len(prof)), "profile_columns": int(prof.shape[1]),
                     "feature_columns": int(sum(c.endswith(("__regulation", "__actual"))
                                                for c in prof.columns))}}
    # Reconciliation: profile totals equal player-match totals.
    rep["season_reconciliation"] = {
        b: {k: bool(np.isclose(prof[f"{k}__{b}"].sum(), pmc[f"{k}__{b}"].sum()))
            for k in ("act", "pass", "cross", "nc_pass_coord", "shot")} for b in BASES}

    # ---------------- 1. Coverage and missingness (conservative, 900 regulation) -------------
    cov = {}
    for f in all_feats:
        for b in BASES:
            c = f"{f.fid}__{b}"
            if c in E:
                cov[c] = {"nan_share": r(E[c].isna().mean()), "median": r(E[c].median(), 5)}
    for b in BASES:
        cov[f"denominators__{b}"] = {
            d: [r(q, 0) for q in E[f"{d}__{b}"].quantile([.01, .05, .5])]
            for d in ("act", "pass", "nc_pass_coord", "act_coord", "shot")}
    lg = pmc["profile_id"].map(prof["league"])
    noncross = pmc["pass__regulation"] - pmc["cross__regulation"]
    cov["coordinate_exclusion_noncross_passes_by_league"] = (
        1 - pmc.groupby(lg)["nc_pass_coord__regulation"].sum() / noncross.groupby(lg).sum()
    ).round(5).to_dict()
    cov["cross_share_of_passes_by_league"] = (
        pmc.groupby(lg)["cross__regulation"].sum() / pmc.groupby(lg)["pass__regulation"].sum()
    ).round(4).to_dict()
    rep["coverage"] = cov
    log("coverage done")

    # ---------------- 2. Split-half reliability -----------------------------------------------
    def halves(labels: pd.Series, features, base=pmc):
        h = aggregate(base.assign(half=labels).drop(columns=DROP), ["profile_id", "half"])
        f = compute(h, features)
        return f.xs(0, level="half"), f.xs(1, level="half")

    order = pmc.sort_values("dateutc").groupby("profile_id").cumcount() % 2
    order = order.reindex(pmc.index)
    h0, h1 = halves(order, all_feats)
    lq = locs["30min_15act"].merge(pmc[["match_id", "player_id"]].assign(
        half=order.to_numpy()), on=["match_id", "player_id"])
    lh = lq.groupby(["profile_id", "half"])[["D", "C"]].mean()
    for col_, srcc in (("C3__regulation", "D"), ("C4__regulation", "C")):
        h0[col_], h1[col_] = lh[srcc].xs(0, level="half"), lh[srcc].xs(1, level="half")

    rel = {}
    for scen_name, mask in scen.items():
        ids = prof.index[mask]
        out = {}
        for c in [c for c in h0.columns if c.endswith(("__regulation", "__actual"))
                  and "_lo__" not in c and "_hi__" not in c]:
            a, b = h0[c].reindex(ids), h1[c].reindex(ids)
            v = V.reliability_views(a, b, role.reindex(ids), location.reindex(ids))
            if c.startswith(("C3", "C4")):
                v["location_residual"] = v["sb_location_residual"] = np.nan
            out[c] = {k: r(x) if isinstance(x, float) else x for k, x in v.items()}
        rel[scen_name] = out
    log("odd/even reliability done")
    boot = {}
    for f in FEATURES + DUEL_FREE:
        c = f"{f.fid}__regulation"
        lo, hi = V.bootstrap_within_role(h0[c].reindex(ids_c), h1[c].reindex(ids_c),
                                         role.reindex(ids_c), N_BOOT, rng)
        boot[c] = [r(lo), r(hi)]
    rep["split_half_odd_even"] = rel
    rep["split_half_bootstrap_within_role_95"] = boot
    log("bootstrap done")
    rs = {f"{f.fid}__regulation": [] for f in FEATURES + DUEL_FREE}
    for _ in range(RANDOM_SPLITS):
        lab = pmc.groupby("profile_id")["match_id"].transform(
            lambda s: pd.Series(rng.permutation(len(s)) % 2, index=s.index))
        a, b = halves(lab, FEATURES + DUEL_FREE)
        for c in rs:
            rs[c].append(V.within_strata(a[c].reindex(ids_c), b[c].reindex(ids_c),
                                         role.reindex(ids_c)))
    rep["split_half_random_within_role"] = {
        c: {"mean": r(np.nanmean(v)), "min": r(np.nanmin(v)), "max": r(np.nanmax(v))}
        for c, v in rs.items()}
    log("random splits done")

    # ---------------- 3. Stability by minutes -------------------------------------------------
    per_match = pmc[["profile_id", "match_id", "minutes_mid__regulation"]]
    per_match = per_match[per_match["profile_id"].isin(prof.index[outfield])]
    curve = {}
    for target in MINUTE_TARGETS:
        res = {f"{f.fid}__regulation": [] for f in style}
        res["n_profiles"] = []
        for _ in range(MINUTE_REPS):
            smp = V.disjoint_minute_samples(per_match, target, rng)
            if smp.empty:
                continue
            sub = pmc.merge(smp[["profile_id", "match_id", "sample"]],
                            on=["profile_id", "match_id"])
            h = aggregate(sub.drop(columns=DROP).rename(columns={"sample": "half"}),
                          ["profile_id", "half"])
            f = compute(h, style)
            a, b = f.xs(0, level="half"), f.xs(1, level="half")
            res["n_profiles"].append(len(a))
            for c in [k for k in res if k != "n_profiles"]:
                res[c].append(V.within_strata(a[c], b[c], role.reindex(a.index)))
        curve[str(target)] = {c: (r(np.nanmean(v)) if c != "n_profiles" else int(np.mean(v)))
                              for c, v in res.items() if v}
        log(f"minutes curve {target} done")
    rep["stability_by_minutes_within_role"] = curve

    # ---------------- 4. Team context ---------------------------------------------------------
    single = prof.index[scen["conservative"] & prof["single_team"]]
    team = prof.loc[single, "team_id"]
    team_pos = pos.groupby("team_id")[["pass_share__regulation",
                                       "on_ball_share__regulation"]].mean()
    tc = {}
    for f in style + DUEL_FREE:
        c = f"{f.fid}__regulation"
        v = prof.loc[single, c]
        within = v - v.groupby(role.reindex(single)).transform("mean")
        resid = V.residualize(v, location.reindex(single))
        d = {"icc_pooled": r(V.icc1(v, team)), "icc_within_role": r(V.icc1(within, team)),
             "icc_location_residual": r(V.icc1(resid, team))}
        for est in ("pass_share", "on_ball_share"):
            p = team.map(team_pos[f"{est}__regulation"])
            d[f"spearman_with_{est}_within_role"] = r(V.within_strata(
                v, p, role.reindex(single)))
            if f.fid in ATTACKING | DEFENDING:
                scale = 0.5 / p if f.fid in ATTACKING else 0.5 / (1 - p)
                adj = v * scale
                adj_w = adj - adj.groupby(role.reindex(single)).transform("mean")
                d[f"icc_within_role_adjusted_{est}"] = r(V.icc1(adj_w, team))
        tc[c] = d
    rep["team_context"] = {"single_team_profiles": int(len(single)), "features": tc}
    rep["possession_estimates_team_level_spearman"] = r(V.spearman(
        team_pos["pass_share__regulation"], team_pos["on_ball_share__regulation"]))
    log("team context done")

    # ---------------- 5. Duel-attribution sensitivity -----------------------------------------
    opp = tms[["match_id", "team_id"]].merge(tms[["match_id", "team_id"]].rename(
        columns={"team_id": "opp"}), on="match_id")
    opp = opp[opp["team_id"] != opp["opp"]]
    pm_opp = rows[["profile_id", "match_id", "team_id"]].merge(opp, on=["match_id", "team_id"])
    pm_opp["opp_unat"] = pm_opp["opp"].map(team_unat)
    opp_exposure = pm_opp.groupby("profile_id")["opp_unat"].mean()
    duel_sens = {}
    for f in [f for f in style if f.duel_dependent]:
        c = f"{f.fid}__regulation"
        v = prof.loc[ids_c, c]
        within = v - v.groupby(role.reindex(ids_c)).transform("mean")
        tu = prof.loc[ids_c, "team_id"].map(team_unat)
        duel_sens[c] = {
            "r2_team_unattributed_within_role": r(within.corr(tu) ** 2),
            "r2_opponent_unattributed_within_role": r(within.corr(opp_exposure.reindex(ids_c))
                                                      ** 2),
        }
    for a_, b_ in (("A1", "A1nd"), ("A5", "A5nd"), ("D2", "D2nd")):
        duel_sens[f"{a_}_vs_{b_}_within_role_spearman"] = r(V.within_strata(
            prof.loc[ids_c, f"{a_}__regulation"], prof.loc[ids_c, f"{b_}__regulation"],
            role.reindex(ids_c)))
    duel_sens["team_unattributed_share_range"] = [r(team_unat.min()), r(team_unat.max())]
    rep["duel_attribution"] = duel_sens
    log("duel attribution done")

    # ---------------- 6. Set-piece follow-up windows (R14) ------------------------------------
    r14 = {}
    for w in SET_PIECE_WINDOWS[1:]:
        pw = profile_table(pm, with_counts(rows, counts[w]), style)
        for f in style:
            c = f"{f.fid}__regulation"
            a, b = prof.loc[ids_c, c], pw.loc[ids_c, c]
            rel_change = ((b - a).abs() / a.abs()).replace(np.inf, np.nan)
            r14.setdefault(c, {})[f"{w}s"] = {
                "within_role_spearman": r(V.within_strata(a, b, role.reindex(ids_c))),
                "median_abs_rel_change": r(rel_change.median()),
            }
    rep["set_piece_windows"] = r14
    log("set-piece windows done")

    # ---------------- 7. Time basis and exposure-bound sensitivity -----------------------------
    basis = {}
    pooled_sd = prof.loc[ids_c, [f"{f.fid}__regulation" for f in style]].std()
    for f in style:
        cr, ca = f"{f.fid}__regulation", f"{f.fid}__actual"
        rhos = [V.spearman(g[cr], g[ca])
                for _k, g in prof.loc[ids_c].groupby(["league", "role_code"])]
        shift = ((prof.loc[ids_c, cr] - prof.loc[ids_c, ca]).groupby(
            prof.loc[ids_c, "league"]).mean() / pooled_sd[cr])
        rel_r = rel["conservative"].get(cr, {}).get("sb_within_role")
        rel_a = rel["conservative"].get(ca, {}).get("sb_within_role")
        d = {"min_spearman_league_role": r(np.nanmin(rhos)),
             "reliability_gain_actual_minus_regulation": r(rel_a - rel_r)
             if rel_a is not None and rel_r is not None else None,
             "league_shift_range_sd": r(shift.max() - shift.min())}
        if f.kind == "p90":
            lo = prof.loc[ids_c, f"{f.fid}_lo__regulation"]
            hi = prof.loc[ids_c, f"{f.fid}_hi__regulation"]
            d["exposure_bounds_within_role_spearman"] = r(V.within_strata(
                lo, hi, role.reindex(ids_c)))
            d["exposure_bounds_rel_width_p90"] = r(((hi - lo) / prof.loc[ids_c, cr])
                                                   .quantile(.9))
        basis[cr] = d
    rep["time_basis"] = basis

    # ---------------- 8. Eligibility scenarios -------------------------------------------------
    rep["eligibility_scenarios"] = {
        "reliability_sb_within_role": {
            f"{f.fid}__regulation": {k: rel[k][f"{f.fid}__regulation"]["sb_within_role"]
                                     for k in scen} for f in style},
        "league_composition": {k: prof.loc[v, "league"].value_counts(normalize=True).round(4)
                               .to_dict() for k, v in scen.items()},
        "role_composition": {k: prof.loc[v, "role_code"].value_counts().to_dict()
                             for k, v in scen.items()},
    }

    # ---------------- 9. Minimum denominators (T22) -------------------------------------------
    dm = {}
    share_feats = tuple(f for f in style if f.kind == "share")
    agg_h = aggregate(pmc.assign(half=order).drop(columns=DROP), ["profile_id", "half"])
    agg_s = aggregate(pmc.drop(columns=DROP), ["profile_id"])
    for dmin in D_MINS:
        a = compute(agg_h, share_feats, d_min=dmin / 2)
        a0, a1 = a.xs(0, level="half"), a.xs(1, level="half")
        season = compute(agg_s, share_feats, d_min=dmin)
        for f in share_feats:
            c = f"{f.fid}__regulation"
            dm.setdefault(c, {})[str(dmin)] = {
                "season_nan_share_conservative": r(season.loc[ids_c, c].isna().mean()),
                "sb_within_role": r(V.spearman_brown(V.within_strata(
                    a0[c].reindex(ids_c), a1[c].reindex(ids_c), role.reindex(ids_c))))}
    rep["minimum_denominator"] = dm
    log("minimum denominators done")

    # ---------------- 10. Location grid and qualification variants ----------------------------
    grid = {}
    for g, feats in GRID_FEATURES.items():
        vals = [rel["conservative"][f"{f.fid}__regulation"]["sb_within_role"] for f in feats]
        vals = [v for v in vals if v is not None]
        grid[g] = {"cells": len(feats), "median_sb_within_role": r(np.median(vals)),
                   "min_sb_within_role": r(np.min(vals)),
                   "cells_below_0.7": int(sum(v < 0.7 for v in vals))}
    qv = {}
    for k, d in locs.items():
        lm = d.groupby("profile_id")[["D", "C"]].mean().reindex(ids_c)
        qv[k] = {"profiles_with_location": int(lm["D"].notna().sum()),
                 "spearman_D_vs_default": r(V.spearman(lm["D"], loc["D"].reindex(ids_c))),
                 "spearman_C_vs_default": r(V.spearman(lm["C"], loc["C"].reindex(ids_c)))}
    rep["location_grid"] = grid
    rep["location_qualification_variants"] = qv

    # ---------------- 11. Performance-correlation diagnostic ----------------------------------
    rep["performance_correlation_within_role"] = {
        f"{f.fid}__regulation": {e: r(V.within_strata(
            prof.loc[ids_c, f"{f.fid}__regulation"], prof.loc[ids_c, f"{e}__regulation"],
            role.reindex(ids_c))) for e in ("E1", "E2")} for f in style}

    rep["memory"] = MEM_LOG
    rep["runtime_seconds"] = round(time.time() - t0, 1)
    prof.to_parquet(data_dir() / "processed" / "profile_features.parquet")
    path = reports_dir() / "phase1_2b" / "report.json"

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

    path.write_text(json.dumps(conv(rep), indent=2), encoding="utf-8")
    log("report written")
    print("STAGE analyze DONE", flush=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage", choices=["prepare", "analyze", "all"], default="all")
    stage = p.parse_args().stage
    if stage in ("prepare", "all"):
        prepare()
    if stage in ("analyze", "all"):
        MEM_LOG.clear()
        analyze()


if __name__ == "__main__":
    main()
