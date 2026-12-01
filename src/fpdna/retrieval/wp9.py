"""WP9 exploratory reliability diagnostics: pure functions (no data files, no decisions).

Implements ``docs/wp9_exploratory_protocol_draft.md`` (v0.2, approved; section references such as
"section 3" point to that file). Everything here works on in-memory arrays and tables. Nothing
here reads Wyscout files and nothing here decides whether the real run may start (the guard lives
in ``scripts/run_wp9.py`` and ``configs/wp9_config.json``).

Labels follow the WP7 convention: 0 and 1 are the two parts, -1 (``wp7.MIDDLE``) is a row that is
not used in that arm. All label arrays are aligned with the rows of the player-match table.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.retrieval import similarity as S
from fpdna.retrieval import wp7 as R7

UNUSED = R7.MIDDLE            # -1
ROLES = ("DF", "MD", "FW")


# ==============================================================================================
# Section 3: arm labels
# ==============================================================================================
def global_match_labels(match_ids: np.ndarray, seed: int) -> pd.Series:
    """E2: one random part (0/1) per MATCH, shared by every player. Seeded, deterministic, and
    independent of which rows an arm uses (it is drawn over the sorted unique match ids)."""
    ids = np.unique(np.asarray(match_ids))
    rng = np.random.default_rng(seed)
    return pd.Series(rng.integers(0, 2, size=len(ids)), index=ids)


def e2_labels(pm: pd.DataFrame, gap: np.ndarray, seed: int) -> np.ndarray:
    """E2: the rows of the E3 gap split (middle third excluded), each match assigned globally to
    one part. A match therefore enters the SAME part for every player (no B.2 crossing)."""
    glob = global_match_labels(pm["match_id"].to_numpy(), seed)
    lab = glob.reindex(pm["match_id"].to_numpy()).to_numpy().astype(int)
    return np.where(np.asarray(gap) == UNUSED, UNUSED, lab)


def e1star_labels(pm: pd.DataFrame, e2: np.ndarray, seed: int) -> np.ndarray:
    """E1*: E2's labels permuted WITHIN each player (over the player's used rows). Each player
    keeps exactly E2's per-player part sizes (in matches) but assignment is per player, not global.
    Rows are visited in (profile_id, match_id) order, so the result does not depend on row order."""
    e2 = np.asarray(e2)
    out = np.full(len(pm), UNUSED, dtype=int)
    df = pd.DataFrame({"profile_id": pm["profile_id"].to_numpy(),
                       "match_id": pm["match_id"].to_numpy(), "lab": e2,
                       "pos": np.arange(len(pm))})
    df = df[df["lab"] != UNUSED].sort_values(["profile_id", "match_id"])
    rng = np.random.default_rng(seed)
    for _pid, g in df.groupby("profile_id", sort=True):
        out[g["pos"].to_numpy()] = rng.permutation(g["lab"].to_numpy())
    return out


def build_arm_labels(pm: pd.DataFrame, odd_even: np.ndarray, gap: np.ndarray,
                     ctl: np.ndarray, e2_seed: int, e1star_seed: int) -> dict[str, np.ndarray]:
    """The five registered arms. E1 and E3 come from the WP7 functions the caller supplies."""
    e2 = e2_labels(pm, gap, e2_seed)
    return {"E0": np.asarray(odd_even), "E1": np.asarray(ctl),
            "E1star": e1star_labels(pm, e2, e1star_seed), "E2": e2, "E3": np.asarray(gap)}


# ==============================================================================================
# Section 2: harmonised population, per-part descriptives
# ==============================================================================================
def part_table(pm: pd.DataFrame, labels: np.ndarray, minutes_col: str = "minutes_lo__regulation",
               act_col: str | None = "act__regulation") -> pd.DataFrame:
    """Per profile: lower-bound minutes, matches and (optionally) action counts in part 0 and 1
    (zero when a part is empty). Metadata only; no feature is computed."""
    lab = np.asarray(labels)
    need = {"profile_id": pm["profile_id"].to_numpy(), "match_id": pm["match_id"].to_numpy(),
            "minutes": pm[minutes_col].to_numpy(), "_lab": lab}
    if act_col is not None:
        need["act"] = pm[act_col].to_numpy()
    sub = pd.DataFrame(need)                       # slim copy: the player-match table is wide
    sub = sub[sub["_lab"].isin([0, 1])]
    cols = {"minutes": ("minutes", "sum"), "matches": ("match_id", "size")}
    if act_col is not None:
        cols["act"] = ("act", "sum")
    g = sub.groupby(["profile_id", "_lab"]).agg(**cols).unstack("_lab")
    out = {}
    for name in cols:
        for part in (0, 1):
            key = (name, part)
            out[f"{name}_{part}"] = g[key] if key in g.columns else pd.Series(dtype=float)
    return pd.DataFrame(out).fillna(0.0)


def eligible_in_all(tables: dict[str, pd.DataFrame], candidates: pd.Index, minimum: float,
                    ) -> tuple[pd.Index, dict[str, int]]:
    """Section 2: profiles with at least ``minimum`` lower-bound minutes in EVERY part of EVERY
    arm. Returns the population (in the order of ``candidates``) and the per-arm counts."""
    candidates = pd.Index(candidates)
    ok = np.ones(len(candidates), bool)
    per_arm: dict[str, int] = {}
    for arm, t in tables.items():
        t = t.reindex(candidates).fillna(0.0)
        arm_ok = ((t["minutes_0"] >= minimum) & (t["minutes_1"] >= minimum)).to_numpy()
        per_arm[arm] = int(arm_ok.sum())
        ok &= arm_ok
    return candidates[ok], per_arm


def quantiles(x, qs=(0, 0.05, 0.25, 0.5, 0.75, 0.95, 1)) -> dict:
    x = pd.Series(np.asarray(x, float)).dropna()
    if x.empty:
        return {}
    return {str(q): float(x.quantile(q)) for q in qs}


def arm_part_descriptives(t: pd.DataFrame, ids: pd.Index, role: np.ndarray,
                          pm: pd.DataFrame, labels: np.ndarray, home: np.ndarray) -> dict:
    """Section 3 'reported for every arm': per-part minutes and matches, per-player imbalance
    (smaller part's share), home share per part, and on-ball action counts. ``t`` is the arm's
    part_table; ``role`` aligns with ``ids``. Aggregates only."""
    t = t.reindex(ids).fillna(0.0)
    out: dict = {"n": int(len(ids))}
    for part in (0, 1):
        out[f"minutes_part{part}"] = quantiles(t[f"minutes_{part}"])
        out[f"matches_part{part}"] = quantiles(t[f"matches_{part}"])
    tot_m = (t["minutes_0"] + t["minutes_1"]).replace(0, np.nan)
    tot_n = (t["matches_0"] + t["matches_1"]).replace(0, np.nan)
    out["imbalance_minutes_smaller_share"] = quantiles(np.minimum(t["minutes_0"], t["minutes_1"])
                                                       / tot_m)
    out["imbalance_matches_smaller_share"] = quantiles(np.minimum(t["matches_0"], t["matches_1"])
                                                       / tot_n)
    out["home_share"] = home_share_by_part(pm, labels, home, ids)
    out["by_role"] = {}
    for g in ROLES:
        sel = np.asarray(role) == g
        if not sel.any():
            continue
        tt = t.iloc[np.flatnonzero(sel)]
        out["by_role"][g] = {
            "n": int(sel.sum()),
            "minutes_part0_median": float(tt["minutes_0"].median()),
            "minutes_part1_median": float(tt["minutes_1"].median()),
            "matches_part0_median": float(tt["matches_0"].median()),
            "matches_part1_median": float(tt["matches_1"].median()),
            "on_ball_actions_part0_median": float(tt["act_0"].median()) if "act_0" in tt else None,
            "on_ball_actions_part1_median": float(tt["act_1"].median()) if "act_1" in tt else None}
    return out


def home_share_by_part(pm: pd.DataFrame, labels: np.ndarray, home: np.ndarray,
                       ids: pd.Index) -> dict:
    """Per-player share of rows played at home in each part, then the mean over players (the
    protocol's stop condition looks at this mean for E2)."""
    sub = pd.DataFrame({"profile_id": pm["profile_id"].to_numpy(), "lab": np.asarray(labels),
                        "home": np.asarray(home, float)})
    sub = sub[sub["lab"].isin([0, 1]) & sub["profile_id"].isin(ids)]
    per = sub.groupby(["profile_id", "lab"])["home"].mean().unstack("lab")
    return {f"part{p}": float(per[p].mean()) if p in per.columns else None for p in (0, 1)}


# ==============================================================================================
# Section 3: metadata-only match-sharing exposure
# ==============================================================================================
def _membership(pm: pd.DataFrame, labels: np.ndarray, ids: pd.Index, part: int,
                match_codes: pd.Series, n_matches: int) -> np.ndarray:
    lab = np.asarray(labels)
    sub = pm[(lab == part) & pm["profile_id"].isin(ids).to_numpy()]
    row = ids.get_indexer(sub["profile_id"])
    col = match_codes.reindex(sub["match_id"]).to_numpy()
    m = np.zeros((len(ids), n_matches), dtype=np.float32)
    m[row, col] = 1.0
    return m


def match_sharing(pm: pd.DataFrame, labels: np.ndarray, ids: pd.Index, mask: np.ndarray) -> dict:
    """Share of pool pairs (i, j in P(i); non-teammates by construction of the pool) with
    (a) a match that is in part 0 for one player and part 1 for the other (the B.2 crossing), and
    (b) meetings inside BOTH parts (a common match in part 0 for both and another in part 1 for
    both). Also the share that met at all. Metadata only: no feature, distance or list is used.

    ``mask[i, j]`` is the pool mask over ``ids`` (rows = queries, columns = candidates)."""
    ids = pd.Index(ids)
    uniq = np.unique(pm["match_id"].to_numpy())
    codes = pd.Series(np.arange(len(uniq)), index=uniq)
    L0 = _membership(pm, labels, ids, 0, codes, len(uniq))
    L1 = _membership(pm, labels, ids, 1, codes, len(uniq))
    n00, n11, n01 = L0 @ L0.T, L1 @ L1.T, L0 @ L1.T
    crossing = (n01 + n01.T) > 0
    both = (n00 > 0) & (n11 > 0)
    met = (n00 + n11 + n01 + n01.T) > 0
    pairs = int(mask.sum())
    if pairs == 0:
        raise ValueError("no pool pairs")
    return {"pool_pairs": pairs,
            "share_met": float((mask & met).sum() / pairs),
            "share_crossing_B2": float((mask & crossing).sum() / pairs),
            "share_meet_in_both_parts": float((mask & both).sum() / pairs),
            "share_crossing_among_met": float((mask & crossing).sum() / max(1, (mask & met).sum()))}


# ==============================================================================================
# Section 4: paired contrasts, leave-one-team-out per group, jackknife
# ==============================================================================================
def paired_contrast(ea: np.ndarray, eb: np.ndarray, cluster: np.ndarray, bs) -> dict:
    """Per-query paired difference ea - eb with the registered team-cluster bootstrap (one set of
    resamples shared with every other statistic). Descriptive intervals only: no p-value."""
    ea, eb = np.asarray(ea, float), np.asarray(eb, float)
    if len(ea) != len(eb):
        raise ValueError("contrast arms must cover the same queries")
    if len(ea) == 0:
        raise ValueError("empty population")
    diff = ea - eb
    boot = bs.means(diff, np.asarray(cluster, int))
    return S.interval_summary(float(diff.mean()), boot)


def paired_contrast_safe(ea, eb, cluster, bs) -> dict:
    """paired_contrast, but a stratum whose resamples can be empty gets a point estimate only."""
    try:
        return paired_contrast(ea, eb, cluster, bs)
    except ValueError as exc:
        d = np.asarray(ea, float) - np.asarray(eb, float)
        return {"estimate": float(d.mean()) if len(d) else None,
                "interval": f"not computed ({exc})"}


def loto_by_group(D0: np.ndarray, D1: np.ndarray, pools: S.PoolBuilder, team: np.ndarray,
                  teams: np.ndarray, rows: np.ndarray, k: int, group: np.ndarray,
                  ) -> tuple[list[str], np.ndarray]:
    """Full-deletion leave-one-team-out S_k: team t removed from the queries AND from every pool,
    lists re-taken from the precomputed distances, pool sizes and benchmarks recomputed (as WP8's
    ``loto_full_deletion``), in ONE pass for the overall value (column 0) and each group (role).
    NaN where a group has no query left."""
    team, group, rows = np.asarray(team), np.asarray(group), np.asarray(rows, int)
    names = [str(g) for g in sorted(pd.unique(group[rows]))]
    out = np.full((len(teams), 1 + len(names)), np.nan)
    for i, t in enumerate(teams):
        in_t = team == t
        keep = rows[~in_t[rows]]
        if len(keep) == 0:
            continue
        res = S.reproducibility(D0, D1, pools.mask(drop_candidates=in_t), k, keep)
        out[i, 0] = res.S
        g = group[keep].astype(str)
        for j, name in enumerate(names):
            sel = g == name
            if sel.any():
                out[i, 1 + j] = float(res.e[sel].mean())
    return names, out


def jackknife_of_difference(a: np.ndarray, b: np.ndarray) -> float | None:
    """Delete-one-team jackknife SE of a contrast, from the two arms' per-deletion values
    (teams where either is NaN are skipped; None if fewer than 2 remain)."""
    d = np.asarray(a, float) - np.asarray(b, float)
    d = d[~np.isnan(d)]
    return S.jackknife_se(d) if len(d) >= 2 else None


# ==============================================================================================
# Section 5: feature reliability by role, block ablation configs
# ==============================================================================================
def feature_reliability_by_role(x0: pd.DataFrame, x1: pd.DataFrame, role: pd.Series,
                                roles=ROLES, min_stratum: int | None = None) -> dict:
    """D1: Spearman correlation between the two parts of each column within each broad role.
    ``x0``/``x1`` are (profile x column) tables with the same index; ``role`` is indexed alike.
    Reuses ``validation.within_strata`` with the role as the single stratum (needs >= 20 pairs;
    NaN otherwise). Reliability of the RAW half-level values, not of the standardised vectors."""
    from fpdna.features import validation as V
    if not x0.index.equals(x1.index):
        raise ValueError("parts must be indexed alike")
    out: dict = {}
    for c in x0.columns:
        out[c] = {}
        for g in roles:
            idx = role.index[role == g]
            if len(idx) == 0:
                out[c][g] = None
                continue
            val = V.within_strata(x0.loc[idx, c], x1.loc[idx, c], role.loc[idx])
            out[c][g] = None if np.isnan(val) else float(val)
    return out


def block_drop_configs(cfg: dict) -> dict[str, dict]:
    """D2: for each block, a copy of ``cfg`` without it. The remaining block weights keep their
    proportions and are renormalised to sum to 1 (the WP6 ``make_configs`` pattern, e.g. X3)."""
    import json
    out = {}
    for b in cfg["blocks"]:
        c = json.loads(json.dumps(cfg))
        del c["blocks"][b]
        rest = {k: float(v) for k, v in cfg["weights"].items() if k != b}
        tot = sum(rest.values())
        if len(rest) == 0 or tot <= 0:
            raise ValueError("cannot drop the only block")
        c["weights"] = {k: v / tot for k, v in rest.items()}
        out[f"drop_{b}"] = c
    return out


# ==============================================================================================
# Sections 6 and 9: overlap summaries, usability floor, bands
# ==============================================================================================
def overlap_summary(c: np.ndarray, m: np.ndarray, k: int) -> dict:
    """Mean shared neighbours, share with >= 1 and >= 3 shared, lambda_k (registered tie
    convention: c may be fractional)."""
    c = np.asarray(c, float)
    if len(c) == 0:
        return {"n": 0}
    return {"n": int(len(c)), "mean_c": float(c.mean()), "share_c_ge_1": S.share_at_least(c, 1),
            "share_c_ge_3": S.share_at_least(c, 3), "lambda_k": S.lambda_k(c, m, k)}


def usability_floor(c10: np.ndarray, role: np.ndarray, cluster: np.ndarray, bs,
                    min_shared: float = 3.0, floor_share: float = 0.20, roles_required: int = 2,
                    roles=ROLES) -> dict:
    """Section 9 (approved X = 20%): under E3 at k = 10, a broad role meets the exploratory floor if
    at least ``floor_share`` of its eligible queries have weighted overlap c10 >= ``min_shared``.
    Every role is reported, passing or not. The point share decides (the interval is information
    only). Operational trigger: at least ``roles_required`` of the three roles."""
    c10, role = np.asarray(c10, float), np.asarray(role)
    out: dict = {"roles": {}}
    meets = 0
    for g in roles:
        sel = role == g
        n = int(sel.sum())
        if n == 0:
            out["roles"][g] = {"eligible": 0, "meeting": 0, "share": None, "meets_floor": False,
                               "status": "no eligible queries"}
            continue
        hit = (c10[sel] >= min_shared - S.TOL).astype(float)
        share = float(hit.mean())
        ok = share >= floor_share - S.TOL
        meets += int(ok)
        try:
            ci = S.interval_summary(share, bs.means(hit, np.asarray(cluster, int)[sel]))
            ci = {"ci95": ci["ci95"], "bootstrap_se": ci["bootstrap_se"]}
        except ValueError as exc:
            ci = {"interval": f"not computed ({exc})"}
        out["roles"][g] = {"eligible": n, "meeting": int(hit.sum()), "share": share,
                           "meets_floor": bool(ok), **ci}
    out["roles_meeting_floor"] = meets
    out["trigger_two_of_three"] = bool(meets >= roles_required)
    out["status"] = ("exploratory practical-usability convention: not a confirmatory threshold, "
                     "not validation, not a condition of success; results of roles that fail are "
                     "reported")
    return out


def stability_band(c10: np.ndarray, cuts=(1.0, 3.0)) -> np.ndarray:
    """Per-query stability band from c10 under E3: low (< 1), moderate (1 to < 3), stable (>= 3)."""
    c = np.asarray(c10, float)
    return np.where(c >= cuts[1] - S.TOL, "stable",
                    np.where(c >= cuts[0] - S.TOL, "moderate", "low"))


def exposure_band(min_part_minutes: np.ndarray) -> np.ndarray:
    """Per-query exposure band: tertile of the smaller part's minutes over the population
    (low / mid / high; ties by position, deterministic)."""
    x = np.asarray(min_part_minutes, float)
    rk = pd.Series(x).rank(method="first").to_numpy()
    third = np.minimum(2, ((rk - 1) * 3 / max(1, len(x))).astype(int))
    return np.array(["low", "mid", "high"])[third]


def band_crosstab(stab: np.ndarray, expo: np.ndarray, role: np.ndarray) -> dict:
    """Counts of queries by role x stability band x exposure band (aggregate, no identifiers)."""
    df = pd.DataFrame({"role": np.asarray(role), "stability": stab, "exposure": expo})
    out: dict = {"all": {f"{s}|{e}": int(v) for (s, e), v in
                         df.groupby(["stability", "exposure"]).size().items()}}
    for g in ROLES:
        sub = df[df["role"] == g]
        out[g] = {f"{s}|{e}": int(v) for (s, e), v in
                  sub.groupby(["stability", "exposure"]).size().items()}
    return out


def consensus_sizes(res: S.Reproducibility) -> dict:
    """Section 6 consensus shortlist: candidates in the top-k of BOTH parts. Two counts per query:
    ``weighted`` = c_k (registered tie convention; fractional at boundary ties) and ``any`` = the
    number of candidates with positive weight in both lists (boundary ties count whole)."""
    rows = res.rows
    w0, w1 = res.w0[rows], res.w1[rows]
    return {"weighted": res.c.copy(), "any": ((w0 > 0) & (w1 > 0)).sum(axis=1).astype(float)}


def size_distribution(x: np.ndarray) -> dict:
    x = np.asarray(x, float)
    if len(x) == 0:
        return {"n": 0}
    return {"n": int(len(x)), "mean": float(x.mean()), "quantiles": quantiles(x),
            "share_ge_3": S.share_at_least(x, 3)}


def hypergeometric_share(m: np.ndarray, k: int, x: int) -> float:
    """Expected share of queries with overlap >= x between two independent random k-lists (the
    random-list reference for the usability floor)."""
    return float(np.mean([S.hypergeom_sf(int(v), k, x) for v in np.asarray(m)]))
