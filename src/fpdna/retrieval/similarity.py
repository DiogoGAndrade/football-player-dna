"""Phase 3 Tier 1 (WP8-2): player-to-player neighbourhood reproducibility.

Implements ``docs/phase3_similarity_protocol.md`` (version 1.0, frozen; section references such as
"B.3" or "H.3" point to that file). Pure functions on numpy arrays: nothing here reads data files,
and nothing here decides whether the real experiment may run (the guard lives in
``scripts/run_wp8.py`` and ``configs/wp8_config.json``).

Conventions
-----------
* ``D`` is an (n, n) distance matrix between the n population profiles in one half (row = query,
  column = candidate); ``mask[i, j]`` is True when candidate j belongs to query i's pool P(i).
* Lists are weight vectors: w(i, j) = 1 strictly inside the k-th smallest distance, (k - r) / t at
  the k-th distance (r = strictly smaller, t = tied), else 0 (B.3). Rows of w sum to k.
* ``rows`` selects the active queries (integer indices); inactive rows hold zeros.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from fpdna.retrieval import inference as I  # noqa: E741 - project-wide alias

K = 5
THRESHOLD = 1.0
TOL = 1e-9

# E.3 interpretation groups (explanation only; the representation is unchanged)
E3_GROUPS = {
    "deployment": ("C1f", "C3", "C4", "C5"),
    "team_context_sensitive": ("A1", "A5", "B8", "D1", "D2"),
    "mainly_style": ("A2", "A3", "B1", "B2", "B6"),
    "mixed": ("A6", "B3", "B4", "B7"),
}


# ==============================================================================================
# C. Population, candidates, pools
# ==============================================================================================
def base_exclusion(player: np.ndarray, team: np.ndarray) -> np.ndarray:
    """True where j may be a candidate for i by identity alone (C): not the query, not any profile
    of the same person, not a teammate. The diagonal is False by construction (same person)."""
    player, team = np.asarray(player), np.asarray(team)
    ok = (player[:, None] != player[None, :]) & (team[:, None] != team[None, :])
    np.fill_diagonal(ok, False)
    return ok


def candidate_flags(player: np.ndarray, minutes: np.ndarray) -> np.ndarray:
    """One candidate profile per real person (C): the profile with the most regulation minutes.

    Ties go to the lower position (stable and deterministic). Every profile stays a query.
    """
    df = pd.DataFrame({"player": np.asarray(player), "minutes": np.asarray(minutes, float),
                       "pos": np.arange(len(player))})
    best = df.sort_values(["player", "minutes", "pos"], ascending=[True, False, True]) \
        .drop_duplicates("player")["pos"].to_numpy()
    flag = np.zeros(len(df), dtype=bool)
    flag[best] = True
    return flag


def same_class(*classes: np.ndarray) -> np.ndarray:
    """(n, n) True where every class array agrees between query i and candidate j."""
    out = None
    for c in classes:
        c = np.asarray(c)
        eq = c[:, None] == c[None, :]
        out = eq if out is None else out & eq
    if out is None:
        raise ValueError("at least one class array is required")
    return out


@dataclass
class PoolBuilder:
    """Season-level pools (E.1). Every call re-applies the identity exclusions (C), so a pool can
    never regain a self, same-person or teammate entry after a deletion or restriction."""

    classes: np.ndarray            # (n, n) bool: same role / width / tertile as required
    base_ok: np.ndarray            # (n, n) bool from base_exclusion
    cand_ok: np.ndarray            # (n,) bool: one profile per person

    def mask(self, drop_candidates: np.ndarray | None = None) -> np.ndarray:
        """Pool mask; ``drop_candidates`` (boolean, n) are removed from every pool."""
        keep = self.cand_ok.copy()
        if drop_candidates is not None:
            keep &= ~np.asarray(drop_candidates, bool)
        return self.classes & self.base_ok & keep[None, :]


def pool_sizes(mask: np.ndarray, rows: np.ndarray | None = None) -> np.ndarray:
    m = mask.sum(axis=1)
    return m if rows is None else m[rows]


def check_pools(mask: np.ndarray, rows: np.ndarray, k: int, minimum_pool: int,
                min_queries_per_group: dict | None = None) -> dict:
    """Stop conditions of section J: a pool below ``minimum_pool`` or fewer than 100 queries in a
    role. Raises ValueError; returns summary counts otherwise."""
    m = pool_sizes(mask, rows)
    if (m < max(k, minimum_pool)).any():
        raise ValueError(f"pool below {max(k, minimum_pool)} candidates (min {int(m.min())})")
    for name, (n_q, floor) in (min_queries_per_group or {}).items():
        if n_q < floor:
            raise ValueError(f"fewer than {floor} queries in {name}: {n_q}")
    return {"min": int(m.min()), "median": float(np.median(m)), "max": int(m.max())}


# ==============================================================================================
# B.3 Tie-weighted top-k, weighted overlap, random-list benchmark
# ==============================================================================================
def tie_weights(D: np.ndarray, mask: np.ndarray, k: int,
                rows: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Weights w(i, j) of B.3 and pool sizes m_i for the queries in ``rows``.

    delta = k-th smallest distance in the pool, r = #{d < delta}, t = #{d = delta}; weight 1 below
    delta, (k - r) / t at delta, 0 above. Exact floating-point equality defines a tie. Raises if a
    pool has fewer than k candidates or if a pool distance is not finite.
    """
    n = D.shape[0]
    idx = np.arange(n) if rows is None else np.asarray(rows, int)
    mk = mask[idx]
    d = D[idx]
    m = mk.sum(axis=1)
    if (m < k).any():
        raise ValueError(f"a pool has fewer than k = {k} candidates (min {int(m.min())})")
    if not np.isfinite(d[mk]).all():
        raise ValueError("non-finite distance inside a pool")
    dm = np.where(mk, d, np.inf)
    delta = np.partition(dm, k - 1, axis=1)[:, k - 1]
    below = dm < delta[:, None]
    tie = dm == delta[:, None]
    r = below.sum(axis=1)
    t = tie.sum(axis=1)
    w = below.astype(float) + tie * ((k - r) / t)[:, None]
    W = np.zeros(D.shape)
    W[idx] = w
    M = np.zeros(n, dtype=int)
    M[idx] = m
    return W, M


def overlap_counts(w_a: np.ndarray, w_b: np.ndarray) -> np.ndarray:
    """c(i) = sum_j w_a(i, j) w_b(i, j): expected shared neighbours under random tie-breaking."""
    return (w_a * w_b).sum(axis=1)


def random_list_benchmark(m: np.ndarray, k: int) -> np.ndarray:
    """E0_i = k^2 / m_i (F.2): a mathematical reference for exchangeable independent lists."""
    return k * k / np.asarray(m, float)


@dataclass
class Reproducibility:
    """Per-query result of one pair of within-half lists (rows = active queries only)."""

    rows: np.ndarray
    k: int
    w0: np.ndarray            # (n, n) full-size weights, zero for inactive rows
    w1: np.ndarray
    m: np.ndarray             # (n,) pool size, zero for inactive rows
    c: np.ndarray             # (n_rows,) weighted overlap c_k(i)
    e0: np.ndarray            # (n_rows,) k^2 / m_i
    e: np.ndarray             # (n_rows,) excess e_k(i)

    @property
    def S(self) -> float:
        return float(self.e.mean())


def reproducibility(D0: np.ndarray, D1: np.ndarray, mask: np.ndarray, k: int = K,
                    rows: np.ndarray | None = None) -> Reproducibility:
    """The two within-half lists on the SAME pool mask, their overlap and excess (B, F)."""
    n = D0.shape[0]
    idx = np.arange(n) if rows is None else np.asarray(rows, int)
    w0, m0 = tie_weights(D0, mask, k, idx)
    w1, m1 = tie_weights(D1, mask, k, idx)
    if not np.array_equal(m0, m1):
        raise AssertionError("the two lists must use the same pool")
    c = overlap_counts(w0[idx], w1[idx])
    e0 = random_list_benchmark(m0[idx], k)
    return Reproducibility(idx, k, w0, w1, m0, c, e0, c - e0)


def share_at_least(c: np.ndarray, x: int) -> float:
    return float((c >= x - TOL).mean())


def hypergeom_sf(m: int, k: int, x: int) -> float:
    """P(overlap >= x) of two independent uniform k-subsets of an m-pool (exact)."""
    total = math.comb(m, k)
    return sum(math.comb(k, s) * math.comb(m - k, k - s) for s in range(x, k + 1)) / total


def lambda_k(c: np.ndarray, m: np.ndarray, k: int) -> float:
    """lambda_k = (O_bar - E0_bar) / (1 - E0_bar) with O = c / k and E0 = k / m (F.3)."""
    o = float((c / k).mean())
    e = float((k / np.asarray(m, float)).mean())
    return (o - e) / (1 - e)


def overlap_descriptives(res: Reproducibility) -> dict:
    """F.3 extras: mean overlap, random-list mean, lambda, shares against hypergeometric values."""
    m, k = res.m[res.rows], res.k
    return {
        "n_queries": int(len(res.rows)), "k": k,
        "S_k": res.S, "mean_c": float(res.c.mean()), "mean_O": float((res.c / k).mean()),
        "mean_random_list_count": float(res.e0.mean()),
        "lambda_k": lambda_k(res.c, m, k),
        "share_c_ge_1": share_at_least(res.c, 1),
        "share_c_ge_2": share_at_least(res.c, 2),
        "hypergeometric_share_ge_1": float(np.mean([hypergeom_sf(int(x), k, 1) for x in m])),
        "hypergeometric_share_ge_2": float(np.mean([hypergeom_sf(int(x), k, 2) for x in m])),
        "pool_size": {"min": int(m.min()), "median": float(np.median(m)), "max": int(m.max())},
    }


# ==============================================================================================
# G. Bootstrap and decision rule
# ==============================================================================================
def team_bootstrap_means(bs: I.ClusterBootstrap, values: np.ndarray, cluster: np.ndarray,
                         ) -> np.ndarray:
    """S*_b = sum_c K_bc E_c / sum_c K_bc n_c (G.2); pools and lists are not rebuilt."""
    return bs.means(np.asarray(values, float), np.asarray(cluster, int))


def reporting_ladder(s: float) -> str:
    """G.3 wording only: < 0.5 negligible; 0.5-1.0 weak; 1.0-2.0 moderate; >= 2.0 strong."""
    if s < 0.5:
        return "negligible"
    if s < 1.0:
        return "weak"
    if s < 2.0:
        return "moderate"
    return "strong"


def decide(boot: np.ndarray, threshold: float = THRESHOLD) -> dict:
    """The exact decision procedure G.3 on a bootstrap vector S*.

    L = 5th and U = 97.5th percentile (numpy linear interpolation). supported: L > threshold;
    below_practical_threshold: U < threshold; inconclusive: otherwise. L <= U always, so the first
    two cannot both hold. Tail proportions are descriptive, never calibrated p-values.
    """
    boot = np.asarray(boot, float)
    lo5, hi975 = float(np.percentile(boot, 5)), float(np.percentile(boot, 97.5))
    if lo5 > threshold:
        verdict = "supported"
    elif hi975 < threshold:
        verdict = "below_practical_threshold"
    else:
        verdict = "inconclusive"
    chance = None
    if verdict != "supported":
        chance = ("above_random_list_benchmark_but_below_practical_threshold" if lo5 > 0
                  else "not_distinguishable_from_random_list_benchmark")
    b = len(boot)
    return {
        "verdict": verdict, "threshold": threshold,
        "L_5th_percentile": lo5, "U_97_5th_percentile": hi975, "chance_check": chance,
        "ci90": [lo5, float(np.percentile(boot, 95))],
        "ci95": [float(np.percentile(boot, 2.5)), hi975],
        "bootstrap_tail_proportion_le_threshold": float((boot <= threshold).sum() / b),
        "bootstrap_tail_proportion_le_0": float((boot <= 0).sum() / b),
        "tail_proportions_note": "descriptive bootstrap tail proportions, not calibrated p-values",
        "bootstrap_se": float(np.std(boot, ddof=1)), "n_boot": int(b),
    }


def interval_summary(point: float, boot: np.ndarray) -> dict:
    """Point estimate with the registered intervals (90% and 95% percentile), no verdict."""
    boot = np.asarray(boot, float)
    return {"estimate": float(point),
            "ci90": [float(np.percentile(boot, 5)), float(np.percentile(boot, 95))],
            "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
            "bootstrap_se": float(np.std(boot, ddof=1))}


def confirmatory_result(res: Reproducibility, bs: I.ClusterBootstrap,
                        cluster: np.ndarray) -> dict:
    """Estimate, verdict, ladder and descriptives of one S_k analysis (G)."""
    boot = team_bootstrap_means(bs, res.e, cluster[res.rows])
    out = {**decide(boot), "S": res.S, "ladder": reporting_ladder(res.S),
           "descriptives": overlap_descriptives(res)}
    return out


# ==============================================================================================
# H.3 Hubness (descriptive)
# ==============================================================================================
def _skew(x: np.ndarray) -> float:
    x = np.asarray(x, float)
    s = x.std()
    return 0.0 if s == 0 else float(((x - x.mean()) ** 3).mean() / s ** 3)


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy()
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def hub_ordering(n0: np.ndarray, n1: np.ndarray) -> np.ndarray:
    """Candidate positions sorted by decreasing N_0 + N_1; ties by position (deterministic)."""
    return np.lexsort((np.arange(len(n0)), -(n0 + n1)))


def hubness(res: Reproducibility, mask: np.ndarray, top_share: float = 0.05,
            flag_at: float = 0.25) -> dict:
    """k-occurrence, opportunity, rates, concentration and agreement of the two halves (H.3).

    Candidates are the profiles that appear in at least one active pool. The uniform value of a
    candidate is U(j) = sum_i [j in P(i)] k / m_i (expected k-occurrence if every pool were drawn
    uniformly); the observed rate N/O is reported next to its uniform rate U/O.
    """
    rows, k = res.rows, res.k
    mk = mask[rows]
    opp = mk.sum(axis=0)
    cand = np.flatnonzero(opp > 0)
    uniform = (mk * (k / res.m[rows])[:, None]).sum(axis=0)
    out: dict = {"n_candidates": int(len(cand)), "n_queries": int(len(rows)), "k": k}
    n_by_half = []
    for h, w in enumerate((res.w0, res.w1)):
        n_h = w[rows].sum(axis=0)
        n_by_half.append(n_h)
        nc, oc, uc = n_h[cand], opp[cand], uniform[cand]
        top_n = int(math.ceil(top_share * len(cand)))
        held = float(np.sort(nc)[::-1][:top_n].sum() / nc.sum())
        out[f"half{h}"] = {
            "k_occurrence_quantiles": {str(q): float(np.quantile(nc, q))
                                       for q in (0, 0.05, 0.25, 0.5, 0.75, 0.95, 1)},
            "k_occurrence_max": float(nc.max()), "k_occurrence_skewness": _skew(nc),
            "rate_quantiles": {str(q): float(np.quantile(nc / oc, q))
                               for q in (0, 0.05, 0.5, 0.95, 1)},
            "uniform_rate_mean": float((uc / oc).mean()),
            "ratio_to_uniform_quantiles": {str(q): float(np.quantile(nc / uc, q))
                                           for q in (0, 0.05, 0.5, 0.95, 1)},
            "ratio_to_uniform_max": float((nc / uc).max()),
            "top_share_of_candidates": top_share, "top_n": top_n,
            "list_slot_share_held_by_top": held, "flag_ge_25pct": bool(held >= flag_at),
            "never_listed": int((nc == 0).sum()),
        }
    n0, n1 = n_by_half[0][cand], n_by_half[1][cand]
    out["spearman_N0_N1"] = _spearman(n0, n1)
    contrib = (res.w0[rows] * res.w1[rows]).sum(axis=0)[cand]
    order = hub_ordering(n0, n1)[:int(math.ceil(top_share * len(cand)))]
    total = float(contrib.sum())
    out["share_of_overlap_from_top_hubs"] = float(contrib[order].sum() / total) if total else None
    out["_hub_positions_private"] = cand[order]          # local use only; stripped before output
    return out


def hub_removed(D0: np.ndarray, D1: np.ndarray, mask: np.ndarray, hub_positions: np.ndarray,
                k: int, rows: np.ndarray) -> Reproducibility:
    """Hubs removed from every pool, lists rebuilt from the precomputed distances (H.3)."""
    drop = np.zeros(mask.shape[1], bool)
    drop[hub_positions] = True
    return reproducibility(D0, D1, mask & ~drop[None, :], k, rows)


# ==============================================================================================
# H.4 Context alignment (descriptive)
# ==============================================================================================
def cross_overlap(w_a: np.ndarray, w_b: np.ndarray, rows: np.ndarray) -> np.ndarray:
    return overlap_counts(w_a[rows], w_b[rows])


def alignment_values(full: Reproducibility, z0: np.ndarray, z1: np.ndarray) -> dict:
    """Per-query AG_Z and S_5^Z (H.4). ``z0``/``z1`` are the context lists' weight matrices for
    the same pools and tie rule. AG_Z uses opposite halves so the two lists share no half."""
    rows = full.rows
    ag = 0.5 * (cross_overlap(full.w0, z1, rows) + cross_overlap(full.w1, z0, rows)) - full.e0
    sz = cross_overlap(z0, z1, rows) - full.e0
    return {"AG": ag, "S_Z": sz}


def alignment_summary(vals: dict, full: Reproducibility, bs: I.ClusterBootstrap,
                      cluster: np.ndarray) -> dict:
    """Bootstrap 95% intervals of AG_Z, S_5^Z and rho_Z = AG_Z / S_5 (ratio of means, same
    resamples). rho_Z is reported only if the 5th percentile of S_5 is > 0 (H.4)."""
    cl = cluster[full.rows]
    b_ag = team_bootstrap_means(bs, vals["AG"], cl)
    b_sz = team_bootstrap_means(bs, vals["S_Z"], cl)
    b_s = team_bootstrap_means(bs, full.e, cl)
    out = {"AG_Z": interval_summary(float(vals["AG"].mean()), b_ag),
           "S_5_Z": interval_summary(float(vals["S_Z"].mean()), b_sz),
           "language": "alignment between neighbourhoods; not causation; no threshold, no verdict"}
    if float(np.percentile(b_s, 5)) > 0:
        with np.errstate(divide="ignore", invalid="ignore"):
            rho = b_ag / b_s
        out["rho_Z"] = {**interval_summary(float(vals["AG"].mean() / full.S), rho),
                        "resamples_with_nonpositive_S5": int((b_s <= 0).sum())}
    else:
        out["rho_Z"] = None
        out["rho_Z_note"] = "not reported: 5th percentile of S_5 is not above 0 (H.4)"
    return out


# ==============================================================================================
# H.2 Leave-one-team-out influence (descriptive; never changes the decision)
# ==============================================================================================
def loto_query_side(e: np.ndarray, team_of_query: np.ndarray, teams: np.ndarray) -> np.ndarray:
    """(a) S_5 without team t's queries; nothing rebuilt."""
    e, team_of_query = np.asarray(e, float), np.asarray(team_of_query)
    total, n = e.sum(), len(e)
    out = np.empty(len(teams))
    for i, t in enumerate(teams):
        sel = team_of_query == t
        out[i] = (total - e[sel].sum()) / (n - sel.sum())
    return out


def loto_full_deletion(D0: np.ndarray, D1: np.ndarray, pools: PoolBuilder, team: np.ndarray,
                       teams: np.ndarray, rows: np.ndarray, k: int) -> np.ndarray:
    """(b) Team t removed from the queries and from every pool; lists re-taken from the
    precomputed distance matrices; m_i, E0_i recomputed; exclusions re-applied on every call."""
    team = np.asarray(team)
    out = np.empty(len(teams))
    for i, t in enumerate(teams):
        in_t = team == t
        keep_rows = np.asarray([r for r in rows if not in_t[r]], int)
        res = reproducibility(D0, D1, pools.mask(drop_candidates=in_t), k, keep_rows)
        out[i] = res.S
    return out


def jackknife_se(values: np.ndarray) -> float:
    """Delete-one-group jackknife standard error: sqrt((T - 1) / T * sum (v - mean)^2)."""
    v = np.asarray(values, float)
    t = len(v)
    return float(np.sqrt((t - 1) / t * ((v - v.mean()) ** 2).sum()))


def loto_summary(values: np.ndarray, labels: list[str], s_full: float,
                 bootstrap_se: float | None = None) -> dict:
    v = np.asarray(values, float)
    dev = v - s_full
    j = int(np.argmax(np.abs(dev)))
    out = {"n_teams": int(len(v)), "min": float(v.min()), "max": float(v.max()),
           "largest_change": float(dev[j]), "largest_change_team": labels[j],
           "S_5_full": float(s_full)}
    if bootstrap_se is not None:
        se = jackknife_se(v)
        ratio = se / bootstrap_se
        out.update({"jackknife_se": se, "bootstrap_se": float(bootstrap_se),
                    "jackknife_to_bootstrap_se_ratio": float(ratio)})
        if ratio > 1.25:
            out["note"] = "the bootstrap interval is probably too narrow because of " \
                          "candidate-side dependence"
    return out


# ==============================================================================================
# H.5 Composition (descriptive)
# ==============================================================================================
def class_concordance(res: Reproducibility, mask: np.ndarray, labels: np.ndarray) -> dict:
    """Per query: share of list weight on candidates with the query's label vs the pool base
    rate. Returns arrays over active rows for each half."""
    rows, k = res.rows, res.k
    labels = np.asarray(labels)
    same = (labels[rows][:, None] == labels[None, :]) & mask[rows]
    base = same.sum(axis=1) / res.m[rows]
    return {"base_rate": base,
            "half0": (res.w0[rows] * same).sum(axis=1) / k,
            "half1": (res.w1[rows] * same).sum(axis=1) / k}


# ==============================================================================================
# H.6 Block decomposition and case-file helpers
# ==============================================================================================
def feature_group(fid: str) -> str:
    for g, prefixes in E3_GROUPS.items():
        if any(fid == p or fid.startswith(p + "_") for p in prefixes):
            return g
    raise KeyError(fid)


def column_contributions(zi: np.ndarray, zj: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """w_c (z_ic - z_jc)^2 per column; the sum is d^2(i, j) (H.6)."""
    return weights * (np.asarray(zi, float) - np.asarray(zj, float)) ** 2


def decompose(contrib: np.ndarray, labels: list[str]) -> dict:
    """Sum column contributions by label (block name or E.3 group)."""
    out: dict = {}
    for c, lab in zip(contrib, labels, strict=True):
        out[lab] = out.get(lab, 0.0) + float(c)
    return out


def weighted_pair_contributions(z: np.ndarray, weights: np.ndarray, pair_w: np.ndarray,
                                rows: np.ndarray) -> np.ndarray:
    """(n_rows, p): sum_j pair_w(i, j) w_c (z_ic - z_jc)^2 without forming 3-d arrays."""
    pw = pair_w[rows]
    zi = z[rows]
    a = pw.sum(axis=1)[:, None] * zi ** 2 - 2 * zi * (pw @ z) + pw @ (z ** 2)
    return a * weights


def neighbour_contrast(z: np.ndarray, weights: np.ndarray, w: np.ndarray, mask: np.ndarray,
                       rows: np.ndarray, k: int, labels: list[str]) -> dict:
    """Aggregate explanation (no player-level output): share of squared distance by label for
    list neighbours versus the exact average random pool pair, and the ratio of the two."""
    near = weighted_pair_contributions(z, weights, w, rows) / k
    pool = weighted_pair_contributions(z, weights, mask.astype(float), rows) \
        / mask[rows].sum(axis=1)[:, None]
    out: dict = {"mean_d2_neighbour": float(near.sum(axis=1).mean()),
                 "mean_d2_random_pool_pair": float(pool.sum(axis=1).mean()), "by_label": {}}
    for lab in dict.fromkeys(labels):
        cols = [i for i, x in enumerate(labels) if x == lab]
        nb, pl = float(near[:, cols].sum(axis=1).mean()), float(pool[:, cols].sum(axis=1).mean())
        out["by_label"][lab] = {
            "neighbour_share_of_d2": nb / out["mean_d2_neighbour"],
            "random_pair_share_of_d2": pl / out["mean_d2_random_pool_pair"],
            "neighbour_to_random_pair_ratio": nb / pl if pl else None}
    return out


def column_contrast(z: np.ndarray, weights: np.ndarray, i: int, j: int,
                    pool_row: np.ndarray) -> np.ndarray:
    """Case-file helper: per column, the neighbour pair's contribution divided by the mean
    contribution of the pairs (i, j') over the whole pool (the exact expectation of a random pool
    pair). Small values = columns where the neighbour is unusually close."""
    pair = column_contributions(z[i], z[j], weights)
    ref = (weights * (z[i][None, :] - z[pool_row]) ** 2).mean(axis=0)
    return np.divide(pair, ref, out=np.full_like(pair, np.nan), where=ref > 0)


def rank_in_pool(D: np.ndarray, mask: np.ndarray, i: int, j: int) -> float:
    """Rank of candidate j among query i's pool (average rank for ties); NaN if j not in pool."""
    if not mask[i, j]:
        return float("nan")
    d = D[i][mask[i]]
    return float(1 + (d < D[i, j]).sum() + ((d == D[i, j]).sum() - 1) / 2)


def seeded_case_queries(role: np.ndarray, c: np.ndarray, seed: int, per_role: int = 20,
                        extremes: int = 10) -> dict:
    """C: ``per_role`` seeded queries per role plus the highest and lowest c_5 by rule.

    ``c`` is the weighted overlap per query (aligned with ``role``). Rule for the extremes: sort by
    (c, position); the top ``extremes`` by descending c and the bottom by ascending c, ties by
    position. Returns positions only; names and values stay in ignored local files.
    """
    role, c = np.asarray(role), np.asarray(c, float)
    rng = np.random.default_rng(seed)
    seeded: list[int] = []
    for g in sorted(np.unique(role)):
        pos = np.flatnonzero(role == g)
        seeded += sorted(rng.choice(pos, size=min(per_role, len(pos)), replace=False).tolist())
    pos = np.arange(len(c))
    top = np.lexsort((pos, -c))[:extremes]
    bottom = np.lexsort((pos, c))[:extremes]
    return {"seeded": seeded, "highest_c": top.tolist(), "lowest_c": bottom.tolist()}


# ==============================================================================================
# Controls and resource safeguards
# ==============================================================================================
def permute_rows_within(x: np.ndarray, groups: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Label-shuffle control: rows (profile identities) permuted among profiles of the same group
    (role), so the two halves stay marginally identical but lose their correspondence."""
    out = x.copy()
    groups = np.asarray(groups)
    for g in np.unique(groups):
        pos = np.flatnonzero(groups == g)
        out[pos] = x[rng.permutation(pos)]
    return out


def estimate_peak_mb(n: int, p: int, dense_matrices: int = 14, chunk: int = 256) -> float:
    """Rough peak memory (MB) of the dense (n, n) float matrices held at once plus the distance
    chunk (chunk x n x p). Used to refuse a run before it starts."""
    dense = dense_matrices * n * n * 8
    chunk_mb = chunk * n * p * 8 * 3
    return (dense + chunk_mb) / 2 ** 20


def check_memory_budget(n: int, p: int, ceiling_mb: float, dense_matrices: int = 14) -> float:
    est = estimate_peak_mb(n, p, dense_matrices)
    if est > ceiling_mb:
        raise MemoryError(f"estimated peak {est:.0f} MB exceeds the ceiling {ceiling_mb:.0f} MB")
    return est
