"""Unit tests for WP6 retrieval code on small synthetic data (no dataset needed).

Checks A-J of docs/phase2_implementation_notes.md: preprocessing fitted on the reference only,
block weights in the distance, ranks and ties, masking, exact baselines, the cluster bootstrap,
nu, tests, Holm, the verdict and disjoint split labels.
"""

import importlib
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fpdna.retrieval import core as C
from fpdna.retrieval import inference as I

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
W6 = importlib.import_module("run_wp6")
FZ = importlib.import_module("wp6_feasibility")


# ---------------------------------------------------------------------------------------------
# Rank scores and standardisation (C.1, C.2, check H)
# ---------------------------------------------------------------------------------------------
def test_rank_score_formula_ties_and_range():
    ref = np.array([1.0, 2.0, 2.0, 3.0])
    from statistics import NormalDist
    inv = NormalDist().inv_cdf
    # 2.0: 1 below, 2 equal -> u = (1 + 1 + 0.5) / 5 = 0.5
    assert C.rank_score(ref, np.array([2.0]))[0] == pytest.approx(inv(0.5))
    # reference value 1.0 -> mid-rank 1 / (n + 1)
    assert C.rank_score(ref, np.array([1.0]))[0] == pytest.approx(inv(1 / 5))
    lo, hi = C.rank_score(ref, np.array([-100.0, 100.0]))
    assert lo == pytest.approx(inv(0.5 / 5)) and hi == pytest.approx(inv(4.5 / 5))
    assert np.isfinite([lo, hi]).all()


def test_rank_score_refuses_missing_reference():
    with pytest.raises(ValueError):
        C.rank_score(np.array([1.0, np.nan]), np.array([1.0]))


def test_fit_uses_reference_only():
    rng = np.random.default_rng(1)
    ref = rng.normal(size=(50, 3))
    roles = np.repeat(["DF", "MD"], 25)
    st1 = C.RankStandardiser().fit(ref, roles)
    q = rng.normal(size=(10, 3))
    z1 = st1.transform(q, roles[:10])
    # Changing the queries changes nothing fitted; transforming the same queries is identical.
    st2 = C.RankStandardiser().fit(ref, roles)
    _ = st2.transform(q * 100, roles[:10])
    assert np.allclose(st2.transform(q, roles[:10]), z1)
    assert all(np.array_equal(st1.sorted_ref[k], st2.sorted_ref[k]) for k in st1.sorted_ref)


def test_zero_variance_column_maps_to_zero():
    ref = np.column_stack([np.ones(6), np.arange(6.0)])
    st = C.RankStandardiser(by_group=False).fit(ref, None)
    z = st.transform(np.array([[5.0, 2.0]]), None)
    assert z[0, 0] == 0.0 and st.zero_variance == [(None, 0)]


def test_missing_values_are_refused():
    with pytest.raises(ValueError):
        C.RankStandardiser(by_group=False).fit(np.array([[1.0], [np.nan]]), None)


def test_location_residualiser_keeps_regressors():
    rng = np.random.default_rng(2)
    x = rng.normal(size=(200, 4))
    x[:, 0] = 2 * x[:, 2] + 0.5 * x[:, 3] ** 2 + rng.normal(scale=0.1, size=200)
    roles = np.repeat(["DF", "MD"], 100)
    lr = C.LocationResidualiser((2, 3)).fit(x, roles)
    out = lr.transform(x, roles)
    assert np.allclose(out[:, 2:], x[:, 2:])
    assert abs(np.corrcoef(out[:100, 0], x[:100, 2])[0, 1]) < 0.05


# ---------------------------------------------------------------------------------------------
# Weights and distances (check G)
# ---------------------------------------------------------------------------------------------
def test_block_weights_in_distance():
    rng = np.random.default_rng(3)
    block_of = ["a"] + ["b"] * 9
    w = C.block_column_weights(block_of, {"a": 0.5, "b": 0.5})
    assert w.sum() == pytest.approx(1.0)
    q, g = rng.normal(size=(300, 10)), rng.normal(size=(300, 10))
    wa, wb = w.copy(), w.copy()
    wa[1:] = 0
    wb[:1] = 0
    da = (C.distances(q, g, wa) ** 2).mean()
    db = (C.distances(q, g, wb) ** 2).mean()
    # Each block contributes its weight times E[(q - g)^2] = 2, whatever its column count.
    assert da == pytest.approx(1.0, rel=0.05) and db == pytest.approx(1.0, rel=0.05)


def test_distances_match_brute_force():
    rng = np.random.default_rng(4)
    q, g, w = rng.normal(size=(5, 4)), rng.normal(size=(7, 4)), rng.uniform(size=4)
    de = C.distances(q, g, w, "euclidean", chunk=2)
    dm = C.distances(q, g, w, "manhattan", chunk=3)
    for i, j in itertools.product(range(5), range(7)):
        assert de[i, j] == pytest.approx(np.sqrt((w * (q[i] - g[j]) ** 2).sum()))
        assert dm[i, j] == pytest.approx((w * np.abs(q[i] - g[j])).sum())


def test_ledoit_wolf_and_whitening():
    rng = np.random.default_rng(5)
    x = rng.multivariate_normal([0, 0, 0], [[1, .8, .5], [.8, 1, .4], [.5, .4, 1]], size=4000)
    cov, s = C.ledoit_wolf(x)
    assert 0 <= s <= 1 and np.all(np.linalg.eigvalsh(cov) > 0)
    wh = C.BlockWhitener(["a"] * 3).fit(x)
    assert np.allclose(np.cov(wh.transform(x), rowvar=False), np.eye(3), atol=0.08)


# ---------------------------------------------------------------------------------------------
# Ranks, masking and exact baselines (F.1, check I)
# ---------------------------------------------------------------------------------------------
def test_true_rank_ties_and_mask():
    d = np.array([0.5, 0.2, 0.5, 0.9])
    allc = np.ones(4, bool)
    assert C.true_rank(d, 0, allc) == pytest.approx(2.5)        # one closer, tie of two
    mask = np.array([True, False, True, True])
    assert C.true_rank(d, 0, mask) == pytest.approx(1.5)
    with pytest.raises(ValueError):
        C.true_rank(d, 1, mask)


def test_vectorised_ranks_match_scalar():
    rng = np.random.default_rng(6)
    D = rng.integers(0, 4, size=(6, 8)).astype(float)
    M = rng.uniform(size=(6, 8)) > 0.3
    tc = np.arange(6)
    M[np.arange(6), tc] = True
    got = W6.ranks(D, tc, M)
    for i in range(6):
        assert got[i] == pytest.approx(C.true_rank(D[i], tc[i], M[i]))


def test_expected_block_rr_matches_enumeration():
    for a, m in ((0, 4), (3, 3), (2, 1)):
        n = a + m
        rr = []
        for perm in itertools.permutations(range(m)):     # true is item 0 of the block
            pos = perm.index(0)
            rr.append(1 / (a + pos + 1))
        assert C.expected_block_rr(a, m) == pytest.approx(np.mean(rr))
        assert n >= m
    assert C.harmonic_rr(3) == pytest.approx((1 + 1 / 2 + 1 / 3) / 3)
    assert C.expected_block_topk(0, 4, 1) == pytest.approx(0.25)
    assert C.expected_block_topk(3, 4, 5) == pytest.approx(0.5)
    assert C.expected_block_topk(6, 4, 5) == 0


def synthetic_population(n_teams=4, per_team=6, signal=5.0, seed=7):
    """Profiles with planted identity; two profiles of player 'p0' in different teams."""
    rng = np.random.default_rng(seed)
    blocks = W6.CFG["blocks"]
    fids = [f for c in blocks.values() for f in c]
    cols = [W6.column_name(f, {"basis": "regulation", "per90": "mid", "d1": "raw"})
            for f in fids]
    ids = [f"x{i}" for i in range(n_teams * per_team)]
    roles = np.tile(["DF", "DF", "MD", "MD", "FW", "MD"], n_teams)[:len(ids)]
    teams = np.repeat(np.arange(n_teams), per_team)
    true = rng.normal(size=(len(ids), len(cols))) * signal
    rows = []
    for h in (0, 1):
        x = true + rng.normal(size=true.shape)
        df = pd.DataFrame(x, columns=cols)
        df["profile_id"], df["half"] = ids, h
        df["team"], df["minutes_mid"] = teams, rng.uniform(450, 900, len(ids))
        df["matches"] = rng.integers(5, 15, len(ids))
        rows.append(df)
    H = pd.concat(rows).set_index(["profile_id", "half"])
    players = [f"p{i}" for i in range(len(ids))]
    players[per_team] = "p0"                                      # same person, other team
    attrs = pd.DataFrame({"role": roles, "league": np.where(teams < 2, "L1", "L2"),
                          "player": players, "single": True, "team": teams}, index=ids)
    return H, pd.Index(ids), attrs


def test_masking_and_planted_identity():
    H, ids, attrs = synthetic_population(signal=5.0)
    pop = W6.Population(H, ids, [], attrs)
    res, _, _ = W6.run_direction(pop, W6.make_configs()["primary"], 0, 1)
    # The same person's other profile is masked from the full gallery only.
    mk = W6.masks(pop, 0, 1)
    assert not mk["full"][0, 6] and not mk["full"][6, 0] and mk["full"][0, 0]
    assert res.loc["x0", "n_full"] == len(ids) - 1
    # Strong planted identity is recovered.
    assert (1 / res["rank_full"]).mean() > 0.9
    assert (1 / res["rank_G1"]).mean() > 0.9


def test_no_identity_gives_chance():
    rrs = []
    for seed in range(30):
        H, ids, attrs = synthetic_population(n_teams=6, signal=0.0, seed=seed)
        pop = W6.Population(H, ids, [], attrs)
        res, _, _ = W6.run_direction(pop, W6.make_configs()["primary"], 0, 1)
        rrs.append(((1 / res["rank_full"]) - res["B0_rr"]).mean())
    assert abs(np.mean(rrs)) < 0.03


def test_baselines_known_values():
    H, ids, attrs = synthetic_population()
    pop = W6.Population(H, ids, [], attrs)
    mk = W6.masks(pop, 0, 1)
    b = W6.baselines(mk, np.arange(len(ids)))
    # x1 is a DF in team 0 with one other DF teammate: W0 = H(2)/2; 6 teammates: H(6)/6.
    assert b.loc[1, "W0_rr"] == pytest.approx(C.harmonic_rr(2))
    assert b.loc[1, "Wchance_rr"] == pytest.approx(C.harmonic_rr(6))
    # Team oracle: own half-team first (6 candidates).
    assert b.loc[1, "B3_rr"] == pytest.approx(C.harmonic_rr(6))
    # Full gallery for x1 has 24 candidates (nobody masked): B0 = H(24)/24.
    assert b.loc[1, "B0_rr"] == pytest.approx(C.harmonic_rr(24))


def test_embed_fits_on_reference_only():
    H, ids, attrs = synthetic_population()
    cfg = W6.make_configs()["S3"]                         # also checks fitted weights
    pop = W6.Population(H, ids, [], attrs)
    zr1, _, w1, _ = W6.embed(pop, cfg, 0, 1)
    H2 = H.copy()
    H2.loc[pd.IndexSlice[:, 1], :] = H2.loc[pd.IndexSlice[:, 1], :].to_numpy() * 0 + 7.0
    zr2, _, w2, _ = W6.embed(W6.Population(H2, ids, [], attrs), cfg, 0, 1)
    assert np.allclose(zr1, zr2) and np.allclose(w1, w2)


# ---------------------------------------------------------------------------------------------
# Inference (checks A-F)
# ---------------------------------------------------------------------------------------------
def test_direction_average():
    assert np.allclose(I.direction_average([1, 0.5], [0.5, 0.5]), [0.75, 0.5])


def test_cluster_bootstrap_matches_direct_resampling():
    rng = np.random.default_rng(8)
    vals = rng.normal(size=40)
    cl = rng.integers(0, 5, size=40)
    K = I.cluster_counts(5, 50, seed=3)
    bs = I.ClusterBootstrap(K)
    got = bs.means(vals, cl)
    for b in range(50):
        drawn = np.repeat(np.arange(5), K[b])
        sample = np.concatenate([vals[cl == c] for c in drawn])
        assert got[b] == pytest.approx(sample.mean())
    assert (K.sum(axis=1) == 5).all()
    assert np.array_equal(K, I.cluster_counts(5, 50, seed=3))           # deterministic


def test_pvalue_and_bounds():
    boot = np.concatenate([np.full(10, -1.0), np.full(1990, 1.0)])
    s = I.summarise(1.0, boot)
    assert s["p_one_sided_gt0"] == pytest.approx(11 / 2001)
    assert s["lower_one_sided_95"] == 1.0 and s["ci95"][0] == 1.0


def test_nu_definition_and_edge_case():
    s, w = np.array([1.0, 0.5]), np.array([0.5, 0.5])
    assert I.nu_stat(s - w, w) == pytest.approx(0.25 / 0.5)
    with pytest.raises(ValueError):
        I.nu_stat(np.zeros(2), np.ones(2))


def test_holm():
    assert I.holm({"H2": 0.01, "H3": 0.04}) == {"H2": True, "H3": True}
    assert I.holm({"H2": 0.03, "H3": 0.04}) == {"H2": False, "H3": False}
    assert I.holm({"H2": 0.02, "H3": 0.06}) == {"H2": True, "H3": False}


def test_verdict_cases_and_gatekeeping():
    v = I.verdict(0.001, 0.2, 0.4, 0.001, 0.01)
    assert v["verdict"] == "supported"
    assert I.verdict(0.001, 0.05, 0.3, 0.001, 0.01)["verdict"] == "inconclusive"
    assert I.verdict(0.001, 0.2, 0.4, 0.001, 0.2)["verdict"] == "inconclusive"
    assert I.verdict(0.001, 0.01, 0.08, 0.001, 0.001)["verdict"] == "failure"
    g = I.verdict(0.3, -0.1, 0.3, 0.001, 0.001)
    # H1 not rejected: H2 and H3 are not tested even with tiny p-values (fixed sequence).
    assert not g["H2_H3_tested"]
    assert g["H2_rejected"] is False and g["H3_rejected"] is False
    assert g["verdict"] == "inconclusive"


# ---------------------------------------------------------------------------------------------
# Split labels (check J)
# ---------------------------------------------------------------------------------------------
def test_split_labels_disjoint_and_alternating():
    pm = pd.DataFrame({"profile_id": ["a"] * 5 + ["b"] * 4,
                       "match_id": list(range(5)) + list(range(10, 14)),
                       "dateutc": pd.to_datetime([f"2018-01-0{d}" for d in (5, 1, 3, 2, 4)]
                                                 + [f"2018-02-0{d}" for d in (1, 2, 3, 4)]),
                       "minutes_lo__regulation": [90.0] * 9})
    lab = FZ.odd_even(pm)
    assert set(lab) == {0, 1} and len(lab) == len(pm)
    a = pm[pm.profile_id == "a"].assign(h=lab[:5]).sort_values("dateutc")["h"].tolist()
    assert a == [0, 1, 0, 1, 0]
    for seed in (1, 2):
        rl = FZ.random_split(pm, seed)
        assert len(rl) == len(pm) and set(rl) <= {0, 1}
        assert np.array_equal(rl, FZ.random_split(pm, seed))
    t = FZ.temporal(pm)
    assert pm.assign(h=t)[pm.profile_id == "a"].sort_values("dateutc")["h"].tolist() == \
        [0, 0, 0, 1, 1]


def test_combine_averages_directions_per_profile():
    H, ids, attrs = synthetic_population()
    pop = W6.Population(H, ids, [], attrs)
    cfg = W6.make_configs()["primary"]
    r01, _, _ = W6.run_direction(pop, cfg, 0, 1)
    r10, _, _ = W6.run_direction(pop, cfg, 1, 0)
    out = W6.combine(r01, r10)
    assert list(out.index) == list(ids)
    assert np.allclose(out["s_full"], (1 / r01["rank_full"] + 1 / r10["rank_full"]) / 2)
    assert np.allclose(out["W0_rr"], (r01["W0_rr"] + r10["W0_rr"]) / 2)
    assert out["top1_full"].between(0, 1).all()
