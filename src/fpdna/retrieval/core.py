"""Preprocessing fitted on the reference partition, block-weighted distances and ranks.

Protocol sections C, D, E and F. Matrices are numpy arrays (rows = profiles, columns = features in
a fixed order); group labels (coarse role) are arrays aligned with the rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import NormalDist

import numpy as np

_INV = np.vectorize(NormalDist().inv_cdf, otypes=[float])


# ----------------------------------------------------------------------------------------------
# Rank normal scores (section C.1)
# ----------------------------------------------------------------------------------------------
def rank_score(ref: np.ndarray, x: np.ndarray) -> np.ndarray:
    """z = Phi^-1(u), u = (#{ref < x} + 0.5 #{ref = x} + 0.5) / (n + 1).

    For a reference value this equals its mid-rank / (n + 1). Values outside the reference range
    map to 0.5 / (n + 1) or (n + 0.5) / (n + 1): finite, no clipping.
    """
    s = np.sort(np.asarray(ref, dtype=float))
    if np.isnan(s).any():
        raise ValueError("reference contains missing values")
    n = len(s)
    x = np.asarray(x, dtype=float)
    lo = np.searchsorted(s, x, side="left")
    hi = np.searchsorted(s, x, side="right")
    u = (lo + 0.5 * (hi - lo) + 0.5) / (n + 1)
    return _INV(u)


@dataclass
class RankStandardiser:
    """Rank normal scores per group (coarse role) or globally, fitted on reference rows only."""

    by_group: bool = True
    sorted_ref: dict = field(default_factory=dict)
    zero_variance: list = field(default_factory=list)

    def fit(self, ref: np.ndarray, groups: np.ndarray | None) -> RankStandardiser:
        if np.isnan(ref).any():
            raise ValueError("missing values in the reference matrix (protocol E.3: none allowed)")
        keys = np.unique(groups) if self.by_group else [None]
        for g in keys:
            rows = (groups == g) if self.by_group else np.ones(len(ref), bool)
            for j in range(ref.shape[1]):
                col = ref[rows, j].copy()
                if np.all(col == col[0]):
                    self.zero_variance.append((g, j))
                self.sorted_ref[(g, j)] = np.sort(col)
        return self

    def transform(self, x: np.ndarray, groups: np.ndarray | None) -> np.ndarray:
        if np.isnan(x).any():
            raise ValueError("missing values in a matrix to transform (protocol E.3)")
        out = np.empty_like(x, dtype=float)
        keys = np.unique(groups) if self.by_group else [None]
        for g in keys:
            rows = (groups == g) if self.by_group else np.ones(len(x), bool)
            for j in range(x.shape[1]):
                if (g, j) in self.zero_variance:
                    out[rows, j] = 0.0                     # protocol C.2
                else:
                    out[rows, j] = rank_score(self.sorted_ref[(g, j)], x[rows, j])
        return out


@dataclass
class LocationResidualiser:
    """Within-group OLS of each feature on C3, C4, C3^2, C4^2, fitted on the reference (S9)."""

    regressor_cols: tuple[int, int]
    coefs: dict = field(default_factory=dict)

    def _design(self, x: np.ndarray) -> np.ndarray:
        c3, c4 = x[:, self.regressor_cols[0]], x[:, self.regressor_cols[1]]
        return np.column_stack([np.ones(len(x)), c3, c4, c3 ** 2, c4 ** 2])

    def fit(self, ref: np.ndarray, groups: np.ndarray) -> LocationResidualiser:
        for g in np.unique(groups):
            rows = groups == g
            A = self._design(ref[rows])
            self.coefs[g], *_ = np.linalg.lstsq(A, ref[rows], rcond=None)
        return self

    def transform(self, x: np.ndarray, groups: np.ndarray) -> np.ndarray:
        out = x.astype(float).copy()
        keep = list(self.regressor_cols)
        for g in np.unique(groups):
            rows = groups == g
            res = x[rows] - self._design(x[rows]) @ self.coefs[g]
            res[:, keep] = x[rows][:, keep]                # regressors are not residualised
            out[rows] = res
        return out


# ----------------------------------------------------------------------------------------------
# Weights (sections D.2, E.1) and correlation adjustments (S3, S15)
# ----------------------------------------------------------------------------------------------
def block_column_weights(block_of: list[str], block_weights: dict[str, float]) -> np.ndarray:
    """w_c = W_b / n_b for every column c in block b."""
    sizes = {b: block_of.count(b) for b in set(block_of)}
    return np.array([block_weights[b] / sizes[b] for b in block_of])


def participation_ratio(z: np.ndarray) -> float:
    if z.shape[1] == 1:
        return 1.0
    ev = np.clip(np.linalg.eigvalsh(np.corrcoef(z, rowvar=False)), 0, None)
    return float(ev.sum() ** 2 / (ev ** 2).sum())


def ledoit_wolf(x: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit-Wolf (2004) shrinkage towards a scaled identity. Returns (covariance, shrinkage)."""
    xc = x - x.mean(axis=0)
    n, p = xc.shape
    s = xc.T @ xc / n
    mu = np.trace(s) / p
    f = mu * np.eye(p)
    d2 = ((s - f) ** 2).sum()
    b2_bar = sum(((np.outer(r, r) - s) ** 2).sum() for r in xc) / n ** 2
    b2 = min(b2_bar, d2)
    shrink = 0.0 if d2 == 0 else b2 / d2
    return shrink * f + (1 - shrink) * s, float(shrink)


@dataclass
class BlockWhitener:
    """Whiten each block with its reference Ledoit-Wolf covariance (S15)."""

    block_of: list[str]
    mats: dict = field(default_factory=dict)
    means: dict = field(default_factory=dict)

    def fit(self, ref: np.ndarray) -> BlockWhitener:
        for b in dict.fromkeys(self.block_of):
            cols = [i for i, bb in enumerate(self.block_of) if bb == b]
            cov, _ = ledoit_wolf(ref[:, cols])
            vals, vecs = np.linalg.eigh(cov)
            self.mats[b] = vecs @ np.diag(1 / np.sqrt(vals)) @ vecs.T
            self.means[b] = ref[:, cols].mean(axis=0)
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        out = x.astype(float).copy()
        for b, m in self.mats.items():
            cols = [i for i, bb in enumerate(self.block_of) if bb == b]
            out[:, cols] = (x[:, cols] - self.means[b]) @ m
        return out


# ----------------------------------------------------------------------------------------------
# Distances (section D.2)
# ----------------------------------------------------------------------------------------------
def distances(q: np.ndarray, g: np.ndarray, weights: np.ndarray, metric: str = "euclidean",
              chunk: int = 256) -> np.ndarray:
    """Weighted distance between every query row and every gallery row.

    euclidean: sqrt(sum_c w_c (q_c - g_c)^2); manhattan: sum_c w_c |q_c - g_c|.
    """
    out = np.empty((len(q), len(g)))
    if metric == "euclidean":
        qs, gs = q * np.sqrt(weights), g * np.sqrt(weights)
        for i in range(0, len(q), chunk):
            diff = qs[i:i + chunk, None, :] - gs[None, :, :]
            out[i:i + chunk] = np.sqrt((diff ** 2).sum(axis=2))
    elif metric == "manhattan":
        for i in range(0, len(q), chunk):
            diff = q[i:i + chunk, None, :] - g[None, :, :]
            out[i:i + chunk] = (np.abs(diff) * weights).sum(axis=2)
    else:
        raise ValueError(metric)
    return out


# ----------------------------------------------------------------------------------------------
# Ranks (section F.1)
# ----------------------------------------------------------------------------------------------
def true_rank(dist_row: np.ndarray, true_idx: int, candidates: np.ndarray) -> float:
    """Rank of the correct candidate among ``candidates`` (boolean mask, true one included).

    Ties get the average rank of the tied block.
    """
    if not candidates[true_idx]:
        raise ValueError("the correct candidate is not in the candidate set")
    d = dist_row[candidates]
    dt = dist_row[true_idx]
    less = int((d < dt).sum())
    eq = int((d == dt).sum())
    return 1 + less + (eq - 1) / 2


def expected_block_rr(a: int, m: int) -> float:
    """E[1/rank] when the correct candidate is uniformly placed in a block of m after a others."""
    return float(np.mean(1.0 / (a + np.arange(1, m + 1))))


def expected_block_topk(a: int, m: int, k: int) -> float:
    return max(0, min(k - a, m)) / m


def harmonic_rr(m: int) -> float:
    """E[1/rank] for a uniformly random ranking of m candidates: H(m) / m."""
    return expected_block_rr(0, m)
