"""Cluster-bootstrap inference, H1-H3 tests and the preregistered verdict (sections K and L).

The bootstrap resamples teams (clusters) with replacement. Per-query values are computed once on
fixed galleries; a resample only reweights them, so galleries and ranks never change.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ALPHA = 0.05
DELTA_MIN = 0.10


def direction_average(rr_a: np.ndarray, rr_b: np.ndarray) -> np.ndarray:
    """Profile score s_q: mean of the two directions' reciprocal ranks (protocol K.1)."""
    a = rr_a if hasattr(rr_a, "astype") else np.asarray(rr_a)
    b = rr_b if hasattr(rr_b, "astype") else np.asarray(rr_b)
    return (a.astype(float) + b.astype(float)) / 2           # keeps a pandas index if given


def cluster_counts(n_clusters: int, n_boot: int, seed: int) -> np.ndarray:
    """K[b, c] = number of times cluster c is drawn in resample b (n_clusters draws each)."""
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, n_clusters, size=(n_boot, n_clusters))
    return np.stack([np.bincount(row, minlength=n_clusters) for row in draws])


@dataclass
class ClusterBootstrap:
    """Paired cluster bootstrap over a fixed list of clusters."""

    K: np.ndarray                      # (B, C) counts

    def means(self, values: np.ndarray, cluster: np.ndarray) -> np.ndarray:
        """Bootstrap distribution of the mean of ``values`` (per query, cluster index per query)."""
        c = self.K.shape[1]
        sums = np.bincount(cluster, weights=values, minlength=c)
        counts = np.bincount(cluster, minlength=c).astype(float)
        num, den = self.K @ sums, self.K @ counts
        if (den == 0).any():
            raise ValueError("a resample contains no query")
        return num / den


def summarise(point: float, boot: np.ndarray) -> dict:
    """Point estimate, two-sided 95% interval, one-sided bounds and one-sided p for > 0."""
    b = len(boot)
    return {
        "estimate": float(point),
        "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
        "lower_one_sided_95": float(np.percentile(boot, 5)),
        "upper_one_sided_95": float(np.percentile(boot, 95)),
        "p_one_sided_gt0": float((1 + (boot <= 0).sum()) / (b + 1)),
    }


def nu_stat(diff: np.ndarray, null_rr: np.ndarray) -> float:
    """nu = mean(s - w) / (1 - mean(w))."""
    gap = 1 - float(np.mean(null_rr))
    if gap <= 0:
        raise ValueError("null baseline already perfect: nu undefined")
    return float(np.mean(diff)) / gap


def nu_boot(bs: ClusterBootstrap, diff: np.ndarray, null_rr: np.ndarray,
            cluster: np.ndarray) -> np.ndarray:
    gap = 1 - bs.means(null_rr, cluster)
    if (gap <= 0).any():
        raise ValueError("null baseline perfect in a resample: nu undefined")
    return bs.means(diff, cluster) / gap


def holm(pvalues: dict[str, float], alpha: float = ALPHA) -> dict[str, bool]:
    """Holm step-down: reject in order of p while p <= alpha / (m - i)."""
    order = sorted(pvalues, key=pvalues.get)
    m = len(order)
    out = {k: False for k in pvalues}
    for i, k in enumerate(order):
        if pvalues[k] <= alpha / (m - i):
            out[k] = True
        else:
            break
    return out


def verdict(p_h1: float, nu_lower_one_sided: float, nu_upper_two_sided: float,
            p_h2: float, p_h3: float, alpha: float = ALPHA,
            delta_min: float = DELTA_MIN) -> dict:
    """Preregistered verdict (protocol L; failure bound = 97.5th percentile, notes 2.1)."""
    h1 = p_h1 <= alpha
    secondary = holm({"H2": p_h2, "H3": p_h3}, alpha) if h1 else {"H2": False, "H3": False}
    if h1 and nu_lower_one_sided >= delta_min and all(secondary.values()):
        v = "supported"
    elif nu_upper_two_sided < delta_min:
        v = "failure"
    else:
        v = "inconclusive"
    return {"H1_rejected": h1, "H2_rejected": secondary["H2"], "H3_rejected": secondary["H3"],
            "H2_H3_tested": h1, "verdict": v}
