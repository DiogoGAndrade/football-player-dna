"""Phase 1.3 helpers: evaluate team-context variants of a feature without adopting any.

Every function returns a *candidate* variant or a diagnostic. Nothing here is applied to the
feature table; the variants exist only so that what each one removes can be measured.

* ``loo_team_centre``: value minus the leave-one-out mean of the player's teammates, so a
  player's own value never enters their team's mean.
* ``possession_scale``: rate x (0.5 / p)^k for features done in possession, rate x
  (0.5 / (1 - p))^k for features done out of possession. ``k = 1`` is the proposed T23;
  ``k = 0.5`` is a dampened form used to test whether over-correction is a scale effect.
* ``exposure_weighted_possession``: a profile's possession, weighted by its own minutes in each
  team-match, rather than its team's season mean.
* ``removed_r2``: share of the removed component (raw - variant) explained by a set of
  descriptors, i.e. *what* an adjustment takes out.
* ``within_role_matrix`` / ``flag_pairs``: feature-to-feature (never player-to-player)
  correlation structure.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.features import validation as V


def role_centre(values: pd.Series, role: pd.Series) -> pd.Series:
    """Value minus its coarse-role mean."""
    return values - values.groupby(role.reindex(values.index)).transform("mean")


def loo_team_centre(values: pd.Series, team: pd.Series, min_others: int = 5
                    ) -> tuple[pd.Series, pd.Series]:
    """Leave-one-out team centring.

    Returns ``(centred, n_others)``. ``centred`` is ``value - mean(teammates' values)``, where
    teammates are the other rows with the same ``team`` and a non-missing value. It is NaN when
    fewer than ``min_others`` teammates exist.
    """
    df = pd.DataFrame({"v": values.astype(float), "g": team.reindex(values.index)})
    ok = df["v"].notna() & df["g"].notna()
    s = df.loc[ok].groupby("g")["v"].transform("sum")
    n = df.loc[ok].groupby("g")["v"].transform("count")
    others = (n - 1).reindex(df.index)
    loo_mean = ((s - df.loc[ok, "v"]) / (n - 1)).reindex(df.index)
    centred = (df["v"] - loo_mean).where(others >= min_others)
    return centred, others.fillna(0).astype(int)


def possession_scale(values: pd.Series, p: pd.Series, defending: bool,
                     k: float = 1.0) -> pd.Series:
    """Possession-scaled rate; ``p`` is the player's own team's possession share."""
    p = p.reindex(values.index).astype(float)
    base = 0.5 / (1 - p) if defending else 0.5 / p
    return values * base.pow(k)


def exposure_weighted_possession(pm: pd.DataFrame, pos: pd.DataFrame, column: str,
                                 group_cols: list[str],
                                 weight_col: str = "minutes_mid__regulation") -> pd.Series:
    """Minutes-weighted mean of team-match possession ``column`` over each group's matches.

    ``pm`` has one row per player-match with ``match_id``, ``team_id``, ``group_cols`` and
    ``weight_col``; ``pos`` has one row per team-match.
    """
    m = pm[["match_id", "team_id", weight_col, *group_cols]].merge(
        pos[["match_id", "team_id", column]], on=["match_id", "team_id"], how="left")
    m = m[m[column].notna() & (m[weight_col] > 0)]
    w = m[weight_col].astype(float)
    num = (m[column] * w).groupby([m[c] for c in group_cols]).sum()
    den = w.groupby([m[c] for c in group_cols]).sum()
    return (num / den).rename(column)


def removed_r2(raw: pd.Series, variant: pd.Series, X: pd.DataFrame) -> float:
    """R^2 of the removed component (raw - variant) regressed on ``X`` (OLS with intercept).

    The two series should be on a comparable scale (for example both role-centred). Returns NaN
    when the removed component has no variance.
    """
    removed = (raw - variant).rename("_r")
    m = pd.concat([removed, X], axis=1).dropna()
    if len(m) < X.shape[1] + 5 or m["_r"].var() <= 0:
        return np.nan
    A = np.column_stack([np.ones(len(m)), m.drop(columns="_r").to_numpy(float)])
    y = m["_r"].to_numpy(float)
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    resid = y - A @ coef
    return float(1 - resid.var() / y.var())


def role_dummies(role: pd.Series) -> pd.DataFrame:
    """Indicator columns for all but the first role (for use with an intercept)."""
    return pd.get_dummies(role, prefix="role", drop_first=True, dtype=float)


def within_role_matrix(df: pd.DataFrame, role: pd.Series) -> pd.DataFrame:
    """Size-weighted within-role Spearman correlation for every pair of columns."""
    cols = list(df.columns)
    out = pd.DataFrame(np.eye(len(cols)), index=cols, columns=cols)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            rho = V.within_strata(df[a], df[b], role.reindex(df.index))
            out.loc[a, b] = out.loc[b, a] = rho
    return out


def flag_pairs(matrix: pd.DataFrame, threshold: float) -> list[tuple[str, str, float]]:
    """Pairs with |rho| >= threshold, strongest first."""
    cols = list(matrix.columns)
    pairs = [(a, b, float(matrix.loc[a, b])) for i, a in enumerate(cols) for b in cols[i + 1:]
             if abs(matrix.loc[a, b]) >= threshold]
    return sorted(pairs, key=lambda t: -abs(t[2]))


def nearest_role(values: pd.Series, role: pd.Series) -> pd.Series:
    """The role whose median ``values`` is closest to each profile's value (1-D, e.g. depth).

    Used only to count profiles whose location sits nearer another coarse role's typical
    location than their own: a descriptive measure of positional uncertainty, not a label.
    """
    r = role.reindex(values.index)
    medians = values.groupby(r).median()
    v = values.dropna()
    dist = pd.DataFrame({k: (v - m).abs() for k, m in medians.items()})
    return dist.idxmin(axis=1).reindex(values.index)
