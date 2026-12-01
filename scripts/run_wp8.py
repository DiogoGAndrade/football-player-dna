"""WP8-2: Phase 3 Tier 1 player-to-player neighbourhood reproducibility.

Implements docs/phase3_similarity_protocol.md (v1.0, Tier 1 FROZEN) through configs/wp8_config.json.
The WP6/WP7 infrastructure is reused unchanged (scripts/run_wp6.py, scripts/run_wp7.py,
src/fpdna/retrieval/); the Phase 3 logic lives in src/fpdna/retrieval/similarity.py.

Modes (exactly one):
  --check    metadata only: protocol and config consistency, population, pool sizes, exclusions,
             resource estimate. No distance is computed (every feature is noise in memory anyway).
             Writes data/interim/phase3/check.json (ignored by Git).
  --dryrun   the full pipeline with EVERY FEATURE REPLACED BY NOISE (plus synthetic planted signal
             for the decision demonstration). Technical only: it carries no information about the
             real features. Writes data/interim/phase3/dryrun.json and local case files (ignored).
  --execute  the one scientific execution. REFUSES to run unless configs/wp8_config.json has
             "execution_authorised": true (set only after Diogo's explicit G4.12 execution
             authorisation), the working tree is clean and the protocol blob matches.
             Writes aggregates only to reports/phase3/wp8_results.json; player-level files go to
             data/interim/phase3 (ignored).

Success is marked by "STAGE <mode> DONE" and a logged Python exit code 0.

Usage:  python -u scripts/run_wp8.py --check | --dryrun | --execute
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
import build_phase1_2b as P12  # noqa: E402
import run_wp6 as W  # noqa: E402
import run_wp7 as X  # noqa: E402
import wp6_feasibility as FZ  # noqa: E402

from fpdna.paths import PROJECT_ROOT, data_dir, reports_dir  # noqa: E402
from fpdna.retrieval import core as C  # noqa: E402
from fpdna.retrieval import similarity as S  # noqa: E402
from fpdna.retrieval import wp7 as R7  # noqa: E402

CFG = json.loads((PROJECT_ROOT / "configs" / "wp8_config.json").read_text(encoding="utf-8"))
log = P12.log
r = P12.r
INTERIM = data_dir() / "interim" / "phase3"
K = CFG["k"]


# ==============================================================================================
# Guards and provenance
# ==============================================================================================
def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def check_protocols() -> dict:
    """Phase 3 protocol blob (frozen v1.0) plus the WP6 and WP7 protocol blobs."""
    blob = git("hash-object", CFG["protocol_path"])
    if blob != CFG["protocol_git_blob"]:
        raise RuntimeError(f"Phase 3 protocol changed: blob {blob} != frozen "
                           f"{CFG['protocol_git_blob']}")
    return {"phase3_protocol_blob": blob, **X.check_protocols()}


def check_config_consistency() -> None:
    """The transcription must agree with the inherited WP6/WP7 settings it reuses."""
    if CFG["bootstrap"]["n"] != X.CFG7["bootstrap"]["n"] or \
            CFG["bootstrap"]["seed"] != X.CFG7["bootstrap"]["seed"]:
        raise RuntimeError("bootstrap settings differ from the WP6/WP7 matrix")
    if CFG["random_splits"]["seed_base"] != W.CFG["random_split_seed_base"] or \
            CFG["random_splits"]["n"] != W.CFG["n_random_splits"]:
        raise RuntimeError("random-split settings differ from WP6")
    if CFG["registered_sensitivities"]["gap_split"]["per_part_min_minutes_lo"] != \
            X.CFG7["r2"]["per_part_min_minutes_lo"]:
        raise RuntimeError("gap-split minimum differs from WP7")


def guard_execute() -> None:
    """Refuse a real-data execution unless every authorisation condition holds."""
    if not CFG["execution_authorised"]:
        raise SystemExit("WP8 execution is not authorised (configs/wp8_config.json: "
                         "execution_authorised is false; G4.12 execution needs Diogo's approval).")
    if not CFG.get("execution_authorisation"):
        raise SystemExit("execution_authorised is true but execution_authorisation is empty.")
    if git("status", "--porcelain") != "":
        raise SystemExit("working tree is not clean: commit before the authorised execution.")
    if W.NOISE:
        raise SystemExit("noise mode is active; an execution must use the real features.")


def provenance() -> dict:
    files = ["scripts/run_wp8.py", "src/fpdna/retrieval/similarity.py", "configs/wp8_config.json",
             "scripts/run_wp7.py", "scripts/run_wp6.py", "src/fpdna/retrieval/wp7.py",
             "src/fpdna/retrieval/core.py", "src/fpdna/retrieval/inference.py",
             "configs/wp7_config.json", "configs/wp6_config.json",
             "docs/phase3_similarity_protocol.md"]
    return {"git_head": git("rev-parse", "HEAD"), "git_branch": git("rev-parse", "--abbrev-ref",
                                                                       "HEAD"),
            "working_tree_clean": git("status", "--porcelain") == "",
            "file_blobs": {f: git("hash-object", f) for f in files},
            "python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__,
            "command": "python -u scripts/run_wp8.py " + " ".join(sys.argv[1:]),
            "seeds": {"bootstrap": CFG["bootstrap"]["seed"],
                      "random_split_base": CFG["random_splits"]["seed_base"],
                      "case_files": CFG["case_files"]["seed"],
                      "shuffle_control": CFG["controls"]["shuffle_seed"]}}


def assert_noise_features(H: pd.DataFrame) -> None:
    """Dry-run safeguard: the half-level features must be standard-normal noise, not real."""
    cols = [c for c in H.columns if c not in W.KEEP and pd.api.types.is_numeric_dtype(H[c])]
    x = H[cols].to_numpy(float)
    if not (abs(float(np.nanmean(x))) < 0.1 and 0.9 < float(np.nanstd(x)) < 1.1):
        raise RuntimeError("dry-run safeguard: features do not look like noise; refusing to go on")


def clean(o):
    """JSON-ready copy: numpy to python, keys starting with '_' (private) dropped."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


# ==============================================================================================
# Context, scenario and helpers
# ==============================================================================================
def tertile(minutes: pd.Series, groups: np.ndarray) -> pd.Series:
    """Minutes tertile within role (E.1); identical to the metadata audit."""
    out = np.zeros(len(minutes), dtype=int)
    for g in np.unique(groups):
        idx = np.where(groups == g)[0]
        rk = minutes.iloc[idx].rank(method="first")
        out[idx] = np.minimum(2, ((rk - 1) * 3 / len(idx)).astype(int))
    return pd.Series(out, index=minutes.index)


def plant(H: pd.DataFrame, sigma: float | None) -> pd.DataFrame:
    """Dry-run only: give half 1 a synthetic copy of half 0's noise plus N(0, sigma^2) so a known
    reproducible structure exists (correlation 1 / sqrt(1 + sigma^2)). None leaves pure noise."""
    if sigma is None:
        return H
    cols = [c for c in H.columns if c not in W.KEEP and pd.api.types.is_numeric_dtype(H[c])]
    out = H.copy()
    x0 = out.xs(0, level="half")
    common = x0.index.intersection(out.xs(1, level="half").index)
    rng = np.random.default_rng(CFG["dryrun"]["planted_seed"])
    new = x0.loc[common, cols].to_numpy() + sigma * rng.normal(size=(len(common), len(cols)))
    out.loc[pd.MultiIndex.from_product([common, [1]]), cols] = new
    return out


class Scenario:
    """Population, season-level classes and cached distances for one set of halves."""

    def __init__(self, ctx: X.Ctx, H: pd.DataFrame, ids: pd.Index, tert: pd.Series | None = None):
        self.ctx, self.H, self.ids = ctx, H, pd.Index(ids)
        a = ctx.attrs.loc[self.ids]
        self.role, self.team = a["role"].to_numpy(), a["team"].to_numpy()
        self.league, self.player = a["league"].to_numpy(), a["player"].to_numpy()
        self.minutes = ctx.prof["minutes_mid__regulation"].reindex(self.ids).to_numpy(float)
        self.width = ctx.width.reindex(self.ids).to_numpy()
        self.tert = None if tert is None else tert.reindex(self.ids).to_numpy()
        self.cluster = ctx.cluster.loc[self.ids].to_numpy(int)
        self.base_ok = S.base_exclusion(self.player, self.team)
        self.cand = S.candidate_flags(self.player, self.minutes)
        self.pop = W.Population(H, self.ids, [], ctx.attrs)
        self._emb: dict = {}

    @property
    def n(self) -> int:
        return len(self.ids)

    def pools(self, name: str) -> S.PoolBuilder:
        cls = {"G_rw": (self.role, self.width), "G_role": (self.role,),
               "G_ctx": (self.role, self.width, self.tert)}[name]
        if name == "G_ctx" and self.tert is None:
            raise ValueError("G_ctx needs the minutes tertile of the primary population")
        return S.PoolBuilder(S.same_class(*cls), self.base_ok, self.cand)

    def emb(self, name: str) -> list[dict]:
        """Standardised vectors, column weights and within-half distances for both halves."""
        if name not in self._emb:
            cfg = self.ctx.configs[name]
            halves = []
            for h in (0, 1):
                zr, zq, w, _ = W.embed(self.pop, cfg, h, h)
                halves.append({"z": zq, "w": w, "D": C.distances(zq, zr, w, cfg["metric"])})
            self._emb[name] = halves
        return self._emb[name]

    def z_team_D(self) -> list[np.ndarray]:
        """Z_team: every row replaced by its half-team mean of the primary standardised vectors."""
        out = []
        for h, e in enumerate(self.emb("primary")):
            team_h = self.H.xs(h, level="half").reindex(self.ids)["team"].to_numpy()
            zt = R7.team_only_vectors(e["z"], team_h)
            out.append(C.distances(zt, zt, e["w"]))
        return out

    def z_exp_D(self) -> list[np.ndarray]:
        """Z_exp: half-level minutes_lo and matches, rank-standardised within role."""
        out = []
        for h in (0, 1):
            x = W.matrix(self.H, h, self.ids, ["minutes_lo", "matches"])
            z = C.RankStandardiser().fit(x, self.role).transform(x, self.role)
            out.append(C.distances(z, z, np.array([0.5, 0.5])))
        return out

    def reproducibility(self, cfg_name: str, pool: str, k: int,
                        mask: np.ndarray | None = None) -> tuple[S.Reproducibility, np.ndarray]:
        e = self.emb(cfg_name)
        mk = self.pools(pool).mask() if mask is None else mask
        return S.reproducibility(e[0]["D"], e[1]["D"], mk, k), mk


def context() -> X.Ctx:
    ctx = X.Ctx()
    ctx.width = X.season_width(ctx)
    return ctx


def population(ctx: X.Ctx) -> pd.Index:
    return ctx.Q[ctx.attrs.loc[ctx.Q, "single"].to_numpy()]


def interval_of(values: np.ndarray, cluster: np.ndarray, ctx: X.Ctx) -> dict:
    """Point estimate and bootstrap intervals; a stratum whose resamples can be empty gets no
    interval (as WP7's descriptive_stats)."""
    try:
        boot = S.team_bootstrap_means(ctx.bs, values, cluster)
        return S.interval_summary(float(np.mean(values)), boot)
    except ValueError as exc:
        return {"estimate": float(np.mean(values)), "interval": f"not computed ({exc})"}


# ==============================================================================================
# --check: metadata only
# ==============================================================================================
def check_mode(ctx: X.Ctx) -> dict:
    ids = population(ctx)
    tert = tertile(ctx.prof["minutes_mid__regulation"].reindex(ids), ctx.attrs.loc[ids, "role"]
                   .to_numpy())
    sc = Scenario(ctx, ctx.H, ids, tert)
    out: dict = {"population": int(sc.n), "expected": CFG["population"]["expected_queries"],
                 "queries_by_role": {k: int(v) for k, v in pd.Series(sc.role).value_counts()
                                     .items()}}
    same_person = (sc.player[:, None] == sc.player[None, :]) & ~np.eye(sc.n, dtype=bool)
    out["same_person_pairs"] = int(same_person.sum() // 2)
    out["candidates_after_dedup"] = int(sc.cand.sum())
    out["pools"] = {}
    for name in ("G_rw", "G_ctx", "G_role"):
        pb = sc.pools(name)
        m = pb.mask()
        no_dedup = S.PoolBuilder(pb.classes, pb.base_ok, np.ones(sc.n, bool)).mask()
        out["pools"][name] = {
            "with_dedup": S.check_pools(m, np.arange(sc.n), K, CFG["stop_conditions"]
                                        ["minimum_pool"]),
            "without_dedup_for_audit_comparison": {"min": int(no_dedup.sum(1).min()),
                                                   "median": float(np.median(no_dedup.sum(1))),
                                                   "max": int(no_dedup.sum(1).max())},
            "self_in_pool": bool(np.diag(m).any()),
            "teammate_in_pool": bool((m & (sc.team[:, None] == sc.team[None, :])).any()),
            "same_person_in_pool": bool((m & (sc.player[:, None] == sc.player[None, :])).any()),
            "season_class_symmetric": bool((pb.classes == pb.classes.T).all())}
    audit = json.loads((PROJECT_ROOT / "reports" / "phase3_gallery_audit"
                        / "gallery_audit.json").read_text(encoding="utf-8"))["season_level_pools"]
    out["matches_gallery_audit_without_dedup"] = {
        name: [audit[a]["min"], audit[a]["median"], audit[a]["max"]] == [
            out["pools"][name]["without_dedup_for_audit_comparison"][x]
            for x in ("min", "median", "max")]
        for name, a in (("G_rw", "G_role_width"), ("G_ctx", "G_role_width_tertile (G-ctx)"),
                        ("G_role", "G_role"))}
    out["queries_per_role_floor_ok"] = all(v >= CFG["stop_conditions"]["minimum_queries_per_role"]
                                           for v in out["queries_by_role"].values())
    out["bootstrap_resamples_nonempty"] = bool((ctx.bs.K[:, np.unique(sc.cluster)].sum(1)
                                                 > 0).all())
    out["resource_estimate_mb"] = S.check_memory_budget(sc.n, 23, CFG["resources"]["ceiling_mb"])
    out["distances_computed"] = False
    return out


# ==============================================================================================
# The registered analyses (shared by --dryrun and --execute)
# ==============================================================================================
def group_effects(res: S.Reproducibility, labels: np.ndarray, ctx: X.Ctx, cluster: np.ndarray,
                  ) -> dict:
    out = {}
    lab = labels[res.rows]
    for g in sorted(pd.unique(lab)):
        sel = lab == g
        out[str(g)] = {"n": int(sel.sum()), **interval_of(res.e[sel], cluster[res.rows][sel],
                                                          ctx)}
    return out


def shuffle_control(sc: Scenario, ctx: X.Ctx) -> dict:
    """Section J control: half-1 profile identities shuffled within role; S_5 must not be
    distinguishable from 0 (rule in the config)."""
    rng = np.random.default_rng(CFG["controls"]["shuffle_seed"])
    e0, e1 = sc.emb("primary")
    z1 = S.permute_rows_within(e1["z"], sc.role, rng)
    D1 = C.distances(z1, z1, e1["w"])
    mask = sc.pools("G_rw").mask()
    res = S.reproducibility(e0["D"], D1, mask, K)
    boot = S.team_bootstrap_means(ctx.bs, res.e, sc.cluster)
    ci = S.interval_summary(res.S, boot)
    ci["passed"] = bool(ci["ci95"][0] <= 0 <= ci["ci95"][1])
    ci["rule"] = CFG["controls"]["shuffle_pass_rule"]
    if not ci["passed"]:
        raise RuntimeError("label-shuffle control failed (S_5 not near 0): stop (protocol J)")
    return ci


def alignment_block(sc: Scenario, res: S.Reproducibility, mask: np.ndarray, ctx: X.Ctx) -> dict:
    comparators = {"Z_loc": [e["D"] for e in sc.emb("X2_location_only")],
                   "Z_team": sc.z_team_D(), "Z_exp": sc.z_exp_D()}
    out = {}
    for name, (d0, d1) in comparators.items():
        z0, _ = S.tie_weights(d0, mask, K, res.rows)
        z1, _ = S.tie_weights(d1, mask, K, res.rows)
        vals = S.alignment_values(res, z0, z1)
        out[name] = S.alignment_summary(vals, res, ctx.bs, sc.cluster)
    return out


def hub_block(sc: Scenario, res: S.Reproducibility, mask: np.ndarray, ctx: X.Ctx) -> dict:
    e0, e1 = sc.emb("primary")
    hub = S.hubness(res, mask, CFG["hubness"]["top_share"], CFG["hubness"]["flag_at"])
    pos = hub.pop("_hub_positions_private")
    rerun = S.hub_removed(e0["D"], e1["D"], mask, pos, K, res.rows)
    boot = S.team_bootstrap_means(ctx.bs, rerun.e, sc.cluster)
    hub["hub_removed_rerun"] = {
        "removed_candidates": int(len(pos)), **S.interval_summary(rerun.S, boot),
        "mean_random_list_count": float(rerun.e0.mean()),
        "note": "descriptive only: hubs are defined from the lists themselves"}
    return hub


def loto_block(sc: Scenario, res: S.Reproducibility, ctx: X.Ctx, se_boot: float,
               pseudo: dict) -> dict:
    e0, e1 = sc.emb("primary")
    teams = np.unique(sc.team)
    labels = [pseudo[t] for t in teams]
    qs = S.loto_query_side(res.e, sc.team[res.rows], teams)
    full = S.loto_full_deletion(e0["D"], e1["D"], sc.pools("G_rw"), sc.team, teams, res.rows, K)
    return {"never_changes_the_decision": True,
            "query_side": S.loto_summary(qs, labels, res.S),
            "full_deletion": S.loto_summary(full, labels, res.S, se_boot),
            "_per_team_values_local": {lab: [float(a), float(b)]
                                       for lab, a, b in zip(labels, qs, full, strict=True)}}


def composition_block(sc: Scenario, res: S.Reproducibility, mask: np.ndarray, ctx: X.Ctx) -> dict:
    out: dict = {"S_5_by_role": group_effects(res, sc.role, ctx, sc.cluster),
                 "S_5_by_league": group_effects(res, sc.league, ctx, sc.cluster)}
    for name, labels in (("same_league", sc.league), ("same_minutes_tertile", sc.tert)):
        cc = S.class_concordance(res, mask, labels)
        obs = (cc["half0"] + cc["half1"]) / 2
        base = cc["base_rate"]
        by = {}
        for g in sorted(pd.unique(sc.league[res.rows])):
            sel = sc.league[res.rows] == g
            by[str(g)] = {"n": int(sel.sum()), "observed_share": float(obs[sel].mean()),
                          "pool_base_rate": float(base[sel].mean())}
        out[name] = {"overall_observed_share": float(obs.mean()),
                     "overall_pool_base_rate": float(base.mean()),
                     "half0": float(cc["half0"].mean()), "half1": float(cc["half1"].mean()),
                     "by_query_league": by}
    return out


def explanation_block(sc: Scenario, res: S.Reproducibility, mask: np.ndarray) -> dict:
    cfg = sc.ctx.configs["primary"]
    fids = [f for cols in cfg["blocks"].values() for f in cols]
    blocks = [b for b, cols in cfg["blocks"].items() for _ in cols]
    groups = [S.feature_group(f) for f in fids]
    out = {}
    for h, (e, w) in enumerate(zip(sc.emb("primary"), (res.w0, res.w1), strict=True)):
        out[f"half{h}"] = {
            "by_block": S.neighbour_contrast(e["z"], e["w"], w, mask, res.rows, K, blocks),
            "by_e3_group": S.neighbour_contrast(e["z"], e["w"], w, mask, res.rows, K, groups)}
    return out


def case_files(sc: Scenario, res: S.Reproducibility, mask: np.ndarray, rs_ranks: dict) -> dict:
    """Player-level, LOCAL ONLY (data/interim/phase3). Never part of the aggregate report."""
    cfg = sc.ctx.configs["primary"]
    fids = [f for cols in cfg["blocks"].values() for f in cols]
    blocks = [b for b, cols in cfg["blocks"].items() for _ in cols]
    groups = [S.feature_group(f) for f in fids]
    sel = S.seeded_case_queries(sc.role[res.rows], res.c, CFG["case_files"]["seed"],
                                CFG["case_files"]["per_role"], CFG["case_files"]["extremes"])
    e = sc.emb("primary")
    records = []
    for kind, plist in sel.items():
        for p in plist:
            i = int(res.rows[p])
            nb = np.flatnonzero((res.w0[i] > 0) | (res.w1[i] > 0))
            rec = {"selection": kind, "profile_id": str(sc.ids[i]), "role": str(sc.role[i]),
                   "league": str(sc.league[i]), "c_5": float(res.c[p]), "neighbours": []}
            for j in nb:
                item = {"candidate_profile_id": str(sc.ids[j]),
                        "w_half0": float(res.w0[i, j]), "w_half1": float(res.w1[i, j]),
                        "rank_half0": S.rank_in_pool(e[0]["D"], mask, i, int(j)),
                        "rank_half1": S.rank_in_pool(e[1]["D"], mask, i, int(j)),
                        "random_split_ranks": rs_ranks.get((i, int(j)), [])}
                for h in (0, 1):
                    contrib = S.column_contributions(e[h]["z"][i], e[h]["z"][j], e[h]["w"])
                    ratio = S.column_contrast(e[h]["z"], e[h]["w"], i, int(j),
                                              np.flatnonzero(mask[i]))
                    order = np.argsort(ratio)
                    item[f"half{h}"] = {
                        "d2_by_block": S.decompose(contrib, blocks),
                        "d2_by_e3_group": S.decompose(contrib, groups),
                        "most_similar_columns_vs_random_pair": [fids[x] for x in order[:3]],
                        "least_similar_columns_vs_random_pair": [fids[x] for x in order[-3:]]}
                rec["neighbours"].append(item)
            records.append(rec)
    return {"display_rule": "never a single similarity score; always rank range, stability, "
                            "exposure and the scope line (one season, one provider, style not "
                            "quality, PROVISIONAL: internal reproducibility only)",
            "selection_positions": sel, "cases": records}


def random_split_block(ctx: X.Ctx, sc: Scenario, pairs: list[tuple[int, int]],
                       sigma: float | None) -> tuple[dict, dict]:
    """Descriptive: S_5 on 20 random splits (never pooled), per-repeat and fixed populations."""
    base, n = CFG["random_splits"]["seed_base"], CFG["random_splits"]["n"]
    halves, quals = [], []
    for i in range(1, n + 1):
        Hr = plant(W.build_halves(ctx.pmc, FZ.random_split(ctx.pmc, base + i), ctx.locs, ctx.pos),
                   sigma)
        halves.append(Hr)
        q = W.qualifying(Hr, ctx.cons, W.CFG["per_half_min_minutes_lo"])
        quals.append(q[ctx.attrs.loc[q, "single"].to_numpy()])
    fixed = quals[0]
    for q in quals[1:]:
        fixed = fixed.intersection(q)
    per_repeat, fixed_pop, rank_log = [], [], {p: [] for p in pairs}
    for Hr, q in zip(halves, quals, strict=True):
        for ids, store, record in ((q, per_repeat, True), (fixed, fixed_pop, False)):
            s2 = Scenario(ctx, Hr, ids)
            res, mk = s2.reproducibility("primary", "G_rw", K)
            store.append({"n": int(s2.n), "S_5": res.S})
            if record:
                e = s2.emb("primary")
                where = ids.get_indexer(sc.ids)
                for (i, j) in pairs:
                    pi, pj = where[i], where[j]
                    rank_log[(i, j)].append(
                        [float("nan")] * 2 if pi < 0 or pj < 0 else
                        [S.rank_in_pool(e[0]["D"], mk, int(pi), int(pj)),
                         S.rank_in_pool(e[1]["D"], mk, int(pi), int(pj))])
    def spread(rows, field):
        x = np.array([row[field] for row in rows], float)
        return {"mean": float(x.mean()), "sd": float(x.std(ddof=1)), "min": float(x.min()),
                "max": float(x.max())}
    block = {"note": "not independent experiments; no pooled test or interval; S_5 only",
             "per_repeat_population": {"n": spread(per_repeat, "n"),
                                       "S_5": spread(per_repeat, "S_5")},
             "fixed_population": {"size": int(len(fixed)), "S_5": spread(fixed_pop, "S_5")},
             "population_choice_flag": CFG["random_splits"]["note"]}
    return block, rank_log


def gap_block(ctx: X.Ctx, sigma: float | None) -> dict:
    """Registered sensitivity: early/late gap split, pools rebuilt on that population."""
    Hg = plant(ctx.halves(ctx.gap), sigma)
    Q2 = W.qualifying(Hg, ctx.cons, CFG["registered_sensitivities"]["gap_split"]
                      ["per_part_min_minutes_lo"])
    ids = Q2[ctx.attrs.loc[Q2, "single"].to_numpy()]
    sc = Scenario(ctx, Hg, ids)
    res, mk = sc.reproducibility("primary", "G_rw", K)
    S.check_pools(mk, res.rows, K, CFG["stop_conditions"]["minimum_pool"])
    return {"population": int(sc.n), "teams": int(len(np.unique(sc.team))),
            **S.confirmatory_result(res, ctx.bs, sc.cluster)}


def decision_demonstration(ctx: X.Ctx, ids: pd.Index, tert: pd.Series) -> dict:
    """Dry-run only: the decision rule on synthetic planted signal, to show that the pipeline can
    return supported, below-threshold and inconclusive without any change of method."""
    out = {}
    for s in CFG["dryrun"]["planted_sigmas"]:
        Hp = plant(ctx.H, None if s == 0.0 else s)
        sc = Scenario(ctx, Hp, ids, tert)
        res, _ = sc.reproducibility("primary", "G_rw", K)
        d = S.confirmatory_result(res, ctx.bs, sc.cluster)
        out[f"sigma_{s}"] = {k: d[k] for k in ("S", "verdict", "L_5th_percentile",
                                                "U_97_5th_percentile", "chance_check", "ladder")}
    return out


def pseudonyms(teams: np.ndarray) -> dict:
    rng = np.random.default_rng(CFG["pseudonym_seed"])
    perm = rng.permutation(len(teams))
    return {t: f"T{int(p) + 1:02d}" for t, p in zip(sorted(teams), perm, strict=True)}


def run_analyses(ctx: X.Ctx, mode: str) -> tuple[dict, dict]:
    sigma_main = None
    ids = population(ctx)
    if len(ids) != CFG["population"]["expected_queries"]:
        raise RuntimeError(f"population {len(ids)} != expected "
                           f"{CFG['population']['expected_queries']}: stop")
    tert = tertile(ctx.prof["minutes_mid__regulation"].reindex(ids),
                   ctx.attrs.loc[ids, "role"].to_numpy())
    sc = Scenario(ctx, ctx.H, ids, tert)
    pseudo = pseudonyms(np.unique(sc.team))
    S.check_memory_budget(sc.n, 23, CFG["resources"]["ceiling_mb"])
    pools = {name: sc.pools(name) for name in ("G_rw", "G_ctx", "G_role")}
    role_n = pd.Series(sc.role).value_counts()
    stop = {r_: (int(role_n.get(r_, 0)), CFG["stop_conditions"]["minimum_queries_per_role"])
            for r_ in ("DF", "MD", "FW")}
    for pb in pools.values():
        S.check_pools(pb.mask(), np.arange(sc.n), K, CFG["stop_conditions"]["minimum_pool"],
                      {f"role {k_}": v for k_, v in stop.items()})
    log("setup done")
    results: dict = {"population": {"queries": int(sc.n), "teams": int(len(np.unique(sc.team))),
                                    "queries_by_role": role_n.to_dict(),
                                    "candidates_after_dedup": int(sc.cand.sum())}}

    # ---- confirmatory C1 -------------------------------------------------------------------
    res, mask = sc.reproducibility("primary", "G_rw", K)
    log("lists built")
    c1 = S.confirmatory_result(res, ctx.bs, sc.cluster)
    results["C1_confirmatory"] = {"status": "confirmatory", "gallery": "G_rw",
                                  "representation": "primary", "split": "odd_even", **c1}
    se_boot = c1["bootstrap_se"]
    results["controls"] = {"label_shuffle": shuffle_control(sc, ctx)}
    log("STAGE C1 DONE")

    # ---- registered sensitivities (same statistic and rule, reported beside C1) ---------------
    sens: dict = {}
    for name in ("G_ctx", "G_role"):
        rs, _ = sc.reproducibility("primary", name, K, pools[name].mask())
        sens[name] = {"status": "registered_sensitivity", **S.confirmatory_result(
            rs, ctx.bs, sc.cluster)}
    rs, _ = sc.reproducibility("X3_non_location", "G_rw", K)
    sens["X3_non_location_ablation"] = {"status": "registered_ablation",
                                        **S.confirmatory_result(rs, ctx.bs, sc.cluster)}
    sens["gap_split"] = {"status": "registered_sensitivity", **gap_block(ctx, sigma_main)}
    rs10, _ = sc.reproducibility("primary", "G_rw", CFG["secondary_k"])
    boot10 = S.team_bootstrap_means(ctx.bs, rs10.e, sc.cluster)
    sens["k10_secondary"] = {"status": "descriptive", "k": CFG["secondary_k"],
                             **S.interval_summary(rs10.S, boot10),
                             "descriptives": S.overlap_descriptives(rs10),
                             "note": CFG["registered_sensitivities"]["secondary_k"]["role"]}
    results["sensitivities"] = sens
    log("STAGE sensitivities DONE")

    # ---- descriptive diagnostics ---------------------------------------------------------------
    desc: dict = {"status": "descriptive"}
    desc["context_alignment"] = alignment_block(sc, res, mask, ctx)
    log("alignment done")
    desc["hubness"] = hub_block(sc, res, mask, ctx)
    log("hubness done")
    loto = loto_block(sc, res, ctx, se_boot, pseudo)
    local_loto = loto.pop("_per_team_values_local")
    desc["leave_one_team_out"] = loto
    log("leave-one-team-out done")
    desc["composition"] = composition_block(sc, res, mask, ctx)
    desc["block_explanations"] = explanation_block(sc, res, mask)
    results["descriptive"] = desc
    log("STAGE descriptive DONE")

    # ---- random splits (descriptive) and case files (local only) -----------------------------
    sel = S.seeded_case_queries(sc.role[res.rows], res.c, CFG["case_files"]["seed"],
                                CFG["case_files"]["per_role"], CFG["case_files"]["extremes"])
    pairs = sorted({(int(res.rows[p]), int(j)) for plist in sel.values() for p in plist
                    for j in np.flatnonzero((res.w0[res.rows[p]] > 0)
                                            | (res.w1[res.rows[p]] > 0))})
    results["descriptive"]["random_splits_20"], rank_log = random_split_block(
        ctx, sc, pairs, sigma_main)
    log("STAGE random splits DONE")
    local = {"case_files": case_files(sc, res, mask, rank_log), "loto_per_team": local_loto,
             "team_pseudonyms": {str(k_): v for k_, v in pseudo.items()}}
    if mode == "dryrun":
        results["decision_rule_demonstration_synthetic"] = decision_demonstration(ctx, ids, tert)
        log("STAGE demonstration DONE")
    return results, local


# ==============================================================================================
def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    for flag in ("--check", "--dryrun", "--execute"):
        g.add_argument(flag, action="store_true")
    args = ap.parse_args()
    mode = "check" if args.check else "dryrun" if args.dryrun else "execute"
    if mode == "execute":
        guard_execute()
    t0 = time.time()
    blobs = check_protocols()
    check_config_consistency()
    if mode != "execute":
        W.NOISE.append(np.random.default_rng(CFG["dryrun"]["noise_seed"]))
    log(f"start wp8 {mode}; {blobs}")
    ctx = context()
    if mode != "execute":
        assert_noise_features(ctx.H)
    log("inputs loaded")
    rep: dict = {"mode": mode, **blobs, **provenance(), "execution_authorised": CFG[
        "execution_authorised"]}
    INTERIM.mkdir(parents=True, exist_ok=True)
    if mode == "check":
        rep["status"] = "metadata-only check; no distance computed"
        rep["check"] = check_mode(ctx)
        path = INTERIM / "check.json"
    else:
        results, local = run_analyses(ctx, mode)
        rep["results"] = results
        rep["result_digest_sha256"] = hashlib.sha256(json.dumps(
            clean(results), sort_keys=True).encode()).hexdigest()
        if mode == "dryrun":
            rep["status"] = ("TECHNICAL DRY RUN: every feature replaced by noise (plus synthetic "
                             "planted signal in the demonstration); not a result")
            path = INTERIM / "dryrun.json"
            (INTERIM / "dryrun_local.json").write_text(json.dumps(clean(local), indent=1),
                                                       encoding="utf-8")
        else:
            rep["status"] = ("Phase 3 Tier 1 execution: reproducible neighbourhood structure "
                             "(provisional, not externally validated); aggregates only")
            (INTERIM / "wp8_player_level_LOCAL_ONLY.json").write_text(
                json.dumps(clean(local), indent=1), encoding="utf-8")
            path = reports_dir() / "phase3" / "wp8_results.json"
            path.parent.mkdir(parents=True, exist_ok=True)
    rep["memory"], rep["runtime_seconds"] = P12.MEM_LOG, r(time.time() - t0)
    path.write_text(json.dumps(clean(rep), indent=1), encoding="utf-8")
    log(f"STAGE {mode} DONE")


if __name__ == "__main__":
    main()
