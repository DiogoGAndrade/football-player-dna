"""Deterministic, seeded selection of pilot queries and comparators (pure functions, no I/O).

Every random-looking choice is a SHA-256 hash of (seed, label, profile codes), so a selection never
depends on player names, fame or iteration order and can be reproduced exactly.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np

ROLES = ("DF", "MD", "FW")
CONDITIONS = ("C_far", "C_ctx", "C_near")


def hkey(seed: int, *parts: object) -> int:
    """Stable 64-bit integer from a seed and labels."""
    text = "|".join([str(seed), *map(str, parts)]).encode()
    return int.from_bytes(hashlib.sha256(text).digest()[:8], "big")


def stability_tertiles(
    c10: np.ndarray, role: np.ndarray, seed: int, codes: np.ndarray
) -> np.ndarray:
    """Within-role tertile (0 = least stable .. 2 = most stable) of ``c10``; ties by seeded hash."""
    out = np.full(len(c10), -1, dtype=int)
    for g in np.unique(role):
        idx = np.flatnonzero(role == g)
        order = sorted(idx, key=lambda i: (c10[i], hkey(seed, "tertile", codes[i])))
        n = len(order)
        for rank, i in enumerate(order):
            out[i] = min(2, rank * 3 // n)
    return out


def select_queries(
    codes: np.ndarray, role: np.ndarray, tertile: np.ndarray, seed: int, per_cell: int = 2
) -> tuple[list[int], dict]:
    """``per_cell`` queries for every (role, tertile) cell, plus the ordered reserve of each cell.

    Selection uses profile codes only: cell members are ordered by hash(seed, code).
    """
    chosen: list[int] = []
    reserve: dict = {}
    for g in ROLES:
        for t in range(3):
            cell = np.flatnonzero((role == g) & (tertile == t))
            order = sorted(cell, key=lambda i: hkey(seed, "query", codes[i]))
            if len(order) < per_cell:
                raise ValueError(f"cell {g}/{t} has only {len(order)} profiles")
            chosen += [int(i) for i in order[:per_cell]]
            reserve[f"{g}/{t}"] = [int(i) for i in order[per_cell:]]
    return chosen, reserve


@dataclass
class Triplet:
    query: int
    b: int
    comparators: dict  # condition -> index
    ranks: dict  # condition / "B" -> 1-based rank in the primary pool
    pool_size: int
    exposure_eligible: dict  # condition -> number of eligible candidates
    problems: list


def pool_order(d_row: np.ndarray, pool_row: np.ndarray, codes: np.ndarray, seed: int) -> list[int]:
    """Pool members by increasing distance; exact ties by seeded hash (deterministic)."""
    members = np.flatnonzero(pool_row)
    return sorted(members, key=lambda j: (d_row[j], hkey(seed, "tie", codes[j])))


def build_triplet(
    i: int,
    d_primary: np.ndarray,
    d_location: np.ndarray,
    pool: np.ndarray,
    minutes: np.ndarray,
    person: np.ndarray,
    codes: np.ndarray,
    seed: int,
    tolerance: float = 0.25,
    near_ranks: tuple[int, int] = (11, 30),
    top_excluded: int = 10,
) -> Triplet:
    """B and the three comparators for query ``i``.

    B = rank 1 in the primary full-season pool. All comparators come from the same pool (so the
    role, width, identity and teammate exclusions already hold), are exposure-matched to B
    (|minutes - minutes_B| <= tolerance x minutes_B), are distinct from A, B and each other, and
    are different people. No condition is ever filled with a substitute: a condition that cannot
    be built is reported in ``problems``.
    """
    order = pool_order(d_primary[i], pool[i], codes, seed)
    rank = {j: r + 1 for r, j in enumerate(order)}
    m = len(order)
    problems: list[str] = []
    if m == 0:
        return Triplet(i, -1, {}, {}, 0, {}, ["empty pool"])
    b = order[0]
    lo, hi = minutes[b] * (1 - tolerance), minutes[b] * (1 + tolerance)
    taken = {i, b}

    def eligible(j: int) -> bool:
        return (
            j not in taken
            and person[j] != person[b]
            and person[j] != person[i]
            and lo <= minutes[j] <= hi
        )

    comps: dict = {}
    counts: dict = {}
    # C_near: ranks 11-30 of the primary ranking
    near = [j for j in order[near_ranks[0] - 1 : near_ranks[1]] if eligible(j)]
    counts["C_near"] = len(near)
    if near:
        comps["C_near"] = min(near, key=lambda j: hkey(seed, "near", codes[i], codes[j]))
        taken.add(comps["C_near"])
    else:
        problems.append("C_near: no exposure-matched candidate at ranks 11-30")
    # C_ctx: nearest by the location-only representation, outside the model's top-10
    top = set(order[:top_excluded])
    ctx = [
        j for j in pool_order(d_location[i], pool[i], codes, seed) if j not in top and eligible(j)
    ]
    counts["C_ctx"] = len(ctx)
    if ctx:
        comps["C_ctx"] = ctx[0]
        taken.add(ctx[0])
    else:
        problems.append("C_ctx: no exposure-matched location-only candidate outside the top 10")
    # C_far: outer half of the primary ranking
    far = [j for j in order[(m + 1) // 2 :] if eligible(j)]
    counts["C_far"] = len(far)
    if far:
        comps["C_far"] = min(far, key=lambda j: hkey(seed, "far", codes[i], codes[j]))
        taken.add(comps["C_far"])
    else:
        problems.append("C_far: no exposure-matched candidate in the outer half")
    ranks = {"B": 1, **{c: rank[j] for c, j in comps.items()}}
    return Triplet(i, b, comps, ranks, m, counts, problems)
