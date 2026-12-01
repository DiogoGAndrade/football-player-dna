"""Unit tests for WP7 robustness infrastructure on synthetic data (no dataset needed)."""

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fpdna.retrieval import core as C
from fpdna.retrieval import inference as I
from fpdna.retrieval import wp7 as R

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
W6 = importlib.import_module("run_wp6")
W7 = importlib.import_module("run_wp7")
from test_retrieval import synthetic_population  # noqa: E402


def player_matches():
    rows = []
    for pid, n, base in (("a", 9, 0), ("b", 6, 50)):
        for k in range(n):
            rows.append({"profile_id": pid, "match_id": base + k,
                         "dateutc": pd.Timestamp("2018-01-01") + pd.Timedelta(days=7 * k),
                         "minutes_lo__regulation": 90.0})
    return pd.DataFrame(rows).sample(frac=1.0, random_state=0)   # input order must not matter


# ---------------------------------------------------------------------------------------------
# R2
# ---------------------------------------------------------------------------------------------
def test_gap_labels_thirds_disjoint_middle_excluded():
    pm = player_matches()
    lab = R.gap_labels(pm)
    s = pm.assign(lab=lab).sort_values(["profile_id", "dateutc"])
    assert s[s.profile_id == "a"]["lab"].tolist() == [0, 0, 0, -1, -1, -1, 1, 1, 1]
    assert s[s.profile_id == "b"]["lab"].tolist() == [0, 0, -1, -1, 1, 1]
    for _, g in s.groupby("profile_id"):                 # early, then middle, then late in time
        assert g["lab"].replace({-1: 0.5}).is_monotonic_increasing


def test_matched_control_uses_same_rows_interleaved():
    pm = player_matches()
    gap = R.gap_labels(pm)
    ctl = R.matched_control_labels(pm, gap)
    assert ((gap == -1) == (ctl == -1)).all()               # same rows; middle excluded
    s = pm.assign(c=ctl).sort_values(["profile_id", "dateutc"])
    assert s[(s.profile_id == "a") & (s.c >= 0)]["c"].tolist() == [0, 1, 0, 1, 0, 1]
    for _, g in s[s.c >= 0].groupby("profile_id"):         # exposure matched within one match
        assert abs((g.c == 0).sum() - (g.c == 1).sum()) <= 1


# ---------------------------------------------------------------------------------------------
# R1
# ---------------------------------------------------------------------------------------------
def test_width_class_and_thresholds():
    c4 = pd.Series([1.0, 2.0, 3.0, 10.0, 20.0, 30.0], index=list("abcdef"))
    role = pd.Series(["DF"] * 3 + ["MD"] * 3, index=list("abcdef"))
    thr = R.width_thresholds(c4, role)
    assert thr.to_dict() == {"DF": 2.0, "MD": 20.0}
    assert R.width_class(c4, role, thr).tolist() == ["central", "wide", "wide",
                                                     "central", "wide", "wide"]
    with pytest.raises(ValueError):
        R.width_class(pd.Series([np.nan], index=["a"]), role, thr)


def test_deployment_mask():
    q = pd.DataFrame({"team": [1, 1, 2], "role": ["DF", "DF", "DF"],
                      "width": ["wide", "central", "wide"], "single": [True, True, False]})
    assert R.deployment_mask(q, q).tolist() == [[True, False, False], [False, True, False],
                                                [False, False, False]]


def test_r1_masked_ranks_null_and_singletons():
    H, ids, attrs = synthetic_population(n_teams=4)
    pop = W6.Population(H, ids, [], attrs)
    width = pd.Series(np.tile(["wide", "central", "wide"], len(ids) // 3), index=ids)
    frame = pd.DataFrame({"team": attrs["team"], "role": attrs["role"],
                          "single": attrs["single"], "width": width})

    def mask_fn(ref, qry):
        return R.deployment_mask(frame, frame)

    out = W7.masked_ranks(pop, W6.make_configs()["X3_non_location"], 0, 1, mask_fn)
    m = mask_fn(0, 1).sum(axis=1)
    ids_arr = np.array(ids)
    assert out.loc[ids_arr[m < 2], "rank"].isna().all()
    assert np.allclose(out.loc[ids_arr[m >= 2], "null"],
                       [C.harmonic_rr(int(x)) for x in m[m >= 2]])
    ok = out["rank"].notna()
    assert (out.loc[ok, "rank"] <= out.loc[ok, "m"]).all()


# ---------------------------------------------------------------------------------------------
# R3
# ---------------------------------------------------------------------------------------------
def test_team_only_vectors_identical_and_player_blind():
    rng = np.random.default_rng(1)
    z = rng.normal(size=(6, 3))
    team = np.array([0, 0, 0, 1, 1, 1])
    t = R.team_only_vectors(z, team)
    assert np.allclose(t[0], t[1]) and np.allclose(t[1], t[2]) and np.allclose(t[3], t[5])
    assert np.allclose(t[0], z[:3].mean(axis=0))
    z2 = z.copy()
    z2[[0, 1]] = z2[[1, 0]]                                 # swap two teammates' data
    assert np.allclose(R.team_only_vectors(z2, team), t)   # no player-specific information


def test_team_only_ranks_tie_teammates_and_respect_team_oracle():
    H, ids, attrs = synthetic_population(n_teams=6, signal=5.0)
    pop = W6.Population(H, ids, [], attrs)
    zr, zq, w, _ = W6.embed(pop, W6.make_configs()["primary"], 0, 1)
    team = attrs["team"].to_numpy()
    tq, tr = R.team_only_vectors(zq, team), R.team_only_vectors(zr, team)
    D = C.distances(tq, tr, w)
    for i in range(len(ids)):                               # teammates are all equidistant
        assert np.ptp(D[i, team == team[i]]) == pytest.approx(0, abs=1e-12)
    mk = W6.masks(pop, 0, 1)
    tc = np.arange(len(ids))
    rr = 1 / W6.ranks(D, tc, mk["full"])
    assert rr.mean() <= W6.baselines(mk, tc)["B3_rr"].mean() + 1e-12
    assert (R.nearest_team(tq, tr, team, w) == team).mean() == 1.0


# ---------------------------------------------------------------------------------------------
# R4
# ---------------------------------------------------------------------------------------------
def test_league_stratified_splits_reproducible_and_balanced():
    tl = pd.Series(["L1"] * 20 + ["L2"] * 18 + ["L3"] * 20, index=range(58))
    s1 = R.league_stratified_splits(tl, 20, 20261200)
    assert s1 == R.league_stratified_splits(tl, 20, 20261200) and len(s1) == 20
    for a in s1:
        assert len(a) == 29
        for lg, n in (("L1", 20), ("L2", 18), ("L3", 20)):
            assert sum(tl[t] == lg for t in a) == n // 2
    assert len({frozenset(a) for a in s1}) > 1


def test_screen_and_restrict_blocks():
    assert R.screen({"A1": 0.9, "A4": 0.6, "B5": np.nan, "D4": 0.7}) == ["A1", "D4"]
    blocks = {"A": ["A1", "A4"], "B": ["B5"], "D": ["D4"]}
    assert R.restrict_blocks(blocks, ["A1", "D4"]) == {"A": ["A1"], "D": ["D4"]}


# ---------------------------------------------------------------------------------------------
# Inference and the execution guard
# ---------------------------------------------------------------------------------------------
def module(lo, hi, p):
    return {"nu": {"lower_one_sided_95": lo, "ci95": [lo - 0.01, hi], "p_one_sided_gt0": p}}


def test_module_verdicts_and_holm():
    v = W7.verdicts(module(0.3, 0.5, 0.001), module(0.02, 0.08, 0.001))
    assert v["R1"]["verdict"] == "robust" and v["R2"]["verdict"] == "not robust"
    v = W7.verdicts(module(0.3, 0.5, 0.04), module(0.05, 0.3, 0.04))
    assert not v["R1"]["holm_rejected"]                     # 0.04 > 0.05 / 2 at the first step
    assert v["R1"]["verdict"] == "inconclusive" and v["R2"]["verdict"] == "inconclusive"


def test_module_stats_uses_team_clusters():
    class Ctx:
        pass
    ctx = Ctx()
    idx = [f"p{i}" for i in range(12)]
    ctx.cluster = pd.Series(np.repeat([0, 1, 2, 3], 3), index=idx)
    ctx.bs = I.ClusterBootstrap(I.cluster_counts(4, 200, seed=1))
    s = pd.Series(np.linspace(0.5, 1, 12), index=idx)
    out = W7.module_stats(ctx, s, pd.Series(0.3, index=idx))
    assert out["n"] == 12 and out["teams"] == 4
    assert out["nu"]["estimate"] == pytest.approx((s - 0.3).mean() / 0.7)


def test_execution_guard(monkeypatch):
    monkeypatch.setitem(W7.CFG7, "execution_authorised", False)
    monkeypatch.setattr(sys, "argv", ["run_wp7.py", "--execute"])
    with pytest.raises(SystemExit, match="not authorised"):
        W7.main()


def test_execution_flag_is_boolean_and_guard_reads_it():
    # The flag is set to true only in the reviewed G3.7 authorisation commit; the guard test
    # above (with the flag forced to false) proves that false blocks execution.
    assert isinstance(W7.CFG7["execution_authorised"], bool)


def test_dev1_reference_half_primary_in_config():
    r1 = W7.CFG7["r1"]
    assert r1["width_definition_primary"] == "reference_half"
    assert r1["width_definition_sensitivity"] == "season"


def test_reference_half_query_with_changed_class_is_unscorable():
    H, ids, attrs = synthetic_population(n_teams=4)
    pop = W6.Population(H, ids, [], attrs)
    gallery_w = pd.Series(np.tile(["wide", "central", "wide"], len(ids) // 3), index=ids)
    query_w = gallery_w.copy()
    query_w.iloc[0] = "central"                             # x0 changed deployment
    base = pd.DataFrame({"team": attrs["team"], "role": attrs["role"],
                         "single": attrs["single"]})

    def mask_fn(ref, qry):
        return R.deployment_mask(base.assign(width=query_w), base.assign(width=gallery_w))

    out = W7.masked_ranks(pop, W6.make_configs()["X3_non_location"], 0, 1, mask_fn)
    assert np.isnan(out.loc["x0", "rank"])                  # true candidate outside its cell
    assert out["rank"].notna().sum() > 0


# ---------------------------------------------------------------------------------------------
# ADD-2 and DEV-2
# ---------------------------------------------------------------------------------------------
def test_zero_fill_scores_absent_candidates_as_failures():
    rr = pd.Series([0.5, np.nan, np.nan], index=list("abc"))
    null = pd.Series([0.4, np.nan, np.nan], index=list("abc"))
    mismatch = pd.Series([False, True, False], index=list("abc"))   # c: small cell, not mismatch
    zr, zn = R.zero_fill(rr, null, mismatch)
    assert zr.tolist()[:2] == [0.5, 0.0] and zn.tolist()[:2] == [0.4, 0.0]
    assert np.isnan(zr["c"]) and np.isnan(zn["c"])          # other exclusions stay missing
    assert rr.isna().sum() == 2                              # inputs not modified
    # A zero-filled query adds exactly 0 to Delta and lowers nu (dilution only).
    d = (zr - zn).dropna()
    assert d["b"] == 0.0
    nu_plain = I.nu_stat((rr - null).dropna().to_numpy(), null.dropna().to_numpy())
    nu_zero = I.nu_stat(d.to_numpy(), zn.dropna().to_numpy())
    assert nu_zero < nu_plain


def test_cross_group_profiles():
    pm = pd.DataFrame({"profile_id": ["p", "p", "q", "q", "r"],
                       "team_id": [1, 2, 1, 1, 3]})
    assert R.cross_group_profiles(pm, {1}) == {"p"}         # p played for teams in A and B
    assert R.cross_group_profiles(pm, {1, 2}) == set()
    assert R.cross_group_profiles(pm, {3}) == set()


def test_add2_dev2_recorded_in_config():
    assert "ADD-2" in W7.CFG7["r1"]["descriptive_zero_filled_lower_bound"]
    assert "DEV-2" in W7.CFG7["r4"]["exclude_cross_group_profiles"]


# ---------------------------------------------------------------------------------------------
# G3.7 pre-execution safeguards: bootstrap, Holm, ADD-3 strata (reporting only)
# ---------------------------------------------------------------------------------------------
def test_cluster_bootstrap_matches_explicit_resampling():
    """The reweighting bootstrap equals resampling whole teams with replacement and averaging."""
    rng = np.random.default_rng(7)
    cluster = np.repeat(np.arange(5), [2, 3, 1, 4, 2])
    v = rng.normal(size=len(cluster))
    K = I.cluster_counts(5, 50, seed=3)
    fast = I.ClusterBootstrap(K).means(v, cluster)
    for b in range(50):
        pick = np.repeat(np.arange(5), K[b])
        vals = np.concatenate([v[cluster == c] for c in pick])
        assert fast[b] == pytest.approx(vals.mean())
    assert (K.sum(axis=1) == 5).all()                       # 5 team draws per resample
    assert np.array_equal(K, I.cluster_counts(5, 50, seed=3))   # reproducible


def test_holm_family_two_modules():
    assert I.holm({"R1": 0.001, "R2": 0.06}) == {"R1": True, "R2": False}   # 0.06 > 0.05
    assert I.holm({"R1": 0.001, "R2": 0.04}) == {"R1": True, "R2": True}   # 0.04 <= 0.05
    assert I.holm({"R1": 0.02, "R2": 0.04}) == {"R1": True, "R2": True}     # 0.02<=.025, .04<=.05
    assert I.holm({"R1": 0.03, "R2": 0.04}) == {"R1": False, "R2": False}   # 0.03 > 0.025
    v = W7.verdicts(module(0.2, 0.4, 0.02), module(0.12, 0.3, 0.04))
    assert v["R1"]["verdict"] == "robust" and v["R2"]["verdict"] == "robust"


def test_r1_strata_and_exact_top_null():
    class Ctx:
        pass
    ctx = Ctx()
    idx = [f"p{i}" for i in range(12)]
    ctx.cluster = pd.Series(np.arange(12), index=idx)             # 12 teams of one profile
    ctx.bs = I.ClusterBootstrap(I.cluster_counts(12, 100, seed=2))
    ctx.attrs = pd.DataFrame({"role": ["DF", "MD", "FW"] * 4}, index=idx)
    s = pd.Series(np.linspace(0.4, 1, 12), index=idx)
    null = pd.Series(0.5, index=idx)
    m = pd.Series([2] * 6 + [3] * 4 + [6] * 2, index=idx, dtype=float)
    out = W7.r1_strata(ctx, s, null, m, m, pd.Series(True, index=idx))
    assert set(out["by_gallery_size"]) == {"2", "3", "5+"}
    assert out["by_gallery_size"]["2"]["n"] == 6 and out["by_gallery_size"]["5+"]["n"] == 2
    assert set(out["by_role"]) == {"DF", "MD", "FW"} and out["by_role"]["DF"]["n"] == 4
    assert out["by_gallery_size"]["3"]["nu"]["estimate"] == pytest.approx(
        (s.iloc[6:10] - 0.5).mean() / 0.5)
    # chance top-5 is exact: min(5, m) / m, so galleries of at most 5 are always a hit
    assert (np.minimum(5, np.array([2, 3, 5])) / np.array([2, 3, 5]) == 1).all()


def test_provenance_records_code_versions_and_seeds():
    p = W7.provenance()
    assert p["seeds"]["bootstrap"] == 20261121 and p["seeds"]["r4_split_base"] == 20261200
    assert len(p["git_head"]) == 40 and "configs/wp7_config.json" in p["file_blobs"]


def test_multi_team_profiles_are_never_zero_filled():
    """Defect found after the first execution: multi-team profiles (empty deployment mask) were
    counted as mismatched and zero-filled by ADD-2 (1,311 instead of 1,259 profiles)."""
    H, ids, attrs = synthetic_population(n_teams=4)
    attrs = attrs.copy()
    attrs.loc["x0", "single"] = False
    pop = W6.Population(H, ids, [], attrs)
    width = pd.Series("wide", index=ids)
    base = pd.DataFrame({"team": attrs["team"], "role": attrs["role"], "single": attrs["single"]})

    def mask_fn(ref, qry):
        return R.deployment_mask(base.assign(width=width), base.assign(width=width))

    out = W7.masked_ranks(pop, W6.make_configs()["X3_non_location"], 0, 1, mask_fn)
    assert not out.loc["x0", "mismatch"]
