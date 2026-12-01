"""WP7 robustness helpers: splits, deployment cells, team-only vectors, team splits, screen.

Implements `docs/phase2b_robustness_protocol.md` (Gate 3). Pure functions on in-memory tables;
nothing here reads data files or computes retrieval results.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

EARLY, LATE, MIDDLE = 0, 1, -1


# ----------------------------------------------------------------------------------------------
# R2: gap split and its matched-exposure control
# ----------------------------------------------------------------------------------------------
def _ordered(pm: pd.DataFrame) -> pd.DataFrame:
    return pm.sort_values(["profile_id", "dateutc", "match_id"])


def gap_labels(pm: pd.DataFrame, minutes_col: str = "minutes_lo__regulation") -> np.ndarray:
    """0 = early, 1 = late, -1 = middle (excluded), aligned with ``pm``'s rows.

    Rows are sorted by date per profile. With T the profile's total minutes and c the minutes
    before a row: early if c < T/3; late if c >= 2T/3; middle otherwise (protocol R2).
    """
    s = _ordered(pm)
    m = s[minutes_col].astype(float)
    before = m.groupby(s["profile_id"]).cumsum() - m
    total = m.groupby(s["profile_id"]).transform("sum")
    lab = np.where(before < total / 3, EARLY, np.where(before >= 2 * total / 3, LATE, MIDDLE))
    return pd.Series(lab, index=s.index).reindex(pm.index).to_numpy()


def matched_control_labels(pm: pd.DataFrame, gap: np.ndarray) -> np.ndarray:
    """Descriptive control: the same early and late rows, re-assigned alternately by date.

    Uses exactly the matches of the gap split (middle stays excluded), so exposure per part is
    comparable, but the two parts are interleaved in time instead of separated by a gap.
    """
    s = pm.assign(_g=gap)
    s = _ordered(s[s["_g"] != MIDDLE])
    alt = s.groupby("profile_id").cumcount() % 2
    out = pd.Series(MIDDLE, index=pm.index)
    out.loc[alt.index] = alt.to_numpy()
    return out.to_numpy()


# ----------------------------------------------------------------------------------------------
# R1: deployment cells
# ----------------------------------------------------------------------------------------------
def width_thresholds(c4: pd.Series, role: pd.Series) -> pd.Series:
    """Median lateral offset (C4) per coarse role, over the profiles in ``c4``."""
    return c4.groupby(role.reindex(c4.index)).median()


def width_class(c4: pd.Series, role: pd.Series, thresholds: pd.Series) -> pd.Series:
    """'wide' if C4 >= the role's threshold, else 'central' (protocol R1)."""
    thr = role.reindex(c4.index).map(thresholds)
    if thr.isna().any() or c4.isna().any():
        raise ValueError("missing C4 or role threshold")
    return pd.Series(np.where(c4 >= thr, "wide", "central"), index=c4.index)


def deployment_mask(q: pd.DataFrame, g: pd.DataFrame) -> np.ndarray:
    """Same single team, same coarse role, same width class (queries x gallery).

    ``q`` and ``g`` have columns team, role, width, single.
    """
    same = np.ones((len(q), len(g)), dtype=bool)
    for c in ("team", "role", "width"):
        same &= q[c].to_numpy()[:, None] == g[c].to_numpy()[None, :]
    same &= q["single"].to_numpy()[:, None] & g["single"].to_numpy()[None, :]
    return same


# ----------------------------------------------------------------------------------------------
# R3: team-only vectors
# ----------------------------------------------------------------------------------------------
def team_only_vectors(z: np.ndarray, team: np.ndarray) -> np.ndarray:
    """Every row replaced by its team's full mean (self included): identical within a team."""
    df = pd.DataFrame(z)
    return df.groupby(np.asarray(team)).transform("mean").to_numpy()


def nearest_team(zq_team: np.ndarray, zr_team: np.ndarray, team_r: np.ndarray,
                 weights: np.ndarray) -> np.ndarray:
    """For each query team vector, the gallery team whose (identical) vector is closest."""
    teams = pd.unique(np.asarray(team_r))
    first = [int(np.flatnonzero(team_r == t)[0]) for t in teams]
    tv = zr_team[first]
    d = (((zq_team[:, None, :] - tv[None, :, :]) ** 2) * weights).sum(axis=2)
    return np.asarray(teams)[d.argmin(axis=1)]


# ----------------------------------------------------------------------------------------------
# R4: league-stratified team splits and the reliability screen
# ----------------------------------------------------------------------------------------------
def league_stratified_splits(team_league: pd.Series, n: int, seed_base: int) -> list[set]:
    """Group A team sets for splits k = 1..n; group B is the complement.

    Within each league, teams are shuffled with seed ``seed_base + k`` and the first
    floor(n_league / 2) go to group A.
    """
    out = []
    leagues = sorted(team_league.unique())
    for k in range(1, n + 1):
        rng = np.random.default_rng(seed_base + k)
        a: set = set()
        for lg in leagues:
            teams = np.array(sorted(team_league.index[team_league == lg]))
            perm = rng.permutation(teams)
            a |= set(perm[: len(teams) // 2].tolist())
        out.append(a)
    return out


def screen(reliability: dict[str, float], threshold: float = 0.7) -> list[str]:
    """Quantitative Gate 1 screen: keep features with reliability >= threshold."""
    return [f for f, v in reliability.items() if np.isfinite(v) and v >= threshold]


def restrict_blocks(blocks: dict[str, list[str]], keep: list[str]) -> dict[str, list[str]]:
    """Blocks with only the kept features; empty blocks are dropped."""
    out = {b: [f for f in cols if f in keep] for b, cols in blocks.items()}
    return {b: c for b, c in out.items() if c}


# ----------------------------------------------------------------------------------------------
# ADD-2 and DEV-2 (approved 2026-11-16, before any WP7 result)
# ----------------------------------------------------------------------------------------------
def zero_fill(rr: pd.Series, null: pd.Series, mismatch: pd.Series) -> tuple[pd.Series, pd.Series]:
    """ADD-2 (descriptive lower bound): a direction whose correct candidate is absent from the
    deployment cell (width class changed) scores RR = 0, and so does its null, since no ranking
    can retrieve an absent candidate. Other unscorable directions stay missing."""
    rr = rr.copy()
    null = null.copy()
    rr[mismatch] = 0.0
    null[mismatch] = 0.0
    return rr, null


def cross_group_profiles(pm: pd.DataFrame, group_a_teams: set) -> set:
    """DEV-2: profiles with player-matches at teams in both groups of a team split."""
    in_a = pm["team_id"].isin(group_a_teams)
    g = in_a.groupby(pm["profile_id"]).agg(["min", "max"])
    return set(g.index[g["min"] != g["max"]])
