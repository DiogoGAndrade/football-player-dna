"""WP6: preregistered split-half identity retrieval (Phase 2, Stages 1-3).

Implements docs/phase2_identity_retrieval_protocol.md (revision 2, Gate 2 approved) through
configs/wp6_config.json; clarifications in docs/phase2_implementation_notes.md. Reads Phase 1.2b
tables only; never loads events.

Modes:
  --smoke   technical dry run with every identity label shuffled. Writes only dimensions,
            timings, memory and the label-shuffle control to data/interim/phase2/smoke.json.
            It cannot reveal retrieval performance.
  (default) the preregistered experiment. Writes reports/phase2/wp6_results.json (aggregates only)
            and per-query tables to data/interim/phase2/ (ignored by Git).

Success is marked by "STAGE wp6 DONE" (or "STAGE smoke DONE") and a logged Python exit code 0.

Usage:  python -u scripts/run_wp6.py [--smoke]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_phase1_3 as A13  # noqa: E402
import analyze_phase1_3_addendum as AD  # noqa: E402
import build_phase1_2b as P12  # noqa: E402
import wp6_feasibility as FZ  # noqa: E402

from fpdna.features import team_context as T  # noqa: E402
from fpdna.features.compute import aggregate, compute  # noqa: E402
from fpdna.paths import PROJECT_ROOT, data_dir, reports_dir  # noqa: E402
from fpdna.retrieval import core as C  # noqa: E402
from fpdna.retrieval import inference as I  # noqa: E402

CFG = json.loads((PROJECT_ROOT / "configs" / "wp6_config.json").read_text(encoding="utf-8"))
log = P12.log
r = P12.r
BASES = ("regulation", "actual")
BLOCKS: dict[str, list[str]] = CFG["blocks"]
PRIMARY_W: dict[str, float] = CFG["block_weights"]
EST = "on_ball_share__regulation"
OUT_INTERIM = data_dir() / "interim" / "phase2"
NOISE: list = []        # dry run: [rng] when every feature value is replaced by pure noise
KEEP = {"minutes_lo", "minutes_mid", "matches", "team", "poss"}


# ==============================================================================================
# Data: half tables
# ==============================================================================================
def check_protocol() -> str:
    blob = subprocess.run(["git", "hash-object", CFG["protocol_path"]], cwd=PROJECT_ROOT,
                          capture_output=True, text=True, check=True).stdout.strip()
    if blob != CFG["protocol_git_blob"]:
        raise RuntimeError(f"protocol changed: blob {blob} != frozen {CFG['protocol_git_blob']}")
    return blob


def fold(df: pd.DataFrame) -> pd.DataFrame:
    for b in BASES:
        for i in range(3):
            df[f"C1f_{i}c__{b}"] = df[f"C1_3x3_{i}1__{b}"]
            df[f"C1f_{i}w__{b}"] = df[f"C1_3x3_{i}0__{b}"] + df[f"C1_3x3_{i}2__{b}"]
    return df


def build_halves(pmc: pd.DataFrame, labels: np.ndarray, locs: pd.DataFrame,
                 pos: pd.DataFrame) -> pd.DataFrame:
    """Every feature and covariate per (profile, half), from that half's matches only."""
    sub = pmc.assign(half=labels)
    if sub.duplicated(["profile_id", "match_id"]).any():             # check J
        raise AssertionError("a (profile, match) row appears twice")
    if not set(np.unique(labels)) <= {0, 1}:
        raise AssertionError("labels must be 0/1")
    agg = aggregate(sub.drop(columns=P12.DROP), ["profile_id", "half"])
    f = fold(compute(agg, AD.COMPUTED))
    f["minutes_lo"] = agg["minutes_lo__regulation"]
    f["minutes_mid"] = agg["minutes_mid__regulation"]
    f["matches"] = sub.groupby(["profile_id", "half"]).size()
    lq = locs.merge(sub[["match_id", "player_id", "profile_id", "half"]],
                    on=["match_id", "player_id"])
    lh = lq.groupby(["profile_id", "half"])[["D", "C"]].mean()
    f["C3"], f["C4"] = lh["D"], lh["C"]
    mid = (sub["minutes_lo__regulation"] + sub["minutes_hi__regulation"]) / 2
    tm = sub.assign(_m=mid).groupby(["profile_id", "half", "team_id"])["_m"].sum()
    f["team"] = tm.groupby(level=["profile_id", "half"]).idxmax().map(lambda t: t[2])
    f["poss"] = T.exposure_weighted_possession(sub, pos, EST, ["profile_id", "half"])
    for b in BASES:
        f[f"D1s__{b}"] = T.possession_scale(f[f"D1__{b}"], f["poss"], defending=False, k=1.0)
    f = f.copy()
    if NOISE:                                   # technical dry run: no identity information
        cols = [c for c in f.columns if c not in KEEP]
        f[cols] = NOISE[0].normal(size=(len(f), len(cols)))
    return f


def odd_even(pmc):
    return FZ.odd_even(pmc)


def qualifying(H: pd.DataFrame, ids: pd.Index, minimum: float) -> pd.Index:
    q = FZ.qualifies(H, ids, minimum, 0)
    return q.index[q]


# ==============================================================================================
# Configurations
# ==============================================================================================
def make_configs() -> dict[str, dict]:
    base = {"blocks": {b: list(c) for b, c in BLOCKS.items()}, "weights": dict(PRIMARY_W),
            "weighting": "block", "metric": "euclidean", "std": "role", "basis": "regulation",
            "d1": "raw", "per90": "mid", "v2": False, "whiten": False, "population": "primary",
            "distractors": False, "duel_free": False}

    def v(**kw):
        c = json.loads(json.dumps(base))
        c.update(kw)
        return c

    def swap(blocks, mapping):
        return {b: [mapping.get(x, x) for x in cols] for b, cols in blocks.items()}

    x1 = {b: [c for c in cols if c not in CFG["x1_drop"]] for b, cols in base["blocks"].items()}
    grid9 = [f"C1_3x3_{i}{j}" for i in range(3) for j in range(3)]
    return {
        "primary": base,
        "alt_manhattan": v(metric="manhattan"),
        "X1": v(blocks=x1),
        "X2_location_only": v(blocks={"C_location": base["blocks"]["C_location"]},
                              weights={"C_location": 1.0}),
        "X3_non_location": v(blocks={k: c for k, c in base["blocks"].items()
                                     if k != "C_location"},
                             weights={"A_action_mix": 1 / 3, "B_passing": 1 / 3,
                                      "D_volume": 1 / 3}),
        "S1": v(blocks={**base["blocks"], "C_location": grid9 + ["C3", "C4", "C5"]}),
        "S2": v(blocks={**base["blocks"], "C_location": ["C3", "C4", "C5"]}),
        "S3": v(weighting="effective_dimension"),
        "S4": v(weighting="column"),
        "S5": v(blocks=swap(base["blocks"], {"A5": "A5nd", "D2": "D2nd"})),
        "S6": v(blocks=swap(base["blocks"], {"A6": "D3", "A2": "D5", "B4": "D6"})),
        "S7": v(d1="scaled"),
        "S8": v(v2=True),
        "S9": v(std="location_residual"),
        "S10": v(std="global"),
        "S11": v(basis="actual"),
        "S12": v(population="permissive"),
        "S13_lo": v(per90="lo"),
        "S13_hi": v(per90="hi"),
        "S14": v(population="s14"),
        "S15": v(whiten=True),
        "S16": v(distractors=True),
    }


def column_name(fid: str, cfg: dict) -> str:
    if fid in ("C3", "C4"):
        return fid
    b = cfg["basis"]
    if fid in ("D1", "D2") and cfg["per90"] != "mid":
        # compute(): D_lo uses the upper exposure bound (lower rate), D_hi the lower bound.
        return f"{fid}_{cfg['per90']}__{b}"
    if fid == "D1" and cfg["d1"] == "scaled":
        return f"D1s__{b}"
    return f"{fid}__{b}"


# ==============================================================================================
# One direction
# ==============================================================================================
class Population:
    """Queries, gallery and per-profile attributes for one split."""

    def __init__(self, H, queries, distractors, attrs):
        self.H = H
        self.q_ids = pd.Index(queries)
        self.g_ids = pd.Index(list(queries) + list(distractors))
        self.attrs = attrs


def matrix(H: pd.DataFrame, half: int, ids: pd.Index, cols: list[str]) -> np.ndarray:
    x = H.xs(half, level="half").reindex(ids)[cols].to_numpy(float)
    if np.isnan(x).any():
        raise ValueError("missing feature values (protocol E.3)")
    return x


def v2_transform(x: np.ndarray, cols: list[str], role: np.ndarray, team: np.ndarray,
                 role_means: dict, n_fit: int) -> np.ndarray:
    """S8: role-centre with reference role means, minus leave-one-out teammate mean (same half).

    Teammates are the first ``n_fit`` rows (qualifying profiles) with the same half team.
    """
    out = x.copy()
    for j, c in enumerate(cols):
        if c.split("__")[0] not in ("A1", "A5", "B8"):
            continue
        rc = x[:, j] - np.array([role_means[(g, j)] for g in role])
        s = pd.Series(rc[:n_fit])
        t = pd.Series(team[:n_fit])
        tot, cnt = s.groupby(t).transform("sum"), s.groupby(t).transform("count")
        loo = (tot - s) / (cnt - 1)
        team_mean = s.groupby(t).mean()
        res = rc.copy()
        res[:n_fit] = rc[:n_fit] - loo.to_numpy()
        if len(x) > n_fit:                                 # rows beyond the fit set (none in S8)
            res[n_fit:] = rc[n_fit:] - pd.Series(team[n_fit:]).map(team_mean).to_numpy()
        out[:, j] = res
    return out


def embed(pop: Population, cfg: dict, ref_half: int, qry_half: int):
    """Standardised, weighted gallery and query matrices plus the column weights."""
    blocks = cfg["blocks"]
    fids = [f for cols in blocks.values() for f in cols]
    block_of = [b for b, cols in blocks.items() for _ in cols]
    cols = [column_name(f, cfg) for f in fids]
    a = pop.attrs
    nq = len(pop.q_ids)
    xr = matrix(pop.H, ref_half, pop.g_ids, cols)
    xq = matrix(pop.H, qry_half, pop.q_ids, cols)
    role_g = a.loc[pop.g_ids, "role"].to_numpy()
    role_q = a.loc[pop.q_ids, "role"].to_numpy()
    if cfg["v2"]:
        rm = {(g, j): xr[:nq][role_g[:nq] == g, j].mean()
              for g in np.unique(role_g) for j in range(len(cols))}
        team_r = pop.H.xs(ref_half, level="half").reindex(pop.g_ids)["team"].to_numpy()
        team_q = pop.H.xs(qry_half, level="half").reindex(pop.q_ids)["team"].to_numpy()
        xr = v2_transform(xr, cols, role_g, team_r, rm, nq)
        xq = v2_transform(xq, cols, role_q, team_q, rm, nq)
    fit = xr[:nq]                                           # reference halves of qualifying only
    if cfg["std"] == "location_residual":
        reg = (fids.index("C3"), fids.index("C4"))
        lr = C.LocationResidualiser(reg).fit(fit, role_g[:nq])
        xr, xq, fit = lr.transform(xr, role_g), lr.transform(xq, role_q), lr.transform(fit,
                                                                                      role_g[:nq])
    by_group = cfg["std"] != "global"
    st = C.RankStandardiser(by_group=by_group).fit(fit, role_g[:nq] if by_group else None)
    zr = st.transform(xr, role_g if by_group else None)
    zq = st.transform(xq, role_q if by_group else None)
    if cfg["whiten"]:
        wh = C.BlockWhitener(block_of).fit(zr[:nq])
        zr, zq = wh.transform(zr), wh.transform(zq)
    if cfg["weighting"] == "block":
        w = C.block_column_weights(block_of, cfg["weights"])
    elif cfg["weighting"] == "column":
        w = np.full(len(cols), 1 / len(cols))
    else:                                                   # S3: effective dimension, reference
        pr = {b: C.participation_ratio(zr[:nq, [i for i, bb in enumerate(block_of) if bb == b]])
              for b in blocks}
        tot = sum(pr.values())
        w = C.block_column_weights(block_of, {b: v / tot for b, v in pr.items()})
    return zr, zq, w, {"zero_variance": len(st.zero_variance), "columns": len(cols)}


def masks(pop: Population, ref_half: int, qry_half: int) -> dict[str, np.ndarray]:
    """Candidate masks (queries x gallery) for every gallery definition."""
    a = pop.attrs
    qa, ga = a.loc[pop.q_ids], a.loc[pop.g_ids]
    qid, gid = pop.q_ids.to_numpy(), pop.g_ids.to_numpy()
    same_person = (qa["player"].to_numpy()[:, None] == ga["player"].to_numpy()[None, :]) & \
        (qid[:, None] != gid[None, :])
    full = ~same_person
    same_role = qa["role"].to_numpy()[:, None] == ga["role"].to_numpy()[None, :]
    same_league = qa["league"].to_numpy()[:, None] == ga["league"].to_numpy()[None, :]
    single_q, single_g = qa["single"].to_numpy(), ga["single"].to_numpy()
    same_season_team = qa["team"].to_numpy()[:, None] == ga["team"].to_numpy()[None, :]
    g1 = same_season_team & single_q[:, None] & single_g[None, :]
    g1r = g1 & same_role
    g1r &= (g1r.sum(axis=1) >= CFG["g1r_min_cell"])[:, None]
    team_q = pop.H.xs(qry_half, level="half").reindex(pop.q_ids)["team"].to_numpy()
    team_g = pop.H.xs(ref_half, level="half").reindex(pop.g_ids)["team"].to_numpy()
    half_team = team_q[:, None] == team_g[None, :]
    return {"full": full, "G1": g1, "G1r": g1r, "G3": full & same_role,
            "G4": full & same_league, "role": same_role, "league": same_league,
            "half_team": half_team}


def ranks(D: np.ndarray, true_col: np.ndarray, M: np.ndarray) -> np.ndarray:
    """Average-tie rank of the true candidate among M's candidates; NaN where M is empty."""
    dt = D[np.arange(len(D)), true_col][:, None]
    less = ((dt > D) & M).sum(axis=1)
    eq = ((dt == D) & M).sum(axis=1)
    rk = 1 + less + (eq - 1) / 2
    ok = M[np.arange(len(D)), true_col] & (M.sum(axis=1) > 0)
    return np.where(ok, rk, np.nan)


def baselines(mk: dict, true_col: np.ndarray) -> pd.DataFrame:
    """Exact expected RR / top-1 / top-5 of the random-order baselines (section F)."""
    rows = np.arange(len(true_col))
    full = mk["full"]
    out = {}

    def block(name, first, M):
        n = M.sum(axis=1)
        nf = (first & M).sum(axis=1)
        in_first = (first & M)[rows, true_col]
        rr, t1, t5 = [], [], []
        for i in rows:
            a, m = (0, nf[i]) if in_first[i] else (nf[i], n[i] - nf[i])
            rr.append(C.expected_block_rr(int(a), int(m)))
            t1.append(C.expected_block_topk(int(a), int(m), 1))
            t5.append(C.expected_block_topk(int(a), int(m), 5))
        out[f"{name}_rr"], out[f"{name}_top1"], out[f"{name}_top5"] = rr, t1, t5

    none = np.zeros_like(full)
    block("B0", none, full)
    block("B1", mk["role"], full)
    block("B3", mk["half_team"], full)
    block("B4", mk["league"], full)
    # B5: same team and role, then same team other roles, then the rest.
    t, tr = mk["half_team"] & full, mk["half_team"] & mk["role"] & full
    n, ntr, nt = full.sum(axis=1), tr.sum(axis=1), t.sum(axis=1)
    b5 = []
    for i in rows:
        if tr[i, true_col[i]]:
            b5.append(C.expected_block_rr(0, int(ntr[i])))
        elif t[i, true_col[i]]:
            b5.append(C.expected_block_rr(int(ntr[i]), int(nt[i] - ntr[i])))
        else:
            b5.append(C.expected_block_rr(int(nt[i]), int(n[i] - nt[i])))
    out["B5_rr"] = b5
    g1 = mk["G1"]
    ng1 = g1.sum(axis=1)
    m_q = (g1 & mk["role"]).sum(axis=1)
    out["W0_rr"] = [C.harmonic_rr(int(m)) if m > 0 else np.nan for m in m_q]
    out["Wchance_rr"] = [C.harmonic_rr(int(m)) if m > 0 else np.nan for m in ng1]
    ng1r = mk["G1r"].sum(axis=1)
    out["G1r_chance_rr"] = [C.harmonic_rr(int(m)) if m > 0 else np.nan for m in ng1r]
    ng4 = mk["G4"].sum(axis=1)
    out["G4_chance_rr"] = [C.harmonic_rr(int(m)) for m in ng4]
    return pd.DataFrame(out)


def run_direction(pop: Population, cfg: dict, ref_half: int, qry_half: int,
                  shuffle: np.random.Generator | None = None, diagnostics: bool = False):
    zr, zq, w, info = embed(pop, cfg, ref_half, qry_half)
    D = C.distances(zq, zr, w, cfg["metric"])
    true_col = np.arange(len(pop.q_ids))                  # queries are the first gallery rows
    mk = masks(pop, ref_half, qry_half)
    res = pd.DataFrame(index=pop.q_ids)
    if shuffle is not None:                               # technical control: labels shuffled
        perm = shuffle.permutation(D.shape[1])[:len(true_col)]
        allc = np.ones_like(D, dtype=bool)
        res["rank_full"] = ranks(D, perm, allc)
        res["n_full"] = D.shape[1]
        return res, info, D.shape
    for g in ("full", "G1", "G1r", "G3", "G4"):
        res[f"rank_{g}"] = ranks(D, true_col, mk[g])
        res[f"n_{g}"] = mk[g].sum(axis=1)
    base = baselines(mk, true_col)
    base.index = pop.q_ids
    res = res.join(base)
    if diagnostics:
        res = res.join(error_diagnostics(D, true_col, mk, pop))
        res = res.join(model_baselines(pop, cfg, ref_half, qry_half, zr, zq, w, mk, true_col))
        res["rank_person"] = person_rank(D, true_col, pop)
    return res, info, D.shape


def error_diagnostics(D, true_col, mk, pop) -> pd.DataFrame:
    """Nearest non-self candidates in the full gallery: team, role and league agreement."""
    rows = np.arange(len(D))
    full = mk["full"].copy()
    full[rows, true_col] = False
    Dm = np.where(full, D, np.inf)
    order = np.argsort(Dm, axis=1)[:, :5]
    out = {
        "err1_teammate": mk["half_team"][rows, order[:, 0]],
        "err1_same_role": mk["role"][rows, order[:, 0]],
        "err1_same_league": mk["league"][rows, order[:, 0]],
        "err5_teammates": mk["half_team"][rows[:, None], order].sum(axis=1),
        "share_teammates": (mk["half_team"] & full).sum(axis=1) / full.sum(axis=1),
        "share_same_role": (mk["role"] & full).sum(axis=1) / full.sum(axis=1),
        "share_same_league": (mk["league"] & full).sum(axis=1) / full.sum(axis=1),
    }
    return pd.DataFrame(out, index=pop.q_ids)


def model_baselines(pop, cfg, ref_half, qry_half, zr, zq, w, mk, true_col) -> pd.DataFrame:
    """B2 (playing time only) and B3f (leave-one-out teammate means) on the full gallery."""
    nq = len(pop.q_ids)
    a = pop.attrs
    role_g = a.loc[pop.g_ids, "role"].to_numpy()
    role_q = a.loc[pop.q_ids, "role"].to_numpy()
    er = matrix(pop.H, ref_half, pop.g_ids, ["minutes_mid", "matches"])
    eq = matrix(pop.H, qry_half, pop.q_ids, ["minutes_mid", "matches"])
    st = C.RankStandardiser().fit(er[:nq], role_g[:nq])
    D2 = C.distances(st.transform(eq, role_q), st.transform(er, role_g), np.array([0.5, 0.5]))
    team_r = pop.H.xs(ref_half, level="half").reindex(pop.g_ids)["team"].to_numpy()
    team_q = pop.H.xs(qry_half, level="half").reindex(pop.q_ids)["team"].to_numpy()

    def loo_mean(z, team):
        s = pd.DataFrame(z)
        tot = s.groupby(team).transform("sum").to_numpy()
        cnt = pd.Series(team).map(pd.Series(team).value_counts()).to_numpy()[:, None]
        return (tot - z) / (cnt - 1)

    Df = C.distances(loo_mean(zq, team_q), loo_mean(zr[:nq], team_r[:nq]), w, cfg["metric"])
    full = mk["full"][:, :nq]
    return pd.DataFrame({"B2_rank": ranks(D2[:, :nq], true_col, full),
                         "B3f_rank": ranks(Df, true_col, full)}, index=pop.q_ids)


def person_rank(D, true_col, pop) -> np.ndarray:
    """Person-level scoring: the same player's other profile also counts as correct."""
    a = pop.attrs
    qp = a.loc[pop.q_ids, "player"].to_numpy()
    gp = a.loc[pop.g_ids, "player"].to_numpy()
    same = qp[:, None] == gp[None, :]
    best = np.where(same, D, np.inf).min(axis=1)[:, None]
    other = ~same
    return 1 + ((best > D) & other).sum(axis=1) + 0.0


# ==============================================================================================
# Combining directions and statistics
# ==============================================================================================
def combine(r01: pd.DataFrame, r10: pd.DataFrame) -> pd.DataFrame:
    """Per-profile scores averaged over the two directions (check F)."""
    out = pd.DataFrame(index=r01.index)
    for g in ("full", "G1", "G1r", "G3", "G4", "person"):
        c = f"rank_{g}"
        if c in r01:
            out[f"s_{g}"] = I.direction_average(1 / r01[c], 1 / r10[c])
            ok = r01[c].notna() & r10[c].notna()
            out[f"top1_{g}"] = I.direction_average(r01[c] <= 1, r10[c] <= 1).where(ok)
            out[f"top5_{g}"] = I.direction_average(r01[c] <= 5, r10[c] <= 5).where(ok)
            out[f"rank_{g}"] = I.direction_average(r01[c], r10[c])
            out[f"n_{g}"] = I.direction_average(r01[f"n_{g}"], r10[f"n_{g}"]) \
                if f"n_{g}" in r01 else np.nan
    for c in r01.columns:
        if c.endswith(("_rr", "_top1", "_top5")):
            out[c] = I.direction_average(r01[c], r10[c])
    for c in ("B2_rank", "B3f_rank"):
        if c in r01:
            out[c.replace("_rank", "_s")] = I.direction_average(1 / r01[c], 1 / r10[c])
    for c in ("err1_teammate", "err1_same_role", "err1_same_league", "err5_teammates",
              "share_teammates", "share_same_role", "share_same_league"):
        if c in r01:
            out[c] = I.direction_average(r01[c].astype(float), r10[c].astype(float))
    out["rr_dir01"], out["rr_dir10"] = 1 / r01["rank_full"], 1 / r10["rank_full"]
    if "rank_G1" in r01:
        out["rrG1_dir01"], out["rrG1_dir10"] = 1 / r01["rank_G1"], 1 / r10["rank_G1"]
    return out


class Stats:
    def __init__(self, bs: I.ClusterBootstrap, cluster_index: pd.Series):
        self.bs, self.ci = bs, cluster_index

    def mean(self, s: pd.Series) -> dict:
        s = s.dropna()
        return I.summarise(float(s.mean()), self.bs.means(s.to_numpy(),
                                                          self.ci.loc[s.index].to_numpy()))

    def nu(self, diff: pd.Series, null: pd.Series) -> dict:
        idx = diff.dropna().index
        c = self.ci.loc[idx].to_numpy()
        point = I.nu_stat(diff.loc[idx].to_numpy(), null.loc[idx].to_numpy())
        boot = I.nu_boot(self.bs, diff.loc[idx].to_numpy(), null.loc[idx].to_numpy(), c)
        return I.summarise(point, boot)


def config_stats(R: pd.DataFrame, st: Stats, h1_ids: pd.Index) -> dict:
    h1 = R.loc[R.index.intersection(h1_ids)]
    d1 = h1["s_G1"] - h1["W0_rr"]
    d2 = R["s_full"] - R["B1_rr"]
    out = {
        "n_queries_full": int(len(R)), "n_queries_H1": int(d1.notna().sum()),
        "full": {"MRR": r(float(R["s_full"].mean())), "top1": r(float(R["top1_full"].mean())),
                 "top5": r(float(R["top5_full"].mean())),
                 "median_rank": float(R["rank_full"].median()),
                 "mean_percentile_rank": r(float(((R["rank_full"] - 1)
                                                 / (R["n_full"] - 1)).mean())),
                 "MRR_direction_0to1": r(float(R["rr_dir01"].mean())),
                 "MRR_direction_1to0": r(float(R["rr_dir10"].mean())),
                 "B0_MRR": r(float(R["B0_rr"].mean())), "B1_MRR": r(float(R["B1_rr"].mean()))},
        "within_team": {"MRR": r(float(h1["s_G1"].mean())),
                        "top1": r(float(h1["top1_G1"].mean())),
                        "top5": r(float(h1["top5_G1"].mean())),
                        "median_rank": float(h1["rank_G1"].median()),
                        "gallery_size_median": float(h1["n_G1"].median()),
                        "W0_MRR": r(float(h1["W0_rr"].mean())),
                        "W_chance_MRR": r(float(h1["Wchance_rr"].mean())),
                        "MRR_direction_0to1": r(float(h1["rrG1_dir01"].mean())),
                        "MRR_direction_1to0": r(float(h1["rrG1_dir10"].mean()))},
        "Delta1_H1": st.mean(d1), "nu": st.nu(d1, h1["W0_rr"]), "Delta2_H2": st.mean(d2),
    }
    return out


# ==============================================================================================
# Main
# ==============================================================================================
def profile_attrs(prof, pmc, cons) -> pd.DataFrame:
    mid = (pmc["minutes_lo__regulation"] + pmc["minutes_hi__regulation"]) / 2
    season_team = pmc.assign(_m=mid).groupby(["profile_id", "team_id"])["_m"].sum() \
        .groupby(level="profile_id").idxmax().map(lambda t: t[1])
    out = pd.DataFrame({"role": prof["role_code"], "league": prof["league"],
                        "player": prof["player_id"], "single": prof["single_team"].astype(bool),
                        "team": season_team.reindex(prof.index)})
    # As Phase 1.3 WP4: role medians of C3 over conservative outfield profiles only.
    near = T.nearest_role(prof.loc[cons, "C3__regulation"], prof.loc[cons, "role_code"])
    out["nearer_other_role"] = (near != prof.loc[cons, "role_code"]).reindex(prof.index)
    return out


def evaluate(H, queries, distractors, attrs, cfg, diagnostics=False, shuffle=None):
    pop = Population(H, queries, distractors, attrs)
    r01, info, shape = run_direction(pop, cfg, 0, 1, shuffle, diagnostics)
    r10, _, _ = run_direction(pop, cfg, 1, 0, shuffle, diagnostics)
    if shuffle is not None:
        return r01, r10, info, shape
    return combine(r01, r10), info, shape


def main() -> None:  # noqa: C901 - one linear experiment script
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--dryrun", action="store_true",
                    help="full pipeline with every feature replaced by noise (technical only)")
    args = ap.parse_args()
    if args.dryrun:
        NOISE.append(np.random.default_rng(12345))
    t0 = time.time()
    blob = check_protocol()
    log(f"start wp6 ({'smoke' if args.smoke else 'experiment'}); protocol blob {blob}")
    pmc, pos, prof = A13.load()
    locs = pd.read_parquet(P12.inter_dir() / "location_30min_15act.parquet")
    locs = locs.drop(columns=[c for c in ("team_id", "profile_id") if c in locs.columns])
    outfield = prof["role_code"] != "GK"
    elig = prof["elig_eligibility_900__regulation"]
    cons = prof.index[outfield & elig.isin(CFG["eligibility"]["state"])]
    perm_ids = prof.index[outfield & elig.isin(CFG["s12_states"])]
    e600 = prof.index[outfield & (prof["elig_eligibility_600__regulation"]
                                  == "certainly_eligible")]
    attrs = profile_attrs(prof, pmc, cons)
    teams = pd.Index(sorted(attrs.loc[prof.index[outfield], "team"].dropna().unique()))
    cluster = attrs["team"].map(pd.Series(np.arange(len(teams)), index=teams))
    K = I.cluster_counts(len(teams), CFG["bootstrap"]["n"], CFG["bootstrap"]["seed"])
    bs = I.ClusterBootstrap(K)
    log("inputs loaded")

    H = build_halves(pmc, odd_even(pmc), locs, pos)
    Q = qualifying(H, cons, CFG["per_half_min_minutes_lo"])
    excluded = cons.difference(Q)
    log(f"STAGE halves DONE: {len(Q)} qualifying, {len(excluded)} excluded")
    OUT_INTERIM.mkdir(parents=True, exist_ok=True)
    configs = make_configs()

    if args.smoke:
        rng = np.random.default_rng(99)
        smoke = {"note": "technical dry run; all identity labels shuffled", "runs": {}}
        for name in ("primary", "S15", "S8", "S16"):
            t1 = time.time()
            dist = excluded if configs[name]["distractors"] else []
            r01, r10, info, shape = evaluate(H, Q, dist, attrs, configs[name], shuffle=rng)
            s = I.direction_average(1 / r01["rank_full"], 1 / r10["rank_full"])
            b0 = C.harmonic_rr(int(shape[1]))
            boot = bs.means(s.to_numpy(), cluster.loc[s.index].to_numpy())
            lo, hi = np.percentile(boot, [2.5, 97.5])
            smoke["runs"][name] = {"distance_matrix_shape": list(shape), **info,
                                   "seconds": r(time.time() - t1),
                                   "shuffle_control_contains_B0": bool(lo <= b0 <= hi)}
            log(f"smoke {name} done")
        rs = FZ.random_split(pmc, CFG["random_split_seed_base"] + 1)
        Hr = build_halves(pmc, rs, locs, pos)
        Qr = qualifying(Hr, cons, CFG["per_half_min_minutes_lo"])
        r01, r10, info, shape = evaluate(Hr, Qr, [], attrs, configs["primary"], shuffle=rng)
        smoke["runs"]["random_split_1"] = {"distance_matrix_shape": list(shape)}
        smoke["memory"] = P12.MEM_LOG
        smoke["seconds"] = r(time.time() - t0)
        (OUT_INTERIM / "smoke.json").write_text(json.dumps(smoke, indent=1, default=str),
                                                encoding="utf-8")
        log("STAGE smoke DONE")
        return

    st = Stats(bs, cluster)
    h1_ids = Q[attrs.loc[Q, "single"].to_numpy()]
    rep: dict = {"protocol_git_blob": blob, "config": CFG, "status": "preregistered WP6 run"}
    rep["population"] = {
        "conservative": int(len(cons)), "qualifying": int(len(Q)),
        "excluded": int(len(excluded)),
        "excluded_by_role": attrs.loc[excluded, "role"].value_counts().to_dict(),
        "single_team_H1_queries": int(len(h1_ids)), "multi_team": int((~attrs.loc[Q, "single"])
                                                                      .sum()),
        "teams": int(len(teams)),
        "players_with_two_qualifying_profiles": int((attrs.loc[Q, "player"].value_counts() > 1)
                                                    .sum()),
        "qualifying_by_league_role": {
            f"{k[0]}|{k[1]}": int(v)
            for k, v in attrs.loc[Q].groupby(["league", "role"]).size().items()},
    }

    # ---- Stage 1: primary, label-shuffle control, H1-H3, diagnostics -------------------------
    shuf01, shuf10, _, shp = evaluate(H, Q, [], attrs, configs["primary"],
                                      shuffle=np.random.default_rng(CFG["bootstrap"]["seed"] + 1))
    s_sh = I.direction_average(1 / shuf01["rank_full"], 1 / shuf10["rank_full"])
    b0 = C.harmonic_rr(int(shp[1]))
    sh = st.mean(s_sh)
    rep["label_shuffle_control"] = {"MRR": sh, "B0_expected_MRR": b0,
                                    "passed": bool(sh["ci95"][0] <= b0 <= sh["ci95"][1])}
    if not rep["label_shuffle_control"]["passed"]:
        raise RuntimeError("label-shuffle control failed: pipeline error, run stopped")
    log("label-shuffle control passed")

    results: dict[str, pd.DataFrame] = {}
    R, info, _ = evaluate(H, Q, [], attrs, configs["primary"], diagnostics=True)
    results["primary"] = R
    R.to_parquet(OUT_INTERIM / ("dryrun_queries_primary.parquet" if args.dryrun
                                else "wp6_queries_primary.parquet"))
    log("STAGE primary DONE")
    RX1, _, _ = evaluate(H, Q, [], attrs, configs["X1"], diagnostics=True)
    results["X1"] = RX1

    prim = config_stats(R, st, h1_ids)
    x1 = config_stats(RX1, st, h1_ids)
    p1 = prim["Delta1_H1"]["p_one_sided_gt0"]
    p2 = prim["Delta2_H2"]["p_one_sided_gt0"]
    p3 = x1["Delta1_H1"]["p_one_sided_gt0"]
    v = I.verdict(p1, prim["nu"]["lower_one_sided_95"], prim["nu"]["ci95"][1], p2, p3,
                  CFG["alpha"], CFG["delta_min"])
    rep["primary"] = prim
    rep["X1"] = x1
    rep["hypotheses"] = {
        "H1": {"statistic": "Delta1 = mean(s_G1 - W0_rr), single-team queries",
               **prim["Delta1_H1"]},
        "H2": {"statistic": "Delta2 = mean(s_full - B1_rr), all queries", **prim["Delta2_H2"]},
        "H3": {"statistic": "Delta3 = Delta1 with X1 representation", **x1["Delta1_H1"]},
        "nu": prim["nu"], "verdict": v,
        "verdict_with_one_sided_95th_upper_bound": I.verdict(
            p1, prim["nu"]["lower_one_sided_95"], prim["nu"]["upper_one_sided_95"], p2, p3,
            CFG["alpha"], CFG["delta_min"])["verdict"],
    }
    log("STAGE hypotheses DONE")

    # Diagnostics (full gallery, primary and X1)
    diag = {}
    for name, RR in (("primary", R), ("X1", RX1)):
        d = {}
        for b in ("B0", "B1", "B3", "B4", "B5"):
            d[f"MRR_minus_{b}"] = st.mean(RR["s_full"] - RR[f"{b}_rr"])
            d[f"{b}_MRR"] = r(float(RR[f"{b}_rr"].mean()))
            if f"{b}_top1" in RR:
                d[f"{b}_top1"] = r(float(RR[f"{b}_top1"].mean()))
                d[f"{b}_top5"] = r(float(RR[f"{b}_top5"].mean()))
        for b in ("B2", "B3f"):
            d[f"{b}_MRR"] = r(float(RR[f"{b}_s"].mean()))
            d[f"MRR_minus_{b}"] = st.mean(RR["s_full"] - RR[f"{b}_s"])
        d["reading"] = ("MRR <= B3" if d["MRR_minus_B3"]["estimate"] <= 0 else
                        "B3 < MRR <= B5" if d["MRR_minus_B5"]["estimate"] <= 0 else "MRR > B5")
        diag[name] = d
    rep["diagnostics_full_gallery"] = diag
    rep["G1r_same_team_role"] = {
        "n": int(R["s_G1r"].notna().sum()), "MRR": r(float(R["s_G1r"].mean())),
        "chance_MRR": r(float(R["G1r_chance_rr"].mean())),
        "MRR_minus_chance": st.mean(R["s_G1r"] - R["G1r_chance_rr"]),
        "top1": r(float(R["top1_G1r"].mean()))}
    rep["G3_role_matched_gallery"] = {"MRR": r(float(R["s_G3"].mean())),
                                      "top1": r(float(R["top1_G3"].mean())),
                                      "chance_MRR": r(float(R["B1_rr"].mean())),
                                      "MRR_minus_chance": st.mean(R["s_G3"] - R["B1_rr"])}
    rep["G4_within_league_gallery"] = {"MRR": r(float(R["s_G4"].mean())),
                                       "top1": r(float(R["top1_G4"].mean())),
                                       "chance_MRR": r(float(R["G4_chance_rr"].mean())),
                                       "MRR_minus_chance": st.mean(R["s_G4"] - R["G4_chance_rr"])}
    rep["errors_full_gallery"] = {
        "top1_error_teammate_share": r(float(R["err1_teammate"].mean())),
        "teammate_share_of_gallery": r(float(R["share_teammates"].mean())),
        "top5_errors_teammate_share": r(float((R["err5_teammates"] / 5).mean())),
        "top1_error_other_role_share": r(float(1 - R["err1_same_role"].mean())),
        "other_role_share_of_gallery": r(float(1 - R["share_same_role"].mean())),
        "top1_error_other_league_share": r(float(1 - R["err1_same_league"].mean())),
        "other_league_share_of_gallery": r(float(1 - R["share_same_league"].mean())),
        "note": "errors = nearest non-self candidate(s); averaged over the two directions"}
    rep["person_level_scoring"] = {
        "MRR": r(float(R["s_person"].mean())),
        "profiles_with_changed_score": int((R["s_person"] != R["s_full"]).sum())}

    # Stratified (descriptive)
    A = attrs.loc[R.index]
    mins = H["minutes_lo"].unstack("half").reindex(R.index).min(axis=1)
    strata = {}
    for key, grp in (("role", A["role"]), ("league", A["league"]),
                     ("nearer_other_role", A["nearer_other_role"]),
                     ("single_team", A["single"]),
                     ("smaller_half_minutes_tertile", pd.qcut(mins, 3, labels=["T1", "T2",
                                                                                "T3"]))):
        g = R.groupby(grp.to_numpy(), observed=True)
        strata[key] = {str(k): {"n": int(len(x)), "MRR_full": r(float(x["s_full"].mean())),
                                "MRR_G1": r(float(x["s_G1"].mean()))
                                if x["s_G1"].notna().any() else None,
                                "W0_MRR": r(float(x["W0_rr"].mean()))
                                if x["W0_rr"].notna().any() else None}
                       for k, x in g}
    pr = (R["rank_full"] - 1) / (R["n_full"] - 1)
    strata["spearman_percentile_rank_vs_smaller_half_minutes"] = r(float(
        pr.rank().corr(mins.rank())))
    rep["stratified_primary"] = strata
    rep["primary_info"] = info
    log("STAGE diagnostics DONE")

    # ---- Stage 2: registered variants ---------------------------------------------------------
    var = {}
    primary_d1 = R["s_G1"] - R["W0_rr"]
    for name, cfg in configs.items():
        if name in ("primary", "X1"):
            RR = results[name]
        else:
            if cfg["population"] == "permissive":
                Hv, Qv = H, qualifying(H, perm_ids, CFG["per_half_min_minutes_lo"])
            elif cfg["population"] == "s14":
                Hv, Qv = H, qualifying(H, e600, CFG["s14"]["per_half_min_minutes_lo"])
            else:
                Hv, Qv = H, Q
            dist = excluded if cfg["distractors"] else []
            RR, _, _ = evaluate(Hv, Qv, dist, attrs, cfg)
        h1v = RR.index[attrs.loc[RR.index, "single"].to_numpy()]
        s = config_stats(RR, st, h1v)
        d1v = RR["s_G1"] - RR["W0_rr"]
        common = d1v.dropna().index.intersection(primary_d1.dropna().index)
        s["paired_Delta1_minus_primary"] = st.mean(d1v.loc[common] - primary_d1.loc[common])
        s["paired_n"] = int(len(common))
        s["MRR_full_minus_primary_paired"] = st.mean(
            RR.loc[RR.index.intersection(R.index), "s_full"]
            - R.loc[RR.index.intersection(R.index), "s_full"])
        s["population"] = {"queries": int(len(RR)), "distractors": int(len(dist))
                           if cfg["distractors"] else 0}
        var[name] = s
        log(f"variant {name} done")
    rep["variants"] = var
    log("STAGE variants DONE")

    # ---- Stage 2b: secondary splits ---------------------------------------------------------
    Ht = build_halves(pmc, FZ.temporal(pmc), locs, pos)
    Qt = qualifying(Ht, cons, CFG["per_half_min_minutes_lo"])
    Rt, _, _ = evaluate(Ht, Qt, [], attrs, configs["primary"])
    rep["temporal_split"] = config_stats(Rt, st, Qt[attrs.loc[Qt, "single"].to_numpy()])
    log("temporal split done")
    reps, halves_r, quals = [], [], []
    for i in range(1, CFG["n_random_splits"] + 1):
        Hr = build_halves(pmc, FZ.random_split(pmc, CFG["random_split_seed_base"] + i), locs, pos)
        halves_r.append(Hr)
        quals.append(qualifying(Hr, cons, CFG["per_half_min_minutes_lo"]))
    fixed = quals[0]
    for q in quals[1:]:
        fixed = fixed.intersection(q)

    def point(RR):
        h = RR.index[attrs.loc[RR.index, "single"].to_numpy()]
        d1 = (RR.loc[h, "s_G1"] - RR.loc[h, "W0_rr"]).dropna()
        return {"n": int(len(RR)), "MRR_full": r(float(RR["s_full"].mean())),
                "MRR_G1": r(float(RR.loc[h, "s_G1"].mean())),
                "Delta1": r(float(d1.mean())),
                "nu": r(I.nu_stat(d1.to_numpy(), RR.loc[d1.index, "W0_rr"].to_numpy())),
                "Delta2": r(float((RR["s_full"] - RR["B1_rr"]).mean()))}

    for Hr, q in zip(halves_r, quals, strict=True):
        Rr, _, _ = evaluate(Hr, q, [], attrs, configs["primary"])
        Rf, _, _ = evaluate(Hr, fixed, [], attrs, configs["primary"])
        reps.append({"per_repeat_population": point(Rr), "fixed_population": point(Rf)})
    del halves_r

    def spread(key, field):
        x = np.array([rr[key][field] for rr in reps], float)
        return {"mean": r(float(x.mean())), "sd": r(float(x.std(ddof=1))),
                "min": r(float(x.min())), "max": r(float(x.max()))}

    rep["random_splits_20"] = {
        "note": "not independent experiments; no pooled test or interval",
        "fixed_population_size": int(len(fixed)),
        "per_repeat": {f: spread("per_repeat_population", f)
                       for f in ("n", "MRR_full", "MRR_G1", "Delta1", "nu", "Delta2")},
        "fixed_population": {f: spread("fixed_population", f)
                             for f in ("MRR_full", "MRR_G1", "Delta1", "nu", "Delta2")},
    }
    log("STAGE splits DONE")

    rep["memory"] = P12.MEM_LOG
    rep["runtime_seconds"] = r(time.time() - t0)
    if args.dryrun:
        rep["status"] = "TECHNICAL DRY RUN: all features replaced by noise; not a result"
        (OUT_INTERIM / "dryrun.json").write_text(json.dumps(rep, indent=1, default=str),
                                                 encoding="utf-8")
        log("STAGE dryrun DONE")
        return
    out = reports_dir() / "phase2"
    out.mkdir(parents=True, exist_ok=True)
    (out / "wp6_results.json").write_text(json.dumps(rep, indent=1, default=str),
                                          encoding="utf-8")
    log("STAGE wp6 DONE")


if __name__ == "__main__":
    main()
