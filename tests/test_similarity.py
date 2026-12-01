"""Synthetic tests for the Phase 3 Tier 1 similarity module and runner (no dataset needed).

Every expected value below is either computed by hand in the comment or follows from an exact
identity. Nothing here reads Wyscout data.
"""

import importlib
import itertools
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from fpdna.paths import PROJECT_ROOT
from fpdna.retrieval import core as C
from fpdna.retrieval import inference as I  # noqa: E741
from fpdna.retrieval import similarity as S

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
W6 = importlib.import_module("run_wp6")
R8 = importlib.import_module("run_wp8")
from test_retrieval import synthetic_population  # noqa: E402

K = 5


# ----------------------------------------------------------------------------------------------
# Hand-built helpers
# ----------------------------------------------------------------------------------------------
def tiny_population():
    """8 profiles. Person p0 has two profiles (0 at team 1, 6 at team 3)."""
    role = np.array(list("AAAABBAA"))
    team = np.array([1, 1, 2, 3, 1, 2, 3, 4])
    player = np.array(["p0", "p1", "p2", "p3", "p4", "p5", "p0", "p7"])
    minutes = np.array([500., 800, 800, 800, 800, 800, 900, 800])
    return role, team, player, minutes


def as_set(mask_row):
    return set(np.flatnonzero(mask_row).tolist())


# ==============================================================================================
# C. Candidate pools and masking
# ==============================================================================================
def test_pool_construction_by_hand():
    role, team, player, minutes = tiny_population()
    pb = S.PoolBuilder(S.same_class(role), S.base_exclusion(player, team),
                       np.ones(8, bool))
    m = pb.mask()
    # query 0 (role A, team 1, p0): A-profiles 1,2,3,6,7; 1 is a teammate, 6 is the same person
    assert as_set(m[0]) == {2, 3, 7}
    # query 6 (role A, team 3, p0): 0 same person, 3 teammate
    assert as_set(m[6]) == {1, 2, 7}
    # query 4 (role B, team 1): the only other B profile is 5 (team 2)
    assert as_set(m[4]) == {5}


def test_self_same_person_teammates_never_in_pool_even_after_deletion():
    role, team, player, minutes = tiny_population()
    cand = S.candidate_flags(player, minutes)
    pb = S.PoolBuilder(S.same_class(role), S.base_exclusion(player, team), cand)
    rng = np.random.default_rng(0)
    for _ in range(50):
        drop = rng.random(8) < 0.4
        m = pb.mask(drop_candidates=drop)
        assert not np.diag(m).any()
        assert not (m & (player[:, None] == player[None, :])).any()
        assert not (m & (team[:, None] == team[None, :])).any()
        assert not (m & drop[None, :]).any()
        assert not (m & ~cand[None, :]).any()


def test_duplicate_person_one_candidate_profile_both_remain_queries():
    role, team, player, minutes = tiny_population()
    cand = S.candidate_flags(player, minutes)
    assert cand.tolist() == [False, True, True, True, True, True, True, True]   # 6 has more minutes
    full = S.PoolBuilder(S.same_class(role), S.base_exclusion(player, team), np.ones(8, bool))
    dedup = S.PoolBuilder(S.same_class(role), S.base_exclusion(player, team), cand)
    # query 2 (A, team 2): without dedup both profiles of p0 are candidates
    assert as_set(full.mask()[2]) == {0, 1, 3, 6, 7}
    assert as_set(dedup.mask()[2]) == {1, 3, 6, 7}
    # both profiles of p0 are still queries with non-empty pools
    assert dedup.mask()[0].any() and dedup.mask()[6].any()


def test_candidate_flags_tie_goes_to_lower_position():
    flags = S.candidate_flags(np.array(["a", "a", "b"]), np.array([500., 500., 100.]))
    assert flags.tolist() == [True, False, True]


def test_check_pools_stop_conditions():
    m = np.ones((4, 4), bool)
    np.fill_diagonal(m, False)                       # pools of size 3
    with pytest.raises(ValueError, match="pool below"):
        S.check_pools(m, np.arange(4), k=2, minimum_pool=20)
    with pytest.raises(ValueError, match="pool below"):
        S.check_pools(m, np.arange(4), k=5, minimum_pool=1)
    with pytest.raises(ValueError, match="fewer than 100 queries"):
        S.check_pools(m, np.arange(4), k=2, minimum_pool=2, min_queries_per_group={"DF": (99, 100)})
    assert S.check_pools(m, np.arange(4), k=2, minimum_pool=2)["min"] == 3


# ==============================================================================================
# B.3 Tie-weighted top-k
# ==============================================================================================
def row_case(d, k, masked=()):
    n = len(d)
    D = np.zeros((n, n))
    D[0] = d
    mask = np.zeros((n, n), bool)
    mask[0] = True
    for j in masked:
        mask[0, j] = False
    return D, mask


def test_weights_with_boundary_tie_by_hand():
    # pool distances 2,1,2,2,5 (index 0 masked), k = 2: delta = 2, r = 1, t = 3 -> 1/3 each
    D, mask = row_case([9, 2, 1, 2, 2, 5], 2, masked=[0])
    W, m = S.tie_weights(D, mask, 2, rows=np.array([0]))
    assert m[0] == 5
    np.testing.assert_allclose(W[0], [0, 1 / 3, 1, 1 / 3, 1 / 3, 0])
    assert W[0].sum() == pytest.approx(2.0)


def test_weights_no_tie_is_plain_top_k():
    D, mask = row_case([0, 3, 1, 4, 2, 5], 3, masked=[0])
    W, _ = S.tie_weights(D, mask, 3, rows=np.array([0]))
    assert W[0].tolist() == [0, 0, 1, 0, 1, 0] or W[0].tolist() == [0, 1, 1, 0, 1, 0]
    assert set(np.flatnonzero(W[0])) == {1, 2, 4}


def test_weights_all_tied_equal_k_over_m():
    D, mask = row_case([0, 7, 7, 7, 7, 7], 2, masked=[0])
    W, _ = S.tie_weights(D, mask, 2, rows=np.array([0]))
    np.testing.assert_allclose(W[0], [0, .4, .4, .4, .4, .4])


def test_tie_exactly_k_members_fill_the_list_without_fraction():
    # delta tie of size 1 at the boundary: weights are 1 and no fraction appears
    D, mask = row_case([0, 1, 2, 3, 4, 5], 3, masked=[0])
    W, _ = S.tie_weights(D, mask, 3, rows=np.array([0]))
    assert set(W[0]) == {0.0, 1.0}


def test_weights_sum_to_k_with_heavy_ties():
    rng = np.random.default_rng(3)
    for k in (1, 5, 10):
        D = rng.integers(0, 4, size=(60, 60)).astype(float)        # many exact ties
        mask = rng.random((60, 60)) < 0.6
        np.fill_diagonal(mask, False)
        ok = np.flatnonzero(mask.sum(1) >= k)
        W, m = S.tie_weights(D, mask, k, rows=ok)
        np.testing.assert_allclose(W[ok].sum(1), k)
        assert ((W >= 0) & (W <= 1)).all()
        assert (W[~mask] == 0).all()


def test_tie_weights_errors_on_small_pool_and_nonfinite():
    D, mask = row_case([0, 1, 2, 3], 5, masked=[0])
    with pytest.raises(ValueError, match="fewer than k"):
        S.tie_weights(D, mask, 5, rows=np.array([0]))
    D, mask = row_case([0, 1, np.nan, 3, 4, 5, 6], 2, masked=[0])
    with pytest.raises(ValueError, match="non-finite"):
        S.tie_weights(D, mask, 2, rows=np.array([0]))


def test_overlap_and_excess_by_hand():
    # half 0 as in the boundary test; half 1 distances 1..5 -> list {1, 2}
    D0, mask = row_case([0, 2, 1, 2, 2, 5], 2, masked=[0])
    D1, _ = row_case([0, 1, 2, 3, 4, 5], 2, masked=[0])
    res = S.reproducibility(D0, D1, mask, k=2, rows=np.array([0]))
    # c = 1/3 * 1 + 1 * 1 = 4/3 ; E0 = 4/5 ; e = 4/3 - 4/5
    assert res.c[0] == pytest.approx(4 / 3)
    assert res.e0[0] == pytest.approx(0.8)
    assert pytest.approx(res.S) == (4 / 3 - 0.8)


def test_identical_halves_give_c_equal_k_without_ties():
    rng = np.random.default_rng(1)
    D = rng.random((30, 30))
    mask = np.ones((30, 30), bool)
    np.fill_diagonal(mask, False)
    res = S.reproducibility(D, D, mask, k=5)
    np.testing.assert_allclose(res.c, 5.0)
    np.testing.assert_allclose(res.e, 5 - 25 / 29)


def test_expected_overlap_under_random_tie_breaks_is_k_squared_over_m_exact_enumeration():
    # m = 6, k = 2, heavy ties; all 720 relabellings of one list against a fixed other list
    d0 = np.array([1., 2, 2, 3, 3, 3])
    d1 = np.array([1., 1, 2, 2, 2, 3])
    mask = np.ones((1, 6), bool)
    w1, _ = S.tie_weights(d1[None, :], mask, 2)
    w0, _ = S.tie_weights(d0[None, :], mask, 2)
    np.testing.assert_allclose([w0.sum(), w1.sum()], [2, 2])
    vals = [float((w0[0][list(p)] * w1[0]).sum()) for p in itertools.permutations(range(6))]
    assert np.mean(vals) == pytest.approx(4 / 6)                    # k^2 / m = 2/3 exactly


def test_expected_overlap_monte_carlo_heavy_ties():
    rng = np.random.default_rng(11)
    m, k = 50, 5
    mask = np.ones((1, m), bool)
    tot = []
    for _ in range(4000):
        w0, _ = S.tie_weights(rng.integers(0, 4, (1, m)).astype(float), mask, k)
        w1, _ = S.tie_weights(rng.integers(0, 4, (1, m)).astype(float), mask, k)
        tot.append(float((w0 * w1).sum()))
    assert np.mean(tot) == pytest.approx(k * k / m, abs=0.03)       # 0.5 +- Monte Carlo error


def test_random_list_benchmark_and_hypergeometric_arithmetic():
    assert S.random_list_benchmark(np.array([265]), 5)[0] == pytest.approx(25 / 265)   # 0.0943
    # protocol appendix: m = 265: P(>=1) 0.092, P(>=2) 0.003 ; m = 87: 0.262, 0.025
    assert S.hypergeom_sf(265, 5, 1) == pytest.approx(0.092, abs=5e-4)
    assert S.hypergeom_sf(265, 5, 2) == pytest.approx(0.003, abs=5e-4)
    assert S.hypergeom_sf(87, 5, 1) == pytest.approx(0.262, abs=5e-4)
    assert S.hypergeom_sf(87, 5, 2) == pytest.approx(0.025, abs=5e-4)
    assert S.hypergeom_sf(10, 5, 0) == pytest.approx(1.0)


def test_uniform_random_lists_give_s5_near_zero():
    rng = np.random.default_rng(5)
    n, m_pool = 400, 100
    mask = np.zeros((n, n), bool)
    for i in range(n):
        mask[i, rng.choice(np.delete(np.arange(n), i), m_pool, replace=False)] = True
    D0, D1 = rng.random((n, n)), rng.random((n, n))
    res = S.reproducibility(D0, D1, mask, k=5)
    assert abs(res.S) < 0.08                                      # sd of the mean about 0.01


def test_planted_neighbourhoods_are_recovered():
    rng = np.random.default_rng(2)
    n, p = 120, 6
    x = rng.normal(size=(n, p)) * 3
    z0, z1 = x + rng.normal(size=x.shape) * 0.2, x + rng.normal(size=x.shape) * 0.2
    w = np.ones(p) / p
    D0, D1 = C.distances(z0, z0, w), C.distances(z1, z1, w)
    mask = np.ones((n, n), bool)
    np.fill_diagonal(mask, False)
    res = S.reproducibility(D0, D1, mask, k=5)
    assert res.S > 3.0                                            # most of the 5 recur


def test_descriptives_shares_and_lambda():
    rng = np.random.default_rng(4)
    D = rng.random((40, 40))
    mask = np.ones((40, 40), bool)
    np.fill_diagonal(mask, False)
    d = S.overlap_descriptives(S.reproducibility(D, D, mask, k=5))
    assert d["share_c_ge_1"] == 1.0 and d["share_c_ge_2"] == 1.0
    assert d["lambda_k"] == pytest.approx(1.0)                    # (1 - E)/(1 - E)
    assert d["mean_random_list_count"] == pytest.approx(25 / 39)
    assert 0 < d["hypergeometric_share_ge_1"] < 1


def test_share_at_least_counts_fractional_values_with_tolerance():
    c = np.array([0.999999999999, 2 / 3 + 1 / 3, 0.5])
    assert S.share_at_least(c, 1) == pytest.approx(2 / 3)


# ==============================================================================================
# G. Bootstrap and decision rule
# ==============================================================================================
def test_team_bootstrap_hand_computed_toy():
    e = np.array([1., 3, 5, 7])
    cluster = np.array([0, 0, 1, 1])
    bs = I.ClusterBootstrap(np.array([[1, 1], [2, 0], [0, 2]]))
    # cluster sums 4 and 12, sizes 2 and 2: (4+12)/4, 8/4, 24/4
    np.testing.assert_allclose(S.team_bootstrap_means(bs, e, cluster), [4, 2, 6])


def test_team_bootstrap_unequal_cluster_sizes():
    e = np.array([1., 1, 1, 10.])
    cluster = np.array([0, 0, 0, 1])
    bs = I.ClusterBootstrap(np.array([[1, 1], [0, 3]]))
    np.testing.assert_allclose(S.team_bootstrap_means(bs, e, cluster), [13 / 4, 10.0])


def vec(lo, hi, b=2000):
    """Bootstrap vector whose 5th percentile is lo and 97.5th percentile is hi (linear ramp)."""
    return np.linspace(lo, hi, b)


def test_decision_supported_below_inconclusive():
    sup = S.decide(np.full(2000, 1.5))
    assert sup["verdict"] == "supported" and sup["chance_check"] is None
    below = S.decide(np.full(2000, 0.4))
    assert below["verdict"] == "below_practical_threshold"
    assert below["chance_check"] == "above_random_list_benchmark_but_below_practical_threshold"
    inc = S.decide(np.concatenate([np.full(1000, 0.6), np.full(1000, 1.4)]))
    assert inc["verdict"] == "inconclusive"


def test_decision_boundaries_are_strict():
    # L exactly 1.0 is not supported; U exactly 1.0 is not below
    assert S.decide(np.full(100, 1.0))["verdict"] == "inconclusive"
    assert S.decide(np.full(100, 1.0 + 1e-9))["verdict"] == "supported"
    assert S.decide(np.full(100, 1.0 - 1e-9))["verdict"] == "below_practical_threshold"


def test_decision_mutually_exclusive_exhaustive_random_vectors():
    rng = np.random.default_rng(9)
    seen = set()
    for _ in range(300):
        b = rng.normal(rng.uniform(-1, 3), rng.uniform(0.01, 1.0), 400)
        d = S.decide(b)
        seen.add(d["verdict"])
        assert d["L_5th_percentile"] <= d["U_97_5th_percentile"]
        assert not (d["L_5th_percentile"] > 1.0 and d["U_97_5th_percentile"] < 1.0)
        assert d["verdict"] in {"supported", "below_practical_threshold", "inconclusive"}
        assert d["ci90"][0] == d["L_5th_percentile"]
    assert seen == {"supported", "below_practical_threshold", "inconclusive"}


def test_chance_check_not_distinguishable_from_random():
    d = S.decide(np.concatenate([np.full(1000, -0.3), np.full(1000, 0.3)]))
    assert d["verdict"] == "below_practical_threshold"
    assert d["chance_check"] == "not_distinguishable_from_random_list_benchmark"


def test_tail_proportions_and_percentiles_match_numpy():
    b = np.linspace(0, 2, 2001)
    d = S.decide(b)
    assert d["L_5th_percentile"] == pytest.approx(np.percentile(b, 5))
    assert d["bootstrap_tail_proportion_le_threshold"] == pytest.approx((b <= 1).sum() / 2001)
    assert d["bootstrap_tail_proportion_le_0"] == pytest.approx(1 / 2001)
    assert "not calibrated p-values" in d["tail_proportions_note"]
    assert d["ci90"][0] >= d["ci95"][0] and d["ci90"][1] <= d["ci95"][1]


def test_reporting_ladder_boundaries():
    assert [S.reporting_ladder(x) for x in (-1, 0.49, 0.5, 0.99, 1.0, 1.99, 2.0, 5)] == [
        "negligible", "negligible", "weak", "weak", "moderate", "moderate", "strong", "strong"]


# ==============================================================================================
# H.3 Hubness, H.4 alignment, H.2 leave-one-team-out
# ==============================================================================================
def hub_example():
    n = 8
    D = np.tile(np.arange(n, dtype=float), (n, 1))                # candidate j at distance j
    mask = np.ones((n, n), bool)
    np.fill_diagonal(mask, False)
    return D, mask


def test_hub_frequency_and_concentration_by_hand():
    D, mask = hub_example()
    res = S.reproducibility(D, D, mask, k=2)
    h = S.hubness(res, mask, top_share=0.05, flag_at=0.25)
    # rows 1..7 list {0, 1}; row 0 lists {1, 2}; row 1 lists {0, 2}: N = [7, 7, 2, 0, ...]
    n_h = res.w0.sum(axis=0)
    np.testing.assert_allclose(n_h, [7, 7, 2, 0, 0, 0, 0, 0])
    q = h["half0"]
    assert q["k_occurrence_max"] == 7 and q["never_listed"] == 5
    assert q["top_n"] == 1 and q["list_slot_share_held_by_top"] == pytest.approx(7 / 16)
    assert q["flag_ge_25pct"] is True
    assert h["spearman_N0_N1"] == pytest.approx(1.0)
    # w0 = w1, so contributions per candidate are 7, 7, 2
    assert h["share_of_overlap_from_top_hubs"] == pytest.approx(7 / 16)
    assert q["ratio_to_uniform_max"] == pytest.approx(3.5)                # U = 7 * 2/7 = 2
    assert list(h["_hub_positions_private"]) == [0]


def test_hub_removed_rerun_uses_own_benchmark():
    D, mask = hub_example()
    res = S.reproducibility(D, D, mask, k=2)
    rr = S.hub_removed(D, D, mask, np.array([0]), 2, res.rows)
    assert rr.m[1:].min() == 6 and rr.m[0] == 7          # column 0 gone: pools shrink by one
    np.testing.assert_allclose(rr.e0[1:], 4 / 6)


def test_alignment_equals_reproducibility_when_context_lists_copy_primary():
    rng = np.random.default_rng(6)
    D0, D1 = rng.random((30, 30)), rng.random((30, 30))
    mask = np.ones((30, 30), bool)
    np.fill_diagonal(mask, False)
    res = S.reproducibility(D0, D1, mask, 5)
    vals = S.alignment_values(res, res.w0, res.w1)
    # context lists identical to the primary lists: the cross terms are c(w0, w1) and c(w1, w0),
    # both equal to the primary overlap, so AG and S_Z both equal the primary excess
    np.testing.assert_allclose(vals["AG"], res.e)
    np.testing.assert_allclose(vals["S_Z"], res.e)


def test_alignment_summary_reports_rho_only_when_s5_lower_bound_positive():
    n = 40
    cluster = np.repeat(np.arange(8), 5)
    bs = I.ClusterBootstrap(I.cluster_counts(8, 300, 1))
    res = SimpleNamespace(rows=np.arange(n), e=np.full(n, 2.0), S=2.0)
    vals = {"AG": np.full(n, 1.0), "S_Z": np.full(n, 0.5)}
    out = S.alignment_summary(vals, res, bs, cluster)
    assert out["rho_Z"]["estimate"] == pytest.approx(0.5)
    res0 = SimpleNamespace(rows=np.arange(n), e=np.zeros(n), S=0.0)
    out0 = S.alignment_summary(vals, res0, bs, cluster)
    assert out0["rho_Z"] is None and "not reported" in out0["rho_Z_note"]


def test_context_comparator_ties_split_weights():
    """Z_team: same-team candidates have identical vectors, so they tie and share weight."""
    z = np.array([[0., 0], [0.1, 0], [5, 5], [5, 5], [5, 5], [9, 9]])
    team = np.array([0, 0, 1, 1, 1, 2])
    zt = R8.R7.team_only_vectors(z, team)
    D = C.distances(zt, zt, np.ones(2))
    mask = np.ones((6, 6), bool)
    mask &= team[:, None] != team[None, :]                           # teammates excluded
    W, _ = S.tie_weights(D, mask, 2, rows=np.array([0]))
    # candidates 2,3,4 (team 1) tie at the same distance; k = 2, r = 0, t = 3 -> 2/3 each
    np.testing.assert_allclose(W[0], [0, 0, 2 / 3, 2 / 3, 2 / 3, 0])


def test_loto_full_deletion_matches_manual_and_keeps_exclusions():
    rng = np.random.default_rng(8)
    n = 24
    team = np.repeat(np.arange(6), 4)
    player = np.array([f"p{i}" for i in range(n)])
    player[5] = "p0"                                                  # a person in two teams
    minutes = rng.uniform(500, 900, n)
    D0, D1 = rng.random((n, n)), rng.random((n, n))
    pb = S.PoolBuilder(np.ones((n, n), bool), S.base_exclusion(player, team),
                       S.candidate_flags(player, minutes))
    rows = np.arange(n)
    teams = np.arange(6)
    got = S.loto_full_deletion(D0, D1, pb, team, teams, rows, 3)
    cand = S.candidate_flags(player, minutes)
    for t in teams:
        keep_q = np.flatnonzero(team != t)
        man = np.zeros((n, n), bool)
        for i in keep_q:
            for j in range(n):
                man[i, j] = (j != i and cand[j] and player[j] != player[i]
                             and team[j] != team[i] and team[j] != t)
        res = S.reproducibility(D0, D1, man, 3, keep_q)
        assert got[t] == pytest.approx(res.S)


def test_loto_query_side_and_jackknife_toy():
    e = np.array([1., 2, 3, 4, 5, 6])
    team = np.array([0, 0, 1, 1, 2, 2])
    qs = S.loto_query_side(e, team, np.array([0, 1, 2]))
    np.testing.assert_allclose(qs, [4.5, 3.5, 2.5])
    # jackknife se of [1,2,3]: sqrt(2/3 * 2) = 1.1547
    assert S.jackknife_se(np.array([1., 2, 3])) == pytest.approx(np.sqrt(4 / 3))
    summ = S.loto_summary(np.array([4.5, 3.5, 2.5]), ["A", "B", "C"], 3.5, bootstrap_se=0.5)
    assert summ["largest_change_team"] in {"A", "C"} and summ["largest_change"] in (1.0, -1.0)
    assert summ["jackknife_to_bootstrap_se_ratio"] == pytest.approx(1.1547 / 0.5, rel=1e-3)
    assert "candidate-side dependence" in summ["note"]
    assert "note" not in S.loto_summary(np.array([4.5, 3.5, 2.5]), ["A", "B", "C"], 3.5, 5.0)


# ==============================================================================================
# H.5 / H.6 Composition and block decomposition
# ==============================================================================================
def test_class_concordance_by_hand():
    D, mask = hub_example()
    res = S.reproducibility(D, D, mask, k=2)
    labels = np.array(list("aabbaabb"))
    cc = S.class_concordance(res, mask, labels)
    # row 2 (label b) lists {0, 1} (both 'a'): observed 0; pool b-candidates: 3,6,7 -> 3/7
    assert cc["half0"][2] == 0.0 and cc["base_rate"][2] == pytest.approx(3 / 7)
    # row 0 (label a) lists {1, 2}: 1 is 'a', 2 is 'b' -> 1/2 ; base: a-candidates 1,4,5 -> 3/7
    assert cc["half0"][0] == pytest.approx(0.5)


PRIMARY_FIDS = [f for cols in W6.CFG["blocks"].values() for f in cols]


def test_e3_groups_cover_all_23_columns_once():
    assert len(PRIMARY_FIDS) == 23
    groups = [S.feature_group(f) for f in PRIMARY_FIDS]
    counts = pd.Series(groups).value_counts().to_dict()
    assert counts == {"deployment": 9, "team_context_sensitive": 5, "mainly_style": 5, "mixed": 4}
    with pytest.raises(KeyError):
        S.feature_group("A4")


def test_block_decomposition_sums_to_squared_distance():
    rng = np.random.default_rng(12)
    cfg = W6.make_configs()["primary"]
    blocks = [b for b, cols in cfg["blocks"].items() for _ in cols]
    w = C.block_column_weights(blocks, cfg["weights"])
    z = rng.normal(size=(7, 23))
    D = C.distances(z, z, w)
    for i, j in [(0, 1), (3, 6), (2, 5)]:
        contrib = S.column_contributions(z[i], z[j], w)
        by_block = S.decompose(contrib, blocks)
        by_group = S.decompose(contrib, [S.feature_group(f) for f in PRIMARY_FIDS])
        assert sum(by_block.values()) == pytest.approx(D[i, j] ** 2)
        assert sum(by_group.values()) == pytest.approx(D[i, j] ** 2)
        assert set(by_block) == set(cfg["blocks"])


def test_neighbour_contrast_matches_brute_force():
    rng = np.random.default_rng(13)
    n, p, k = 12, 4, 2
    z = rng.normal(size=(n, p))
    w = np.array([.1, .2, .3, .4])
    D = C.distances(z, z, w)
    mask = np.ones((n, n), bool)
    np.fill_diagonal(mask, False)
    W, _ = S.tie_weights(D, mask, k)
    rows = np.arange(n)
    labels = ["x", "x", "y", "y"]
    out = S.neighbour_contrast(z, w, W, mask, rows, k, labels)
    near = np.zeros(p)
    pool = np.zeros(p)
    for i in range(n):
        for j in range(n):
            c = w * (z[i] - z[j]) ** 2
            near += W[i, j] * c / k / n
            pool += mask[i, j] * c / mask[i].sum() / n
    assert out["mean_d2_neighbour"] == pytest.approx(near.sum())
    assert out["mean_d2_random_pool_pair"] == pytest.approx(pool.sum())
    assert out["by_label"]["x"]["neighbour_share_of_d2"] == pytest.approx(near[:2].sum()
                                                                         / near.sum())
    assert out["by_label"]["y"]["neighbour_to_random_pair_ratio"] == pytest.approx(
        near[2:].sum() / pool[2:].sum())
    assert out["mean_d2_neighbour"] < out["mean_d2_random_pool_pair"]


def test_column_contrast_small_where_neighbour_is_close():
    z = np.array([[0., 0.], [0.0, 5.0], [3.0, 0.1], [-3.0, -4.0]])
    ratio = S.column_contrast(z, np.ones(2), 0, 2, np.array([1, 2, 3]))
    assert ratio[1] < ratio[0] or ratio[1] < 1       # second column nearly equal, first is not


def test_rank_in_pool_with_ties_and_absent():
    D = np.array([[0., 1, 2, 2, 3]])
    mask = np.array([[False, True, True, True, True]])
    assert S.rank_in_pool(D, mask, 0, 1) == 1
    assert S.rank_in_pool(D, mask, 0, 2) == 2.5 and S.rank_in_pool(D, mask, 0, 3) == 2.5
    assert np.isnan(S.rank_in_pool(D, mask, 0, 0))


# ==============================================================================================
# Case files, determinism, controls, resources
# ==============================================================================================
def test_seeded_case_queries_rule_and_determinism():
    role = np.array(["DF"] * 40 + ["MD"] * 50 + ["FW"] * 30)
    c = np.round(np.random.default_rng(0).random(120) * 3, 1)           # many ties
    a = S.seeded_case_queries(role, c, 20261400)
    b = S.seeded_case_queries(role, c, 20261400)
    assert a == b
    seeded = np.array(a["seeded"])
    assert [(role[seeded] == g).sum() for g in ("DF", "FW", "MD")] == [20, 20, 20]
    assert len(set(a["seeded"])) == 60
    top = a["highest_c"]
    assert c[top].tolist() == sorted(c, reverse=True)[:10]
    assert c[a["lowest_c"]].tolist() == sorted(c)[:10]
    # tie rule: among equal c, the lower position comes first
    assert all(c[top[i]] != c[top[i + 1]] or top[i] < top[i + 1] for i in range(9))
    assert S.seeded_case_queries(role, c, 1)["seeded"] != a["seeded"]


def test_permute_rows_within_groups_preserves_marginals():
    x = np.arange(20, dtype=float).reshape(10, 2)
    g = np.array(list("aaaaabbbbb"))
    out = S.permute_rows_within(x, g, np.random.default_rng(0))
    assert sorted(out[:5, 0]) == sorted(x[:5, 0]) and sorted(out[5:, 0]) == sorted(x[5:, 0])
    assert not np.array_equal(out, x)


def test_fixed_seed_reproduces_everything():
    def run():
        rng = np.random.default_rng(21)
        D0, D1 = rng.random((60, 60)), rng.random((60, 60))
        mk = np.ones((60, 60), bool)
        np.fill_diagonal(mk, False)
        res = S.reproducibility(D0, D1, mk, 5)
        bs = I.ClusterBootstrap(I.cluster_counts(12, 500, 20261121))
        return S.confirmatory_result(res, bs, np.repeat(np.arange(12), 5))
    a, b = run(), run()
    assert R8.clean(a) == R8.clean(b)


def test_memory_safeguards():
    est = S.estimate_peak_mb(1375, 23)
    assert 100 < est < 1200                           # the real population fits the ceiling
    assert S.check_memory_budget(1375, 23, 4000) == pytest.approx(est)
    with pytest.raises(MemoryError):
        S.check_memory_budget(1375, 23, 50)
    assert S.estimate_peak_mb(2750, 23) > 2.5 * est   # quadratic growth is visible


# ==============================================================================================
# Runner blocks on a synthetic population (within-half features, pools, controls, end to end)
# ==============================================================================================
def fake_context(n_teams=14, signal=5.0, seed=7):
    H, ids, attrs = synthetic_population(n_teams=n_teams, per_team=6, signal=signal, seed=seed)
    H = H.copy()
    H["minutes_lo"] = H["minutes_mid"] * 0.9
    teams = pd.Index(sorted(attrs["team"].unique()))
    cluster = attrs["team"].map(pd.Series(np.arange(len(teams)), index=teams))
    prof = pd.DataFrame({"minutes_mid__regulation": attrs["team"].to_numpy() * 0.0 + 700.0
                         + np.arange(len(attrs))}, index=attrs.index)
    ctx = SimpleNamespace(
        attrs=attrs, prof=prof, cluster=cluster, H=H, configs=W6.make_configs(),
        bs=I.ClusterBootstrap(I.cluster_counts(len(teams), 200, 20261121)),
        width=pd.Series("central", index=attrs.index))
    tert = pd.Series(np.tile([0, 1, 2], len(ids) // 3 + 1)[:len(ids)], index=ids)
    return ctx, Scenario_from(ctx, ids, tert)


def Scenario_from(ctx, ids, tert):
    return R8.Scenario(ctx, ctx.H, ids, tert)


def test_scenario_uses_each_half_only_for_that_half():
    ctx, sc = fake_context()
    base0 = sc.emb("primary")[0]["D"].copy()
    base1 = sc.emb("primary")[1]["D"].copy()
    H2 = ctx.H.copy()
    cols = [c for c in H2.columns if c not in W6.KEEP]
    idx1 = H2.index.get_level_values("half") == 1
    rng = np.random.default_rng(0)                                      # rank scores ignore
    H2.loc[idx1, cols] = rng.permutation(H2.loc[idx1, cols].to_numpy())   # affine maps; permute
    sc2 = R8.Scenario(ctx, H2, sc.ids, pd.Series(sc.tert, index=sc.ids))
    np.testing.assert_array_equal(sc2.emb("primary")[0]["D"], base0)      # half 0 unchanged
    assert not np.allclose(sc2.emb("primary")[1]["D"], base1)


def test_both_lists_use_identical_candidate_pool_and_ids():
    ctx, sc = fake_context()
    res, mask = sc.reproducibility("primary", "G_rw", 5)
    # lists only ever place weight on pool members, in both halves
    assert (res.w0[~mask] == 0).all() and (res.w1[~mask] == 0).all()
    np.testing.assert_allclose(res.w0[res.rows].sum(1), 5)
    np.testing.assert_allclose(res.w1[res.rows].sum(1), 5)
    # the duplicate person's two profiles never see each other; one is a candidate only
    assert not mask[0, 6] and not mask[6, 0]
    assert sc.cand[0] != sc.cand[6]


def test_strong_planted_identity_gives_supported_and_noise_gives_below_threshold():
    ctx, sc = fake_context(signal=5.0)
    res, _ = sc.reproducibility("primary", "G_rw", 5)
    top = S.confirmatory_result(res, ctx.bs, sc.cluster)
    assert top["verdict"] == "supported" and top["ladder"] == "strong"
    ctx0, sc0 = fake_context(signal=0.0)
    res0, _ = sc0.reproducibility("primary", "G_rw", 5)
    r0 = S.confirmatory_result(res0, ctx0.bs, sc0.cluster)
    assert r0["verdict"] == "below_practical_threshold"
    assert abs(r0["S"]) < 0.6


def test_shuffle_control_passes_on_planted_data_and_stop_on_failure(monkeypatch):
    ctx, sc = fake_context(signal=5.0)
    out = R8.shuffle_control(sc, ctx)                   # shuffled labels erase the structure
    assert out["passed"] and out["ci95"][0] <= 0 <= out["ci95"][1]
    monkeypatch.setattr(S, "permute_rows_within", lambda x, g, rng: x)   # a broken control
    with pytest.raises(RuntimeError, match="label-shuffle control failed"):
        R8.shuffle_control(sc, ctx)


def test_runner_descriptive_blocks_on_synthetic_population():
    ctx, sc = fake_context(signal=2.0)
    res, mask = sc.reproducibility("primary", "G_rw", 5)
    al = R8.alignment_block(sc, res, mask, ctx)
    assert set(al) == {"Z_loc", "Z_team", "Z_exp"}
    assert all("AG_Z" in v and "S_5_Z" in v for v in al.values())
    hub = R8.hub_block(sc, res, mask, ctx)
    assert "_hub_positions_private" not in hub
    assert hub["hub_removed_rerun"]["removed_candidates"] > 0
    pseudo = R8.pseudonyms(np.unique(sc.team))
    assert sorted(pseudo.values()) == [f"T{i:02d}" for i in range(1, 15)]
    loto = R8.loto_block(sc, res, ctx, 0.2, pseudo)
    assert loto["never_changes_the_decision"] and loto["full_deletion"]["n_teams"] == 14
    assert "jackknife_to_bootstrap_se_ratio" in loto["full_deletion"]
    comp = R8.composition_block(sc, res, mask, ctx)
    assert set(comp) >= {"S_5_by_role", "S_5_by_league", "same_league", "same_minutes_tertile"}
    expl = R8.explanation_block(sc, res, mask)
    assert set(expl["half0"]["by_e3_group"]["by_label"]) == {
        "deployment", "team_context_sensitive", "mainly_style", "mixed"}
    cf = R8.case_files(sc, res, mask, {})
    assert len(cf["selection_positions"]["seeded"]) == 60 or len(cf["cases"]) > 0
    # nothing player-level leaks into the aggregate JSON-ready blocks
    for block in (al, hub, loto, comp, expl):
        text = str(R8.clean(block))
        assert not any(str(i) in text for i in sc.ids[:3])


def test_pseudonyms_are_deterministic_and_hide_team_order():
    teams = np.arange(30)
    a, b = R8.pseudonyms(teams), R8.pseudonyms(teams)
    assert a == b and len(set(a.values())) == 30
    assert list(a.values()) != [f"T{i:02d}" for i in range(1, 31)]


def test_tertile_matches_audit_definition():
    minutes = pd.Series(np.arange(12, dtype=float), index=list("abcdefghijkl"))
    t = R8.tertile(minutes, np.array(["x"] * 6 + ["y"] * 6))
    assert t.tolist() == [0, 0, 1, 1, 2, 2] * 2


def test_plant_creates_known_correlation_and_none_is_identity():
    ctx, sc = fake_context(signal=0.0)
    assert R8.plant(ctx.H, None) is ctx.H
    cols = [c for c in ctx.H.columns if c not in W6.KEEP]
    Hp = R8.plant(ctx.H, 0.5)
    a = Hp.xs(0, level="half")[cols].to_numpy().ravel()
    b = Hp.xs(1, level="half")[cols].to_numpy().ravel()
    assert np.corrcoef(a, b)[0, 1] > 0.8
    assert Hp.xs(0, level="half")[cols].equals(ctx.H.xs(0, level="half")[cols])


def test_noise_safeguard_refuses_non_noise_features():
    ctx, _ = fake_context(signal=0.0)
    R8.assert_noise_features(ctx.H)                                    # N(0, 1): fine
    bad = ctx.H.copy()
    bad[[c for c in bad.columns if c not in W6.KEEP]] += 25.0
    with pytest.raises(RuntimeError, match="do not look like noise"):
        R8.assert_noise_features(bad)


# ==============================================================================================
# Execution guard and repository hygiene
# ==============================================================================================
def test_config_keeps_execution_unauthorised():
    assert R8.CFG["execution_authorised"] is False
    # run 1 is recorded: the authorisation text is history, the boolean is the guard
    text = R8.CFG["execution_authorisation"]
    assert text is None or isinstance(text, str)


def test_execute_refused_while_unauthorised(monkeypatch):
    with pytest.raises(SystemExit, match="not authorised"):
        R8.guard_execute()
    monkeypatch.setattr(sys, "argv", ["run_wp8.py", "--execute"])
    with pytest.raises(SystemExit, match="not authorised"):
        R8.main()                                                      # stops before any data


def test_execute_requires_authorisation_text_clean_tree_and_no_noise(monkeypatch):
    monkeypatch.setitem(R8.CFG, "execution_authorised", True)
    monkeypatch.setitem(R8.CFG, "execution_authorisation", None)       # not the recorded text
    with pytest.raises(SystemExit, match="authorisation is empty"):
        R8.guard_execute()
    monkeypatch.setitem(R8.CFG, "execution_authorisation", "test text")
    monkeypatch.setattr(R8, "git", lambda *a: " M file")               # dirty tree
    with pytest.raises(SystemExit, match="not clean"):
        R8.guard_execute()
    monkeypatch.setattr(R8, "git", lambda *a: "")
    monkeypatch.setattr(R8.W, "NOISE", [object()])
    with pytest.raises(SystemExit, match="noise mode"):
        R8.guard_execute()
    monkeypatch.setattr(R8.W, "NOISE", [])
    R8.guard_execute()                                                 # all conditions hold


def test_dry_run_and_check_never_write_to_reports():
    assert "interim" in R8.INTERIM.parts and "reports" not in R8.INTERIM.parts


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
def test_protocol_blob_in_config_matches_frozen_file():
    blob = subprocess.run(["git", "hash-object", R8.CFG["protocol_path"]], cwd=PROJECT_ROOT,
                          capture_output=True, text=True, check=True).stdout.strip()
    assert blob == R8.CFG["protocol_git_blob"] == "7acff6bc9d02c608ce0a3266181f669d3ccbf0f0"


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
@pytest.mark.parametrize("path,ignored", [
    ("data/interim/phase3/dryrun_local.json", True),
    ("data/interim/phase3/wp8_player_level_LOCAL_ONLY.json", True),
    ("reports/phase3/wp8_results.json", False),
])
def test_player_level_outputs_are_ignored_and_aggregates_are_not(path, ignored):
    rc = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=PROJECT_ROOT
                        ).returncode
    assert (rc == 0) is ignored


def test_config_transcribes_registered_values():
    c = R8.CFG
    assert (c["k"], c["secondary_k"], c["decision"]["threshold"]) == (5, 10, 1.0)
    assert (c["bootstrap"]["n"], c["bootstrap"]["seed"]) == (2000, 20261121)
    assert c["random_splits"]["seed_base"] == 20261120 and c["case_files"]["seed"] == 20261400
    assert c["hubness"] == {"top_share": 0.05, "flag_at": 0.25}
    assert set(c["galleries"]) == {"G_rw", "G_ctx", "G_role"}
    R8.check_config_consistency()
