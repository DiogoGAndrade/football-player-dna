"""Unit tests for Phase 1.2b feature definitions and validation helpers (no dataset needed)."""

import numpy as np
import pandas as pd
import pytest
from foundation_fixtures import ev

from fpdna.features import validation as V
from fpdna.features.compute import FEATURES, aggregate, by_id, compute
from fpdna.features.counts import after_own_set_piece, indicators, player_match_counts
from fpdna.foundation.events import clean_events
from fpdna.foundation.exposure import flag_suspect_events

LENGTHS = pd.DataFrame({"1H": [46.0], "2H": [48.0], "E1": [np.nan], "E2": [np.nan]},
                       index=pd.Index([1], name="match_id"))


def _events():
    m = 60
    rows = [
        ev(1, 7, 10, "1H", 1 * m, x=40, y=50, end_x=60, end_y=50),          # 0 forward, prog
        ev(1, 7, 10, "1H", 2 * m, x=20, y=50, end_x=60, end_y=50),          # 1 forward, long
        ev(1, 7, 10, "1H", 3 * m, subtype="Cross", x=90, y=90, end_x=0, end_y=0),  # 2 cross
        ev(1, 7, 10, "1H", 4 * m, subtype="Head pass"),                      # 3
        ev(1, 7, 10, "1H", 5 * m, "Duel", "Ground attacking duel"),          # 4 take-on
        ev(1, 7, 10, "1H", 6 * m, "Duel", "Ground defending duel"),          # 5 defensive
        ev(1, 7, 10, "1H", 7 * m, "Others on the ball", "Clearance"),        # 6 defensive
        ev(1, 7, 10, "1H", 8 * m, tags=(1801, 1401)),                        # 7 pass + intercept
        ev(1, 7, 10, "1H", 9 * m, "Shot", "Shot", x=90, y=50, tags=(1801,)),  # 8 shot in box
        ev(1, 7, 10, "1H", 10 * m, "Free Kick", "Corner", x=100, y=100),     # 9 set piece
        ev(1, 7, 10, "1H", 10 * m + 3, x=95, y=60, end_x=90, end_y=50),      # 10 3 s later
        ev(1, 7, 10, "1H", 12 * m, "Foul", "Foul", n_pos=1, tags=()),        # 11 discipline
        ev(1, 7, 10, "2H", 47 * m, x=50, y=10, end_x=55, end_y=10),          # 12 stoppage
    ]
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def built():
    e = clean_events(_events(), LENGTHS)
    e = flag_suspect_events(e, pd.DataFrame(columns=["match_id", "player_id",
                                                     "unrecorded_class"]))
    return e


def test_indicators(built):
    ind = indicators(built)
    # Default fixture passes run 50 -> 60 in x (dx = 10, forward); event 10 goes backward.
    assert list(ind.index[ind["forward"]]) == [0, 1, 3, 7]
    assert list(ind.index[ind["long"]]) == [1]
    assert list(ind.index[ind["progressive"]]) == [0]
    assert ind.loc[2, "cross"] and not ind.loc[2, "nc_pass_coord"]   # crosses excluded (rev 2)
    assert ind.loc[4, "take_on"] and ind.loc[4, "duel"]
    assert ind.loc[5, "defensive"] and ind.loc[6, "defensive"]
    assert ind.loc[7, "defensive"] and ind.loc[7, "pass"]            # documented overlap
    assert ind.loc[8, "shot"] and ind.loc[8, "box"] and ind.loc[8, "shot_on_target"]
    assert ind.loc[9, "sp_corner"] and not ind.loc[9, "act"]         # set piece kept apart
    assert ind.loc[11, "foul"] and not ind.loc[11, "act"]
    assert ind.loc[0, "pass_acc_num"] and ind.loc[0, "pass_acc_den"]  # performance kept apart


def test_set_piece_window(built):
    w5 = after_own_set_piece(built, 5)
    assert w5.loc[10] and not w5.loc[8]
    assert not after_own_set_piece(built, 0).any()
    ind5 = indicators(built, 5)
    assert not ind5.loc[10, "act"] and indicators(built).loc[10, "act"]


def test_counts_on_both_bases(built):
    c = player_match_counts(built).iloc[0]
    assert c["act__actual"] == c["act__regulation"] + 1        # one stoppage-time pass
    assert c["pass__actual"] == 7 and c["pass__regulation"] == 6
    assert c["cross__regulation"] == 1 and c["sp_corner__regulation"] == 1


def test_compute_shares_and_rates():
    counts = pd.DataFrame({
        f"{k}__{b}": [v] for b in ("regulation", "actual")
        for k, v in {"pass": 40, "act": 100, "take_on": 5, "carry": 1, "shot": 2,
                     "defensive": 10, "aerial": 3, "forward": 10, "nc_pass_coord": 25,
                     "long": 5, "high": 4, "cross": 2, "smart": 1, "progressive": 6,
                     "final_third_entry": 3, "head": 2, "box": 4, "act_coord": 100,
                     "left": 50, "pass_acc_num": 30, "pass_acc_den": 40, "duel_won": 3,
                     "duel_outcome": 6, "key_pass": 1, "shot_on_target": 1, "sp_corner": 0,
                     "sp_free_kick": 0, "sp_throw_in": 0, "sp_penalty": 0, "foul": 1}.items()})
    for b in ("regulation", "actual"):
        counts[f"minutes_lo__{b}"], counts[f"minutes_hi__{b}"] = 85.0, 95.0
        counts[f"minutes_mid__{b}"] = 90.0
    f = compute(counts).iloc[0]
    assert f["A1__regulation"] == pytest.approx(0.4)
    assert f["B1__regulation"] == pytest.approx(10 / 25)
    assert f["D1__regulation"] == pytest.approx(100.0)
    assert f["D1_lo__regulation"] <= f["D1__regulation"] <= f["D1_hi__regulation"]
    g = compute(counts, d_min=30).iloc[0]
    assert np.isnan(g["B1__regulation"])               # 25 coordinate-complete passes < 30
    assert g["A1__regulation"] == pytest.approx(0.4)   # 100 actions >= 30


def test_feature_registry_separates_roles():
    roles = {f.fid: f.role for f in FEATURES}
    assert {roles[k] for k in ("E1", "E2", "E3", "E4")} == {"performance"}
    assert all(roles[k] == "set_piece" for k in ("F1", "F2", "F3", "F4"))
    assert roles["G1"] == "discipline"
    assert not any(f.role == "style" and f.fid.startswith(("E", "F", "G")) for f in FEATURES)
    assert by_id("B1").denominator == "nc_pass_coord"


def test_aggregate_adds_midpoint():
    df = pd.DataFrame({"g": [1, 1], "x__regulation": [1, 2], "x__actual": [1, 2],
                       "minutes_lo__regulation": [10.0, 20.0],
                       "minutes_hi__regulation": [12.0, 22.0],
                       "minutes_lo__actual": [10.0, 20.0], "minutes_hi__actual": [12.0, 22.0]})
    a = aggregate(df, ["g"]).iloc[0]
    assert a["minutes_mid__regulation"] == pytest.approx(32.0)


# --- aggregation correctness (bincount) -------------------------------------------------------

def _multi_player_events():
    """Two matches, three players, interleaved rows, plus an unattributed event."""
    m = 60
    rows = [
        ev(1, 7, 10, "1H", 1 * m), ev(1, 7, 11, "1H", 2 * m), ev(1, 7, 10, "2H", 47 * m),
        ev(1, 7, 11, "2H", 5 * m, "Duel", "Air duel"), ev(1, 8, 0, "1H", 3 * m, "Duel",
                                                         "Ground defending duel"),
        ev(2, 7, 10, "1H", 4 * m, "Shot", "Shot", x=90, y=50),
        ev(2, 7, 12, "1H", 5 * m, subtype="Cross", x=90, y=10, end_x=0, end_y=0),
        ev(2, 7, 10, "2H", 6 * m, "Free Kick", "Corner", x=100, y=0),
        ev(2, 7, 12, "2H", 7 * m, tags=(1802,)),
    ]
    lengths = pd.DataFrame({"1H": [46.0, 45.0], "2H": [48.0, 46.0], "E1": [np.nan] * 2,
                            "E2": [np.nan] * 2}, index=pd.Index([1, 2], name="match_id"))
    e = clean_events(pd.DataFrame(rows), lengths)
    return flag_suspect_events(e, pd.DataFrame(columns=["match_id", "player_id",
                                                        "unrecorded_class"]))


def test_bincount_matches_groupby_by_key():
    e = _multi_player_events()
    c = player_match_counts(e).set_index(["match_id", "player_id"]).sort_index()
    ind = indicators(e)
    for b, mask in (("regulation", e["in_regulation"]), ("actual", pd.Series(True,
                                                                             index=e.index))):
        g = ind[mask].groupby([e.loc[mask, "match_id"], e.loc[mask, "player_id"]]).sum()
        g.columns = [f"{k}__{b}" for k in g.columns]
        g = g.reindex(c.index, fill_value=0)
        pd.testing.assert_frame_equal(c[g.columns].astype(int), g.astype(int),
                                      check_names=False)
    assert set(c.index) == set(zip(e["match_id"], e["player_id"], strict=True))
    assert c.loc[(2, 12), "cross__actual"] == 1 and c.loc[(2, 12), "nc_pass_coord__actual"] == 1


def test_counts_reconcile_with_source_events():
    e = _multi_player_events()
    c = player_match_counts(e)
    ind = indicators(e)
    for name in ind.columns:
        assert c[f"{name}__actual"].sum() == int(ind[name].sum())
        assert c[f"{name}__regulation"].sum() == int((ind[name] & e["in_regulation"]).sum())
        assert (c[f"{name}__regulation"] <= c[f"{name}__actual"]).all()
    # The unattributed duel is never counted as a player action.
    assert c.loc[c["player_id"] == 0, "act__actual"].sum() == 0


def test_tag_flags_do_not_change_indicators():
    from fpdna.features.counts import add_tag_flags
    e = _multi_player_events()
    pd.testing.assert_frame_equal(indicators(e), indicators(add_tag_flags(e)))


def test_season_totals_equal_sum_of_player_matches():
    e = _multi_player_events()
    c = player_match_counts(e)
    for b in ("regulation", "actual"):
        c[f"minutes_lo__{b}"], c[f"minutes_hi__{b}"] = 80.0, 90.0
    season = aggregate(c.drop(columns=["match_id"]), ["player_id"])
    for col in [k for k in c.columns if k.endswith("__actual") and not k.startswith("minutes")]:
        assert season[col].sum() == c[col].sum()
    assert season.loc[10, "minutes_mid__regulation"] == pytest.approx(2 * 85.0)


def test_missing_values_propagate():
    e = _multi_player_events()
    c = player_match_counts(e)
    for b in ("regulation", "actual"):
        c[f"minutes_lo__{b}"] = c[f"minutes_hi__{b}"] = c[f"minutes_mid__{b}"] = 0.0
    f = compute(c)
    unattributed = f[c["player_id"] == 0]
    assert unattributed["A1__regulation"].isna().all()   # no actions -> share undefined
    assert f["D1__regulation"].isna().all()              # no exposure -> rate undefined


# --- validation helpers -----------------------------------------------------------------------

def test_within_strata_and_residualize():
    rng = np.random.default_rng(0)
    n = 200
    role = pd.Series(np.repeat(["DF", "FW"], n // 2))
    true = pd.Series(rng.normal(size=n)) + np.where(role == "FW", 10, 0)
    a = true + rng.normal(scale=0.5, size=n)
    b = true + rng.normal(scale=0.5, size=n)
    pooled = V.spearman(a, b)
    within = V.within_strata(a, b, role)
    assert pooled > within  # the role offset inflates pooled reliability
    X = pd.DataFrame({"loc": np.where(role == "FW", 1.0, 0.0)})
    res = V.residualize(a, X)
    assert abs(res.groupby(role).mean()).max() < 1e-9


def test_icc1():
    g = pd.Series(np.repeat([1, 2, 3, 4], 5))
    assert V.icc1(pd.Series(np.repeat([1.0, 2.0, 3.0, 4.0], 5)) + 0 * g, g) == pytest.approx(1.0)
    rng = np.random.default_rng(1)
    assert abs(V.icc1(pd.Series(rng.normal(size=2000)), pd.Series(np.repeat(range(100), 20)))) \
        < 0.05


def test_disjoint_minute_samples():
    m = pd.DataFrame({"profile_id": ["p"] * 30, "match_id": range(30),
                      "minutes_mid__regulation": [90.0] * 30})
    s = V.disjoint_minute_samples(m, 900, np.random.default_rng(2))
    a = set(s.loc[s["sample"] == 0, "match_id"])
    b = set(s.loc[s["sample"] == 1, "match_id"])
    assert not (a & b)
    assert s.groupby("sample")["minutes_mid__regulation"].sum().min() >= 900
    assert V.disjoint_minute_samples(m.head(15), 900, np.random.default_rng(2)).empty
