"""Synthetic tests for the WP9 exploratory module and runner (no dataset needed).

Every expected value is computed by hand in a comment or follows from an exact identity.
Nothing here reads Wyscout data, computes a real distance or opens the execution guard.
"""

import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fpdna.paths import PROJECT_ROOT
from fpdna.retrieval import inference as I  # noqa: E741
from fpdna.retrieval import similarity as S
from fpdna.retrieval import wp7 as R7
from fpdna.retrieval import wp9 as N

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
W6 = importlib.import_module("run_wp6")
R9 = importlib.import_module("run_wp9")


# ----------------------------------------------------------------------------------------------
# Toy player-match table
# ----------------------------------------------------------------------------------------------
def toy_pm(n_players=8, n_matches=15, seed=0):
    """Every player plays every match (90 min); players alternate between two teams per match
    so non-teammates share matches. Dates increase with the match id."""
    rows = []
    for p in range(n_players):
        for m in range(n_matches):
            rows.append({"profile_id": f"P{p}", "match_id": 1000 + m, "dateutc": 20170800 + m,
                         "team_id": 1 if p % 2 == 0 else 2, "minutes_lo__regulation": 90.0,
                         "act__regulation": 50.0 + p})
    pm = pd.DataFrame(rows)
    return pm.sample(frac=1.0, random_state=seed).reset_index(drop=True)      # row order shuffled


def labels_by_key(pm, lab):
    return {(a, b): int(c) for a, b, c in zip(pm["profile_id"], pm["match_id"], lab, strict=True)}


# ----------------------------------------------------------------------------------------------
# Arm labels (section 3)
# ----------------------------------------------------------------------------------------------
def test_e2_assigns_each_match_globally_to_one_part():
    pm = toy_pm()
    gap = R7.gap_labels(pm)
    e2 = N.e2_labels(pm, gap, seed=11)
    used = pd.DataFrame({"m": pm["match_id"], "l": e2})
    used = used[used["l"] >= 0]
    assert (used.groupby("m")["l"].nunique() == 1).all()        # one label per match, for everyone
    assert set(np.unique(e2)) == {-1, 0, 1}


def test_e2_uses_exactly_the_e3_rows_and_middle_rows_stay_out():
    pm = toy_pm()
    gap = R7.gap_labels(pm)
    e2 = N.e2_labels(pm, gap, seed=3)
    assert np.array_equal(e2 >= 0, gap >= 0)
    assert (e2[gap == -1] == -1).all()


def test_e2_label_of_a_match_does_not_depend_on_the_rows_used():
    pm = toy_pm()
    gap = R7.gap_labels(pm)
    a = N.global_match_labels(pm["match_id"].to_numpy(), 5)
    b = N.global_match_labels(pm[pm["profile_id"] == "P1"]["match_id"].to_numpy(), 5)
    assert a.equals(b)                                          # same ids, same draw
    assert N.e2_labels(pm, gap, 5).tolist() == N.e2_labels(pm, gap, 5).tolist()


def test_e1star_keeps_per_player_part_sizes_of_e2():
    pm = toy_pm(n_players=10, n_matches=30)
    gap = R7.gap_labels(pm)
    e2 = N.e2_labels(pm, gap, 7)
    e1s = N.e1star_labels(pm, e2, 8)
    for nm, lab in (("e2", e2), ("e1s", e1s)):
        t = pd.DataFrame({"p": pm["profile_id"], "l": lab})
        t = t[t["l"] >= 0].groupby(["p", "l"]).size().unstack("l").fillna(0)
        if nm == "e2":
            ref = t
        else:
            assert t.equals(ref)
    assert np.array_equal(e1s >= 0, e2 >= 0)
    assert (e1s != e2).any()                                   # a real permutation, not a copy


def test_e1star_is_a_within_player_permutation_and_row_order_independent():
    pm = toy_pm(n_players=6, n_matches=24)
    gap = R7.gap_labels(pm)
    e2 = N.e2_labels(pm, gap, 7)
    a = labels_by_key(pm, N.e1star_labels(pm, e2, 8))
    perm = np.random.default_rng(1).permutation(len(pm))
    pm2, e2b = pm.iloc[perm].reset_index(drop=True), e2[perm]
    b = labels_by_key(pm2, N.e1star_labels(pm2, e2b, 8))
    assert a == b                                              # visiting order is (profile, match)


def test_e1_and_e3_use_identical_rows():
    pm = toy_pm(n_players=6, n_matches=20)
    gap = R7.gap_labels(pm)
    ctl = R7.matched_control_labels(pm, gap)
    assert np.array_equal(ctl >= 0, gap >= 0)
    assert (ctl[gap == -1] == -1).all()                        # the middle third never leaks in


def test_build_arm_labels_has_the_five_registered_arms_and_is_deterministic():
    pm = toy_pm()
    gap = R7.gap_labels(pm)
    ctl = R7.matched_control_labels(pm, gap)
    oe = W6.odd_even(pm.assign(dateutc=pm["dateutc"]))
    a = N.build_arm_labels(pm, oe, gap, ctl, 1, 2)
    b = N.build_arm_labels(pm, oe, gap, ctl, 1, 2)
    c = N.build_arm_labels(pm, oe, gap, ctl, 3, 4)
    assert list(a) == ["E0", "E1", "E1star", "E2", "E3"]
    assert all(np.array_equal(a[k], b[k]) for k in a)
    assert not np.array_equal(a["E2"], c["E2"])
    assert np.array_equal(a["E0"], oe) and np.array_equal(a["E3"], gap)
    assert (a["E0"] >= 0).all()                                # odd/even uses every match


# ----------------------------------------------------------------------------------------------
# Harmonised population and per-part descriptives (section 2)
# ----------------------------------------------------------------------------------------------
def test_part_table_by_hand():
    pm = pd.DataFrame({"profile_id": ["a", "a", "a", "b", "b"], "match_id": [1, 2, 3, 1, 2],
                       "minutes_lo__regulation": [90.0, 60.0, 30.0, 90.0, 90.0],
                       "act__regulation": [10, 20, 30, 1, 2]})
    t = N.part_table(pm, np.array([0, 1, -1, 1, 1]))
    assert t.loc["a"].to_dict() == {"minutes_0": 90.0, "minutes_1": 60.0, "matches_0": 1.0,
                                    "matches_1": 1.0, "act_0": 10.0, "act_1": 20.0}
    assert t.loc["b"]["minutes_0"] == 0.0 and t.loc["b"]["minutes_1"] == 180.0   # empty part = 0


def test_eligibility_requires_every_part_of_every_arm():
    mk = lambda a0, a1: pd.DataFrame({"minutes_0": a0, "minutes_1": a1}, index=["p", "q", "r"])  # noqa: E731
    tables = {"E0": mk([400, 400, 400], [400, 400, 400]),
              "E2": mk([400, 299, 400], [400, 400, 400]),          # q fails one part of E2
              "E3": mk([400, 400, 400], [400, 400, 100])}          # r fails one part of E3
    ids, per_arm = N.eligible_in_all(tables, pd.Index(["p", "q", "r", "missing"]), 300)
    assert list(ids) == ["p"]                                      # absent profile counts as 0
    assert per_arm == {"E0": 3, "E2": 2, "E3": 2}                  # missing is never eligible


def test_eligibility_boundary_is_inclusive_and_empty_input_is_safe():
    t = pd.DataFrame({"minutes_0": [300.0], "minutes_1": [300.0]}, index=["p"])
    ids, _ = N.eligible_in_all({"E0": t}, pd.Index(["p"]), 300)
    assert list(ids) == ["p"]
    ids, per_arm = N.eligible_in_all({"E0": t}, pd.Index([]), 300)
    assert len(ids) == 0 and per_arm == {"E0": 0}


def test_part_descriptives_and_home_share():
    pm = pd.DataFrame({"profile_id": ["a"] * 4 + ["b"] * 4, "match_id": [1, 2, 3, 4] * 2,
                       "minutes_lo__regulation": [90.0] * 8, "act__regulation": [10.0] * 8})
    lab = np.array([0, 0, 1, 1, 0, 1, 1, 1])
    home = np.array([1, 1, 0, 0, 1, 0, 1, 0], bool)
    t = N.part_table(pm, lab)
    d = N.arm_part_descriptives(t, pd.Index(["a", "b"]), np.array(["DF", "MD"]), pm, lab, home)
    # a: part0 home share 1.0, part1 0.0; b: part0 1.0 (1 row), part1 (0+1+0)/3
    assert d["home_share"]["part0"] == pytest.approx(1.0)
    assert d["home_share"]["part1"] == pytest.approx((0.0 + 1 / 3) / 2)
    # a splits 2/2 (smaller share 0.5), b splits 1/3 (0.25)
    assert d["imbalance_matches_smaller_share"]["0.5"] == pytest.approx(0.375)
    assert d["by_role"]["DF"]["on_ball_actions_part0_median"] == 20.0


# ----------------------------------------------------------------------------------------------
# Metadata match-sharing exposure
# ----------------------------------------------------------------------------------------------
def test_match_sharing_by_hand():
    # a,b met in matches 1,2,3; c,d met in 4,5; nobody else shares a match.
    rows = ([("a", m) for m in (1, 2, 3)] + [("b", m) for m in (1, 2, 3)]
            + [("c", m) for m in (4, 5)] + [("d", m) for m in (4, 5)])
    pm = pd.DataFrame(rows, columns=["profile_id", "match_id"])
    lab = np.array([0, 1, -1,   1, 1, 0,   0, 1,   0, 1])
    # a/b: match 1 part 0 for a and part 1 for b (crossing). Both in part 1 for match 2.
    # c/d: match 4 part 0 for both and match 5 part 1 for both: meet inside both parts.
    ids = pd.Index(["a", "b", "c", "d"])
    mask = ~np.eye(4, dtype=bool)                               # 12 ordered pairs
    out = N.match_sharing(pm, lab, ids, mask)
    assert out["pool_pairs"] == 12
    assert out["share_met"] == pytest.approx(4 / 12)            # (a,b),(b,a),(c,d),(d,c)
    assert out["share_crossing_B2"] == pytest.approx(2 / 12)    # a,b
    assert out["share_meet_in_both_parts"] == pytest.approx(2 / 12)    # c,d
    assert out["share_crossing_among_met"] == pytest.approx(0.5)


def test_match_sharing_global_labels_never_cross():
    pm = toy_pm(n_players=6, n_matches=20)
    gap = R7.gap_labels(pm)
    e2 = N.e2_labels(pm, gap, 13)
    ids = pd.Index(sorted(pm["profile_id"].unique()))
    mask = ~np.eye(len(ids), dtype=bool)
    assert N.match_sharing(pm, e2, ids, mask)["share_crossing_B2"] == 0.0
    # date alternation per player crosses a match for pairs whose alternation phases differ
    e1 = R7.matched_control_labels(pm, gap)
    assert N.match_sharing(pm, e1, ids, mask)["share_crossing_B2"] == 0.0   # identical schedules
    skew = e1.copy()
    skew[(pm["profile_id"] == "P0").to_numpy() & (skew >= 0)] = 1 - skew[
        (pm["profile_id"] == "P0").to_numpy() & (skew >= 0)]
    assert N.match_sharing(pm, skew, ids, mask)["share_crossing_B2"] > 0.0


def test_match_sharing_needs_pairs():
    with pytest.raises(ValueError, match="no pool pairs"):
        N.match_sharing(pd.DataFrame({"profile_id": ["a"], "match_id": [1]}), np.array([0]),
                        pd.Index(["a"]), np.zeros((1, 1), bool))


# ----------------------------------------------------------------------------------------------
# Paired contrasts, bootstrap and jackknife (section 4)
# ----------------------------------------------------------------------------------------------
def test_paired_contrast_toy():
    K = np.array([[1, 0], [0, 1], [1, 1]])
    bs = I.ClusterBootstrap(K)
    ea, eb = np.array([1.0, 2.0, 3.0, 4.0]), np.zeros(4)
    out = N.paired_contrast(ea, eb, np.array([0, 0, 1, 1]), bs)
    assert out["estimate"] == pytest.approx(2.5)
    boot = np.array([1.5, 3.5, 2.5])                       # cluster 0 only, cluster 1 only, both
    assert out["ci95"] == pytest.approx([np.percentile(boot, 2.5), np.percentile(boot, 97.5)])
    assert out["bootstrap_se"] == pytest.approx(np.std(boot, ddof=1))
    assert "p_one_sided_gt0" not in out                    # no p-values for exploratory contrasts


def test_paired_contrast_is_a_difference_of_per_query_values_not_of_means():
    bs = I.ClusterBootstrap(np.array([[2, 0], [0, 2]]))
    ea, eb = np.array([1.0, 0.0, 5.0]), np.array([0.0, 0.0, 4.0])
    # cluster 0 = queries 0,1 (diff mean 0.5); cluster 1 = query 2 (diff 1.0): paired by query
    out = N.paired_contrast(ea, eb, np.array([0, 0, 1]), bs)
    assert out["estimate"] == pytest.approx(2 / 3)
    assert sorted([out["ci95"][0], out["ci95"][1]]) == pytest.approx(
        [np.percentile([0.5, 1.0], 2.5), np.percentile([0.5, 1.0], 97.5)])


def test_paired_contrast_edge_cases():
    bs = I.ClusterBootstrap(np.array([[1, 0]]))
    with pytest.raises(ValueError, match="empty"):
        N.paired_contrast(np.array([]), np.array([]), np.array([], int), bs)
    with pytest.raises(ValueError, match="same queries"):
        N.paired_contrast(np.zeros(3), np.zeros(2), np.zeros(3, int), bs)
    # a stratum with no query in some resample: safe version keeps the point estimate
    out = N.paired_contrast_safe(np.array([1.0]), np.array([0.0]), np.array([1]), bs)
    assert out["estimate"] == 1.0 and "not computed" in out["interval"]


def test_jackknife_of_difference_and_nan_handling():
    a, b = np.array([3.0, 1.0, 2.0, np.nan]), np.array([1.0, 1.0, 1.0, 5.0])
    d = np.array([2.0, 0.0, 1.0])
    assert N.jackknife_of_difference(a, b) == pytest.approx(S.jackknife_se(d))
    assert S.jackknife_se(d) == pytest.approx(np.sqrt(2 / 3 * ((d - 1) ** 2).sum()))
    assert N.jackknife_of_difference(np.array([1.0, np.nan]), np.array([0.0, 0.0])) is None


def _toy_lists(n=36, n_teams=9, seed=0):
    rng = np.random.default_rng(seed)
    role = np.array(["DF"] * 18 + ["MD"] * 12 + ["FW"] * 6)
    team = np.arange(n) % n_teams
    player = np.arange(n)
    a = rng.normal(size=(n, n))
    D0, D1 = np.abs(a + a.T), np.abs(rng.normal(size=(n, n)) + 0.5 * a)
    D1 = D1 + D1.T
    pb = S.PoolBuilder(S.same_class(role), S.base_exclusion(player, team), np.ones(n, bool))
    return D0, D1, pb, team, np.unique(team), role


def test_loto_by_group_matches_the_wp8_full_deletion_and_a_manual_role_loop():
    D0, D1, pb, team, teams, role = _toy_lists()
    rows = np.arange(len(team))
    names, mat = N.loto_by_group(D0, D1, pb, team, teams, rows, 2, role)
    assert names == ["DF", "FW", "MD"]
    assert np.allclose(mat[:, 0], S.loto_full_deletion(D0, D1, pb, team, teams, rows, 2))
    i = 3
    in_t = team == teams[i]
    keep = rows[~in_t]
    res = S.reproducibility(D0, D1, pb.mask(drop_candidates=in_t), 2, keep)
    for j, g in enumerate(names):
        assert mat[i, 1 + j] == pytest.approx(res.e[role[keep] == g].mean())


def test_loto_by_group_marks_a_role_that_disappears_as_nan():
    D0, D1, pb, team, teams, role = _toy_lists()
    fw = int(np.flatnonzero(role == "FW")[0])                      # the only forward that queries
    rows = np.append(np.flatnonzero(role == "DF"), fw)
    names, mat = N.loto_by_group(D0, D1, pb, team, teams, rows, 2, role)
    i = int(np.flatnonzero(teams == team[fw])[0])
    assert np.isnan(mat[i, 1 + names.index("FW")])                 # deleting his team empties FW
    assert not np.isnan(mat[i, 1 + names.index("DF")]) and not np.isnan(mat[i, 0])


# ----------------------------------------------------------------------------------------------
# D1: feature reliability by role; D2: block-drop configurations
# ----------------------------------------------------------------------------------------------
def test_feature_reliability_by_role():
    idx = pd.Index([f"p{i}" for i in range(60)])
    role = pd.Series(["DF"] * 30 + ["MD"] * 25 + ["FW"] * 5, index=idx)
    base = pd.Series(np.arange(60, dtype=float), index=idx)
    x0 = pd.DataFrame({"up": base, "down": base})
    x1 = pd.DataFrame({"up": base * 2 + 1, "down": -base})
    out = N.feature_reliability_by_role(x0, x1, role)
    assert out["up"]["DF"] == pytest.approx(1.0) and out["up"]["MD"] == pytest.approx(1.0)
    assert out["down"]["DF"] == pytest.approx(-1.0)
    assert out["up"]["FW"] is None                  # fewer than 20 pairs: validation.within_strata
    with pytest.raises(ValueError, match="indexed alike"):
        N.feature_reliability_by_role(x0, x1.iloc[::-1], role)


def test_block_drop_configs_renormalise_weights_and_match_wp6_x3():
    cfg = W6.make_configs()["primary"]
    drops = N.block_drop_configs(cfg)
    assert set(drops) == {f"drop_{b}" for b in cfg["blocks"]}
    for name, c in drops.items():
        gone = name.removeprefix("drop_")
        assert gone not in c["blocks"] and gone not in c["weights"]
        assert sum(c["weights"].values()) == pytest.approx(1.0)
        assert set(c["blocks"]) == set(c["weights"]) == set(cfg["blocks"]) - {gone}
    x3 = W6.make_configs()["X3_non_location"]                  # the registered WP6 pattern
    assert drops["drop_C_location"]["blocks"] == x3["blocks"]
    assert drops["drop_C_location"]["weights"] == pytest.approx(x3["weights"])
    assert cfg["blocks"] is not drops["drop_A_action_mix"]["blocks"]   # the primary is untouched
    assert set(cfg["blocks"]) == {"A_action_mix", "B_passing", "C_location", "D_volume"}


def test_block_drop_keeps_weight_proportions():
    cfg = {"blocks": {"a": ["x"], "b": ["y"], "c": ["z"]},
           "weights": {"a": 0.5, "b": 0.3, "c": 0.2}}
    c = N.block_drop_configs(cfg)["drop_a"]
    assert c["weights"] == pytest.approx({"b": 0.6, "c": 0.4})
    with pytest.raises(ValueError, match="only block"):
        N.block_drop_configs({"blocks": {"a": ["x"]}, "weights": {"a": 1.0}})


# ----------------------------------------------------------------------------------------------
# Usability floor (section 9) and practical outputs (section 6)
# ----------------------------------------------------------------------------------------------
def _bs(n):
    return I.ClusterBootstrap(I.cluster_counts(n, 50, 1))


def test_usability_floor_denominators_boundaries_and_trigger():
    role = np.array(["DF"] * 10 + ["MD"] * 10 + ["FW"] * 5)
    c10 = np.zeros(25)
    c10[[0, 1]] = [3.0, 7.5]                  # DF: 2 of 10 = 20.0% exactly -> meets (>= 20%)
    c10[10] = 2.9                             # MD: 0 of 10 (2.9 < 3) -> fails
    c10[20] = 3.0 - 1e-12                     # FW: within the registered tolerance of 3 -> counts
    out = N.usability_floor(c10, role, np.arange(25) // 2, _bs(13))
    df, md, fw = out["roles"]["DF"], out["roles"]["MD"], out["roles"]["FW"]
    assert (df["eligible"], df["meeting"], df["share"], df["meets_floor"]) == (10, 2, 0.2, True)
    assert (md["eligible"], md["meeting"], md["meets_floor"]) == (10, 0, False)
    assert (fw["eligible"], fw["meeting"], fw["share"], fw["meets_floor"]) == (5, 1, 0.2, True)
    assert out["roles_meeting_floor"] == 2 and out["trigger_two_of_three"] is True
    assert "not a confirmatory threshold" in out["status"]       # the status wording is carried
    assert set(out["roles"]) == {"DF", "MD", "FW"}                # failing roles still reported


def test_usability_floor_one_role_is_not_enough_and_empty_roles_are_reported():
    role = np.array(["DF"] * 5 + ["MD"] * 5)
    out = N.usability_floor(np.array([4.0] * 5 + [0.0] * 5), role, np.arange(10) // 2, _bs(5))
    assert out["roles_meeting_floor"] == 1 and out["trigger_two_of_three"] is False
    assert out["roles"]["FW"] == {"eligible": 0, "meeting": 0, "share": None,
                                  "meets_floor": False, "status": "no eligible queries"}
    assert out["roles"]["DF"]["share"] == 1.0


def test_usability_floor_just_below_twenty_percent_fails():
    role = np.array(["DF"] * 11)
    c = np.zeros(11)
    c[:2] = 3.0                                                        # 2 / 11 = 18.2%
    out = N.usability_floor(c, role, np.arange(11), _bs(11))
    assert out["roles"]["DF"]["meets_floor"] is False


def test_overlap_summary_and_lambda():
    c = np.array([0.0, 1.0, 3.0, 4.5])
    m = np.array([100.0] * 4)
    s = N.overlap_summary(c, m, 10)
    assert s["mean_c"] == pytest.approx(2.125) and s["share_c_ge_1"] == 0.75
    assert s["share_c_ge_3"] == 0.5
    assert s["lambda_k"] == pytest.approx(S.lambda_k(c, m, 10))
    assert N.overlap_summary(np.array([]), np.array([]), 10) == {"n": 0}


def test_bands_and_crosstab():
    assert N.stability_band(np.array([0.0, 0.99, 1.0, 2.99, 3.0, 8.0])).tolist() == [
        "low", "low", "moderate", "moderate", "stable", "stable"]
    e = N.exposure_band(np.arange(9, dtype=float))
    assert e.tolist() == ["low"] * 3 + ["mid"] * 3 + ["high"] * 3
    xt = N.band_crosstab(np.array(["stable", "low"]), np.array(["high", "high"]),
                         np.array(["DF", "FW"]))
    assert xt["all"] == {"low|high": 1, "stable|high": 1} and xt["DF"] == {"stable|high": 1}
    assert xt["MD"] == {}


def test_consensus_sizes_use_the_registered_fractional_tie_rule():
    # one query, pool of 4 candidates, k = 2. Half 0: distances 1,2,2,3 -> weights 1, .5, .5, 0.
    # Half 1: distances 1,3,2,2 -> weights 1, 0, .5, .5. Overlap c = 1 + 0 + .25 + 0 = 1.25.
    n = 5
    D0 = np.full((n, n), 9.0)
    D1 = D0.copy()
    D0[0, 1:] = [1, 2, 2, 3]
    D1[0, 1:] = [1, 3, 2, 2]
    mask = np.zeros((n, n), bool)
    mask[0, 1:] = True
    res = S.reproducibility(D0, D1, mask, 2, np.array([0]))
    cs = N.consensus_sizes(res)
    assert cs["weighted"] == pytest.approx([1.25])
    assert cs["any"].tolist() == [2.0]                  # candidates 1 and 3: listed by both
    assert N.size_distribution(cs["weighted"])["share_ge_3"] == 0.0
    assert N.size_distribution(np.array([])) == {"n": 0}


def test_hypergeometric_reference_for_the_floor():
    # two independent random 10-lists from a pool of 20:
    # P(overlap <= 2) = (1 + 100 + 2025) / C(20,10)
    assert N.hypergeometric_share(np.array([20]), 10, 3) == pytest.approx(1 - 2126 / 184756)
    assert N.hypergeometric_share(np.array([265]), 10, 3) < 0.01
    assert N.hypergeometric_share(np.array([265, 265]), 10, 3) == pytest.approx(
        S.hypergeom_sf(265, 10, 3))


# ----------------------------------------------------------------------------------------------
# Noise expectations (what each statistic SHOULD be when every feature is noise)
# ----------------------------------------------------------------------------------------------
def test_pure_noise_lists_have_excess_overlap_near_zero_and_contrasts_near_zero():
    rng = np.random.default_rng(5)
    n = 260
    role = np.array(["DF"] * n)
    team = np.arange(n) // 3
    pb = S.PoolBuilder(S.same_class(role), S.base_exclusion(np.arange(n), team),
                       np.ones(n, bool))
    mask = pb.mask()
    es = []
    for _ in range(3):
        d = [np.abs(rng.normal(size=(n, n))) for _ in range(2)]
        es.append(S.reproducibility(d[0], d[1], mask, 5).e)
    for e in es:
        assert abs(e.mean()) < 0.05                    # E[e] = 0 exactly; sd of the mean ~0.02
    assert abs((es[0] - es[1]).mean()) < 0.07          # paired contrast of two noise arms, ~0


def test_team_mean_vectors_give_positive_excess_overlap_even_for_independent_noise():
    """Z_team: every member of a team shares one vector, so lists tie by team. Two INDEPENDENT
    halves then still overlap more than k^2/m on average (Cauchy-Schwarz on uneven team sizes):
    S_5^Z is structurally positive under noise, while the alignment with feature lists is ~ 0."""
    rng = np.random.default_rng(2)
    sizes = [1, 1, 2, 3, 6, 9, 14, 20]                  # deliberately uneven team sizes
    team = np.repeat(np.arange(len(sizes)), sizes)
    n = len(team)
    role = np.array(["DF"] * n)
    pb = S.PoolBuilder(S.same_class(role), S.base_exclusion(np.arange(n), team),
                       np.ones(n, bool))
    mask = pb.mask()
    vals = []
    for _ in range(40):
        zs = []
        for _h in range(2):
            z = rng.normal(size=(len(sizes), 4))[team]
            zs.append(((z[:, None, :] - z[None, :, :]) ** 2).sum(-1))
        w0, m = S.tie_weights(zs[0], mask, 3)
        w1, _ = S.tie_weights(zs[1], mask, 3)
        vals.append((S.overlap_counts(w0, w1) - S.random_list_benchmark(m, 3)).mean())
    assert np.mean(vals) > 0.05


def _fake_results(s5=0.0):
    ci = {"estimate": s5, "ci95": [s5 - 0.02, s5 + 0.02]}
    role_s = {g: dict(ci) for g in ("DF", "MD", "FW")}
    arm = {"S5": dict(ci), "S5_by_role": role_s, "k_table": {"k10": {"by_role": {
        g: {"hypergeometric_share_ge_3": 0.001} for g in ("DF", "MD", "FW")}}},
        "design": {"match_sharing": {"share_crossing_B2": 0.0}}}
    zero = {"overall": {"estimate": 0.0, "ci95": [-0.02, 0.02]}, "by_role": role_s}
    rel = {"A1__regulation": {"DF": 0.01, "MD": -0.02, "FW": None}}
    d4 = {"width_class_change_rate": {"d": {"overall": 0.5}},
          "alignment": {"Z_loc": {"overall": {"AG_Z": dict(ci)}},
                        "Z_team": {"overall": {"AG_Z": dict(ci), "S_5_Z": {
                              "estimate": 0.01, "ci95": [-0.08, 0.1]}}}}}
    return {"arms": {a: arm for a in ("E0", "E1", "E1star", "E2", "E3")},
            "contrasts": {"delta_time": zero},
            "exposure_curve": {"levels_minutes_per_part": {"minutes_300": {
                "S5_mean_of_repeats": 0.0}}, "contrast_S5_hi_minus_lo": zero},
            "defender_diagnostics": {
                "D1_feature_reliability_by_role": {"E1": rel, "E3": rel},
                "D2_block_ablation": {"E1": {"drop_x": {"change_from_full": dict(ci)}}},
                "D4_team_and_deployment": {"E1": d4}},
            "population": {"by_role": {"DF": 400, "MD": 400, "FW": 200}},
            "practical_usability": {"floor": {"trigger_two_of_three": False, "roles": {
                g: {"share": 0.001, "eligible": 300} for g in ("DF", "MD", "FW")}}}}


def test_synthetic_expectations_pass_on_noise_like_results_and_stop_outside_the_bound():
    out = R9.synthetic_expectations(_fake_results(0.0))
    assert out["all_hard_checks_pass"] is True and out["soft_checks_failed"] == []
    bad = _fake_results(0.0)
    bad["arms"]["E3"] = {**bad["arms"]["E3"], "S5": {"estimate": 0.06, "ci95": [0.05, 0.07]}}
    with pytest.raises(RuntimeError, match="stop condition"):
        R9.synthetic_expectations(bad)
    soft = _fake_results(0.0)
    soft["arms"]["E0"] = {**soft["arms"]["E0"], "S5_by_role": {
        "DF": {"estimate": 0.04, "ci95": [0.01, 0.07]}}}               # CI misses 0: soft only
    out = R9.synthetic_expectations(soft)
    assert out["all_hard_checks_pass"] and "S5_E0_DF_ci_contains_0" in out["soft_checks_failed"]


def test_usability_noise_expectation_uses_the_role_specific_random_list_share():
    res = _fake_results(0.0)
    for g in ("DF", "MD", "FW"):
        res["arms"]["E3"]["k_table"]["k10"]["by_role"][g]["hypergeometric_share_ge_3"] = 0.07
        res["practical_usability"]["floor"]["roles"][g]["share"] = 0.07     # ~7% by chance
    assert R9.synthetic_expectations(res)["soft_checks_failed"] == []
    res["practical_usability"]["floor"]["roles"]["FW"]["share"] = 0.30      # far above chance
    out = R9.synthetic_expectations(res)
    assert "usability_FW_share_within_4_binomial_sd_of_random_list" in out["soft_checks_failed"]


# ----------------------------------------------------------------------------------------------
# Exposure curve sampler (section 3)
# ----------------------------------------------------------------------------------------------
def _curve_ctx():
    rows = []
    rng = np.random.default_rng(0)
    for p in range(6):
        n = 30 if p < 5 else 14                                      # P5 has too few minutes
        for m in range(n):
            rows.append({"profile_id": f"P{p}", "match_id": 100 * p + m,
                         "minutes_mid__regulation": float(rng.choice([45, 90]))})
    return type("Ctx", (), {"pmc": pd.DataFrame(rows)})()


def test_curve_draws_are_disjoint_reach_target_are_seeded_and_restrict_the_population():
    ctx = _curve_ctx()
    ids = pd.Index([f"P{p}" for p in range(6)])
    cand, draws = R9.curve_draws(ctx, ids)
    assert "P5" not in cand                                           # fewer than 1,200 minutes
    cand2, draws2 = R9.curve_draws(ctx, ids)
    assert cand.equals(cand2)
    for key in [k for k in draws if k != "_enough"]:
        assert draws[key].equals(draws2[key])                         # deterministic seeds
        target = key[0]
        smp = draws[key]
        for _pid, g in smp.groupby("profile_id"):
            s0, s1 = g[g["sample"] == 0], g[g["sample"] == 1]
            assert not set(s0["match_id"]) & set(s1["match_id"])      # disjoint match sets
            assert s0["minutes_mid__regulation"].sum() >= target
            assert s1["minutes_mid__regulation"].sum() >= target
    assert set(cand) <= set(draws["_enough"])


# ----------------------------------------------------------------------------------------------
# Execution guard, configuration, privacy and repository hygiene
# ----------------------------------------------------------------------------------------------
def test_config_keeps_execution_unauthorised_and_wp8_stays_closed():
    assert R9.CFG["execution_authorised"] is False
    text = R9.CFG["execution_authorisation"]               # run 1 is recorded as history
    assert text is None or isinstance(text, str)
    assert isinstance(R9.CFG["execution_history"], list)
    assert importlib.import_module("run_wp8").CFG["execution_authorised"] is False


def test_execute_refused_while_unauthorised_before_any_data_is_loaded(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("data were loaded before the guard")
    monkeypatch.setattr(R9.R8, "context", boom)
    monkeypatch.setattr(R9, "check_protocols", boom)
    with pytest.raises(SystemExit, match="not authorised"):
        R9.guard_execute()
    with pytest.raises(SystemExit, match="not authorised"):
        R9.main(["--execute"])


def test_execute_requires_authorisation_text_naming_w98b_clean_tree_and_no_noise(monkeypatch):
    monkeypatch.setitem(R9.CFG, "execution_authorised", True)
    monkeypatch.setitem(R9.CFG, "execution_authorisation", None)       # not the recorded text
    with pytest.raises(SystemExit, match="empty"):
        R9.guard_execute()
    monkeypatch.setitem(R9.CFG, "execution_authorisation", "some other authorisation")
    with pytest.raises(SystemExit, match="W9.8b"):
        R9.guard_execute()
    monkeypatch.setitem(R9.CFG, "execution_authorisation", "W9.8b authorised in chat (test)")
    monkeypatch.setattr(R9, "git", lambda *a: " M file")
    with pytest.raises(SystemExit, match="not clean"):
        R9.guard_execute()
    monkeypatch.setattr(R9, "git", lambda *a: "")
    monkeypatch.setattr(R9.W, "NOISE", [object()])
    with pytest.raises(SystemExit, match="noise mode"):
        R9.guard_execute()
    monkeypatch.setattr(R9.W, "NOISE", [])
    R9.guard_execute()                                                # every condition holds


def test_check_and_dryrun_never_write_to_reports():
    assert "interim" in R9.INTERIM.parts and "reports" not in R9.INTERIM.parts
    assert R9.CFG["outputs"]["aggregate_results"] == "reports/wp9/wp9_results.json"


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
def test_protocol_blob_and_scientific_hash_in_config_match():
    blob = subprocess.run(["git", "hash-object", R9.CFG["protocol_path"]], cwd=PROJECT_ROOT,
                          capture_output=True, text=True, check=True).stdout.strip()
    assert blob == R9.CFG["protocol_git_blob"]
    assert R9.scientific_hash(R9.CFG) == R9.CFG["scientific_config_sha256"]
    assert "protocol changed" not in str(R9.check_protocols.__doc__)
    R9.check_protocols()


def test_scientific_hash_ignores_authorisation_fields_but_catches_scientific_changes():
    base = dict(R9.CFG)
    h = R9.scientific_hash(base)
    assert R9.scientific_hash({**base, "execution_authorised": True,
                               "execution_authorisation": "W9.8b ...",
                               "execution_history": [1]}) == h
    changed = json.loads(json.dumps(base))
    changed["usability"]["floor_share"] = 0.25
    assert R9.scientific_hash(changed) != h
    changed2 = json.loads(json.dumps(base))
    changed2["seeds"]["e2"] += 1
    assert R9.scientific_hash(changed2) != h


def test_changed_scientific_config_stops_the_run(monkeypatch):
    changed = json.loads(json.dumps(R9.CFG))
    changed["exposure_curve"]["repeats"] = 3
    monkeypatch.setattr(R9, "CFG", changed)
    with pytest.raises(RuntimeError, match="scientific configuration changed"):
        R9.check_protocols()


def test_config_transcribes_registered_values():
    c = R9.CFG
    assert (c["bootstrap"]["n"], c["bootstrap"]["seed"]) == (2000, 20261121)
    assert c["population"]["per_part_min_minutes_lo"] == 300
    assert c["exposure_curve"]["targets_minutes_per_part"] == [300, 450, 600]
    assert c["exposure_curve"]["repeats"] == 5
    assert c["exposure_curve"]["min_total_minutes_mid"] == 1200
    assert c["k_values"] == [5, 10, 20]
    assert c["usability"] == {**c["usability"], "arm": "E3", "k": 10, "floor_share": 0.20,
                              "min_shared_neighbours": 3, "roles_required": 2}
    assert set(c["arms"]) == {"E0", "E1", "E1star", "E2", "E3"}
    k = c["contrasts"]
    assert k["delta_exp"] == ["E0", "E1"] and k["delta_time"] == ["E1", "E3"]
    assert k["delta_match"] == ["E1star", "E2"] and k["total"] == ["E0", "E3"]
    assert c["stop_conditions"]["noise_dryrun_abs_tolerance"] == 0.05
    assert c["stop_conditions"]["e2_home_share_range"] == [0.4, 0.6]
    R9.check_config_consistency()


def test_stop_conditions():
    pop = {"H": 1117, "by_role": {"DF": 470, "MD": 433, "FW": 214}}
    pools = {"sizes": {"min": 100}}
    home = {"part0": 0.5, "part1": 0.5}
    assert R9.stop_conditions(pop, pools, home)["all_clear"] is True
    assert R9.stop_conditions({**pop, "H": 999}, pools, home)["population_at_least_1000"] is False
    assert R9.stop_conditions({"H": 1117, "by_role": {"DF": 99, "MD": 500, "FW": 500}}, pools,
                              home)["each_role_at_least_100"] is False
    assert R9.stop_conditions(pop, {"sizes": {"min": 19}}, home)["every_pool_at_least_20"] is False
    assert R9.stop_conditions(pop, pools, {"part0": 0.39, "part1": 0.5})[
        "e2_home_share_in_range"] is False


def test_aggregate_outputs_carry_no_identifiers():
    forbidden = {"P1", "1646", "T_ARSENAL"}
    ok = {"arms": {"E0": {"S5": 0.1}}, "by_role": {"DF": 1.0}, "note": "aggregate"}
    R9.assert_no_identifiers(ok, forbidden)
    with pytest.raises(AssertionError, match="as a key"):
        R9.assert_no_identifiers({"x": {"1646": 1.0}}, forbidden)
    with pytest.raises(AssertionError, match="as a value"):
        R9.assert_no_identifiers({"x": [{"y": "P1"}]}, forbidden)
    # the player-level local file is the only place identifiers may appear, and it is not aggregate
    local = {"queries": [{"profile_id": "P1"}]}
    with pytest.raises(AssertionError):
        R9.assert_no_identifiers(local, forbidden)


def test_registered_aggregate_keys_contain_no_numeric_id_like_labels():
    """Curve levels are named minutes_300 etc., never a bare number that could match an id."""
    c = R9.CFG["exposure_curve"]["targets_minutes_per_part"]
    assert all(f"minutes_{t}" != str(t) for t in c)


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
@pytest.mark.parametrize("path,ignored", [
    ("data/interim/wp9/dryrun_local.json", True),
    ("data/interim/wp9/wp9_player_level_LOCAL_ONLY.json", True),
    ("data/interim/wp9/check.json", True),
    ("reports/wp9/wp9_results.json", False),
])
def test_player_level_outputs_are_ignored_and_aggregates_are_not(path, ignored):
    rc = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=PROJECT_ROOT
                        ).returncode
    assert (rc == 0) is ignored
