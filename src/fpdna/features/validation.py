"""Statistical helpers for Phase 1.2b feature validation.

Reliability is always reported three ways so that positional differences cannot inflate it:

* ``pooled``: across all profiles (inflated by position; reported only for contrast)
* ``within_role``: within the coarse players.json role (DF/MD/FW), size-weighted mean of the
  per-role Spearman correlations; every profile is kept, mixed players included
* ``location_residual``: after regressing each half's values on the profile's continuous
  location descriptors (team-relative depth D, lateral offset C and their squares); no
  positional classification at all
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_STRATUM = 20


def spearman(a: pd.Series, b: pd.Series) -> float:
    m = pd.concat([a, b], axis=1).dropna()
    if len(m) < 3:
        return np.nan
    return float(m.iloc[:, 0].rank().corr(m.iloc[:, 1].rank()))


def spearman_brown(r: float) -> float:
    return np.nan if r is None or np.isnan(r) or r <= -1 else 2 * r / (1 + r)


def within_strata(a: pd.Series, b: pd.Series, strata: pd.Series) -> float:
    """Size-weighted mean of per-stratum Spearman correlations (strata with >= 20 pairs)."""
    vals, weights = [], []
    for s in strata.dropna().unique():
        idx = strata.index[strata == s]
        pair = pd.concat([a.reindex(idx), b.reindex(idx)], axis=1).dropna()
        if len(pair) >= MIN_STRATUM:
            vals.append(spearman(pair.iloc[:, 0], pair.iloc[:, 1]))
            weights.append(len(pair))
    return float(np.average(vals, weights=weights)) if vals else np.nan


def residualize(v: pd.Series, X: pd.DataFrame) -> pd.Series:
    """OLS residuals of v on [1, X, X^2] (rows with any missing value are dropped)."""
    Z = pd.concat([X, X.pow(2).add_suffix("_sq")], axis=1)
    m = pd.concat([v.rename("_v"), Z], axis=1).dropna()
    if len(m) < Z.shape[1] + 5:
        return pd.Series(np.nan, index=v.index)
    A = np.column_stack([np.ones(len(m)), m.drop(columns="_v").to_numpy(float)])
    coef, *_ = np.linalg.lstsq(A, m["_v"].to_numpy(float), rcond=None)
    return pd.Series(m["_v"].to_numpy(float) - A @ coef, index=m.index).reindex(v.index)


def reliability_views(a: pd.Series, b: pd.Series, role: pd.Series,
                      location: pd.DataFrame) -> dict:
    """Split-half Spearman (and Spearman-Brown) in the three views."""
    pooled = spearman(a, b)
    within = within_strata(a, b, role)
    resid = spearman(residualize(a, location), residualize(b, location))
    return {"n": int(pd.concat([a, b], axis=1).dropna().shape[0]),
            "pooled": pooled, "within_role": within, "location_residual": resid,
            "sb_pooled": spearman_brown(pooled), "sb_within_role": spearman_brown(within),
            "sb_location_residual": spearman_brown(resid)}


def bootstrap_within_role(a: pd.Series, b: pd.Series, role: pd.Series, n_boot: int,
                          rng: np.random.Generator) -> tuple[float, float]:
    """95% interval of the within-role split-half Spearman, resampling profiles."""
    idx = pd.concat([a, b, role], axis=1).dropna().index.to_numpy()
    vals = []
    for _ in range(n_boot):
        s = rng.choice(idx, size=len(idx), replace=True)
        aa = pd.Series(a.loc[s].to_numpy(), index=range(len(s)))
        bb = pd.Series(b.loc[s].to_numpy(), index=range(len(s)))
        rr = pd.Series(role.loc[s].to_numpy(), index=range(len(s)))
        vals.append(within_strata(aa, bb, rr))
    q = np.nanquantile(vals, [0.025, 0.975])
    return float(q[0]), float(q[1])


def icc1(values: pd.Series, groups: pd.Series) -> float:
    """One-way random-effects ICC(1) with unequal group sizes (groups of size >= 2)."""
    df = pd.DataFrame({"v": values.astype(float), "g": groups}).dropna()
    sizes = df.groupby("g").size()
    df = df[df["g"].isin(sizes[sizes >= 2].index)]
    sizes = df.groupby("g").size()
    k, n = len(sizes), len(df)
    if k < 3:
        return np.nan
    grand = df["v"].mean()
    means = df.groupby("g")["v"].mean()
    msb = (sizes * (means - grand) ** 2).sum() / (k - 1)
    msw = ((df["v"] - df["g"].map(means)) ** 2).sum() / (n - k)
    k0 = (n - (sizes ** 2).sum() / n) / (k - 1)
    denom = msb + (k0 - 1) * msw
    return float((msb - msw) / denom) if denom > 0 else np.nan


def disjoint_minute_samples(matches: pd.DataFrame, target: float, rng: np.random.Generator,
                            minutes_col: str = "minutes_mid__regulation") -> pd.DataFrame:
    """Two disjoint random sets of a profile's matches, each reaching ``target`` minutes.

    ``matches`` has one row per (profile_id, match_id) with ``minutes_col``. Returns rows with
    a ``sample`` column (0 or 1); profiles that cannot fill both samples are dropped.
    """
    out = []
    for _pid, g in matches.groupby("profile_id", sort=False):
        if g[minutes_col].sum() < 2 * target:
            continue
        order = g.sample(frac=1.0, random_state=int(rng.integers(0, 2**31 - 1)))
        cum = order[minutes_col].cumsum()
        first_end = int(np.searchsorted(cum.to_numpy(), target)) + 1
        a = order.iloc[:first_end]
        rest = order.iloc[first_end:]
        cum2 = rest[minutes_col].cumsum().to_numpy()
        if len(cum2) == 0 or cum2[-1] < target:
            continue
        second_end = int(np.searchsorted(cum2, target)) + 1
        bset = rest.iloc[:second_end]
        out.append(a.assign(sample=0))
        out.append(bset.assign(sample=1))
    return pd.concat(out) if out else matches.iloc[0:0].assign(sample=[])
