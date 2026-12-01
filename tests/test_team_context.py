"""Unit tests for Phase 1.3 team-context helpers (no dataset needed)."""

import numpy as np
import pandas as pd
import pytest

from fpdna.features import team_context as T


def test_loo_team_centre_excludes_own_value():
    v = pd.Series([1.0, 2.0, 3.0, 10.0, 20.0], index=list("abcde"))
    team = pd.Series(["x", "x", "x", "y", "y"], index=list("abcde"))
    c, n = T.loo_team_centre(v, team, min_others=1)
    # a: 1 - mean(2, 3) = -1.5 ; d: 10 - 20 = -10
    assert c["a"] == pytest.approx(-1.5)
    assert c["c"] == pytest.approx(3 - 1.5)
    assert c["d"] == pytest.approx(-10)
    assert n.to_dict() == {"a": 2, "b": 2, "c": 2, "d": 1, "e": 1}


def test_loo_team_centre_min_others_and_missing():
    v = pd.Series([1.0, np.nan, 3.0, 10.0, 20.0], index=list("abcde"))
    team = pd.Series(["x", "x", "x", "y", "y"], index=list("abcde"))
    c, n = T.loo_team_centre(v, team, min_others=2)
    # Missing value is not a teammate; with one usable teammate each, everything is NaN.
    assert c.isna().all()
    assert n["a"] == 1 and n["b"] == 0


def test_loo_differs_from_plain_centring():
    rng = np.random.default_rng(0)
    v = pd.Series(rng.normal(size=12))
    team = pd.Series(np.repeat([0, 1, 2], 4))
    c, _ = T.loo_team_centre(v, team, min_others=1)
    plain = v - v.groupby(team).transform("mean")
    # LOO centring is plain centring scaled by n / (n - 1).
    assert np.allclose(c, plain * 4 / 3)


def test_possession_scale_directions():
    v = pd.Series([10.0, 10.0])
    p = pd.Series([0.6, 0.4])
    att = T.possession_scale(v, p, defending=False)
    dfn = T.possession_scale(v, p, defending=True)
    assert att.tolist() == pytest.approx([10 * 0.5 / 0.6, 10 * 0.5 / 0.4])
    assert dfn.tolist() == pytest.approx([10 * 0.5 / 0.4, 10 * 0.5 / 0.6])
    damp = T.possession_scale(v, p, defending=False, k=0.5)
    assert damp.tolist() == pytest.approx([10 * (0.5 / 0.6) ** 0.5, 10 * (0.5 / 0.4) ** 0.5])
    assert T.possession_scale(v, pd.Series([0.5, 0.5]), defending=True).tolist() == [10, 10]


def test_exposure_weighted_possession():
    pm = pd.DataFrame({"profile_id": ["p", "p", "q"], "match_id": [1, 2, 1],
                       "team_id": [7, 7, 8], "minutes_mid__regulation": [90.0, 30.0, 0.0]})
    pos = pd.DataFrame({"match_id": [1, 2, 1], "team_id": [7, 7, 8], "ps": [0.6, 0.4, 0.4]})
    w = T.exposure_weighted_possession(pm, pos, "ps", ["profile_id"])
    assert w["p"] == pytest.approx((0.6 * 90 + 0.4 * 30) / 120)
    assert "q" not in w.index  # zero exposure carries no weight


def test_removed_r2_detects_what_is_removed():
    rng = np.random.default_rng(1)
    x = pd.Series(rng.normal(size=200))
    noise = pd.Series(rng.normal(size=200))
    raw = x + noise
    variant = raw - 2 * x  # removes a component that is exactly a function of x
    assert T.removed_r2(raw, variant, x.to_frame("x")) == pytest.approx(1.0)
    variant2 = raw - noise  # removes something unrelated to x
    assert T.removed_r2(raw, variant2, x.to_frame("x")) < 0.1
    assert np.isnan(T.removed_r2(raw, raw, x.to_frame("x")))


def test_within_role_matrix_and_flags():
    rng = np.random.default_rng(2)
    n = 90
    a = rng.normal(size=n)
    df = pd.DataFrame({"a": a, "b": a + 0.01 * rng.normal(size=n), "c": rng.normal(size=n)})
    role = pd.Series(np.repeat(["DF", "MD", "FW"], 30))
    m = T.within_role_matrix(df, role)
    assert m.loc["a", "b"] > 0.99 and abs(m.loc["a", "c"]) < 0.5
    assert np.allclose(m.to_numpy(), m.to_numpy().T)
    flags = T.flag_pairs(m, 0.8)
    assert [(x, y) for x, y, _ in flags] == [("a", "b")]


def test_nearest_role():
    depth = pd.Series([-20.0, -18.0, -16.0, 0.0, 1.0, 2.0, -15.0, 15.0, 16.0, 3.0])
    role = pd.Series(["DF"] * 3 + ["MD"] * 4 + ["FW"] * 3)
    # DF median -18, MD median 0.5, FW median 15: the MD at -15 sits nearer DF and the FW at
    # 3 nearer MD.
    near = T.nearest_role(depth, role)
    assert near[6] == "DF" and near[9] == "MD"
    assert (near != role).sum() == 2
    assert np.isnan(T.nearest_role(pd.Series([np.nan, 1.0, 2.0]),
                                   pd.Series(["DF", "DF", "MD"]))[0])
