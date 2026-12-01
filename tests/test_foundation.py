"""Unit tests for the Phase 1.1 foundation (synthetic data, no dataset needed)."""

import numpy as np
import pandas as pd
import pytest
from foundation_fixtures import (
    LENGTHS,
    appearances,
    events,
    matches,
    players,
    substitutions,
    team_matches,
)

from fpdna.foundation.events import clean_events
from fpdna.foundation.player_match import build_player_match
from fpdna.foundation.profiles import build_profiles, profile_id
from fpdna.foundation.rules import RULE_IDS, RULES
from fpdna.foundation.timebase import BasisMismatchError, basis_of, col, per90


@pytest.fixture(scope="module")
def built():
    raw = events()
    raw_copy = raw.copy(deep=True)
    ev = clean_events(raw, LENGTHS)
    pm = build_player_match(ev, appearances(), substitutions(), LENGTHS, matches(),
                            team_matches(), players())
    return {"raw": raw, "raw_copy": raw_copy, "ev": ev, "pm": pm.set_index("player_id",
                                                                           drop=False)}


# --- time bases ---------------------------------------------------------------------------

def test_basis_naming_and_guard():
    assert col("minutes", "regulation") == "minutes__regulation"
    assert basis_of("n_events__actual") == "actual"
    with pytest.raises(ValueError):
        col("minutes", "stoppage")
    with pytest.raises(BasisMismatchError):
        basis_of("minutes")
    df = pd.DataFrame({"n__actual": [9, 1], "m__regulation": [90.0, 0.0],
                       "m__actual": [90.0, 0.0]})
    with pytest.raises(BasisMismatchError):
        per90(df, "n__actual", "m__regulation")
    r = per90(df, "n__actual", "m__actual")
    assert r.iloc[0] == pytest.approx(9.0)
    assert np.isnan(r.iloc[1])  # zero exposure gives NaN, not infinity


def test_rule_register_is_unique():
    assert len(RULE_IDS) == len(set(RULE_IDS)) == len(RULES)


# --- event rules --------------------------------------------------------------------------

def test_originals_are_never_modified(built):
    pd.testing.assert_frame_equal(built["raw"], built["raw_copy"])
    ev = built["ev"]
    for c in ("x", "y", "end_x", "end_y", "event_sec", "player_id", "subtype_name"):
        assert c in ev.columns


def test_r01_keeps_lowest_id(built):
    ev = built["ev"]
    dup = ev[ev["dq_r01_duplicate"]]
    assert list(dup["event_id"]) == [9999]
    assert not dup["countable"].any()


def test_r02_clips_clean_copy_only(built):
    ev = built["ev"]
    row = ev[ev["dq_r02_out_of_range"]].iloc[0]
    assert (row["x"], row["y"]) == (-1, 101)
    assert (row["x_clean"], row["y_clean"]) == (0, 100)


def test_r04_placeholders(built):
    ev = built["ev"]
    shot = ev[(ev["type_name"] == "Shot") & (ev["period"] == "1H")].iloc[0]
    assert shot["dq_r04a_end"] and np.isnan(shot["end_x_clean"]) and shot["end_x"] == 100
    cross = ev[ev["subtype_name"] == "Cross"].iloc[0]
    assert cross["dq_r04b_end"] and np.isnan(cross["end_y_clean"])
    corner = ev[ev["subtype_name"] == "Corner"].iloc[0]
    assert not corner["dq_r04b_start"] and corner["x_clean"] == 100


def test_r03_r05_r06_r07(built):
    ev = built["ev"]
    off = ev[ev["type_name"] == "Offside"].iloc[0]
    assert off["dq_r05_offside_subtype"] and off["subtype_clean"] == "Offside"
    assert off["dq_r03_single_position"]
    assert pd.isna(off["subtype_name"])
    shootout = ev[ev["period"] == "P"].iloc[0]
    assert shootout["dq_r06_shootout"] and not shootout["countable"]
    assert ev.loc[ev["player_id"] == 0, "dq_r07_unattributed"].all()
    assert not ev.loc[ev["player_id"] == 0, "countable"].any()


def test_time_placement_and_open_play(built):
    ev = built["ev"]
    stoppage = ev[(ev["player_id"] == 10) & (ev["period"] == "2H")].iloc[0]
    assert stoppage["t_actual"] == pytest.approx(46 + 47)
    assert not stoppage["in_regulation"] and np.isnan(stoppage["t_nominal"])
    reg = ev[(ev["player_id"] == 20) & (ev["event_sec"] == 30 * 60)].iloc[0]
    assert reg["t_actual"] == pytest.approx(76.0) and reg["t_nominal"] == pytest.approx(75.0)
    corner = ev[ev["subtype_name"] == "Corner"].iloc[0]
    assert corner["countable"] and not corner["open_play"]


# --- player-match rules -------------------------------------------------------------------

def test_starter_both_bases(built):
    r = built["pm"].loc[10]
    r = r[r["match_id"] == 1].iloc[0]
    assert r["minutes__regulation"] == pytest.approx(90.0)
    assert r["minutes__actual"] == pytest.approx(94.0)
    # 10:00 pass and 20:00 corner are regulation; the 2H 47:00 pass is stoppage time.
    assert r["n_events__regulation"] == 2 and r["n_events__actual"] == 3
    assert r["n_open_play__regulation"] == 1 and r["n_open_play__actual"] == 2


def test_r10_precision_extends_window_and_flags(built):
    r = built["pm"].loc[20]
    assert "R10p" in r["dq_flags"] and r["include_default"]
    assert r["start_recorded__actual"] == pytest.approx(61.0)
    assert r["start_effective__actual"] == pytest.approx(60.5)
    assert r["start_effective__regulation"] == pytest.approx(59.5)
    assert r["minutes__regulation"] == pytest.approx(30.5)
    assert r["n_events__actual"] == 2 and r["n_events_outside_window__actual"] == 0


def test_r10_conflict_is_flagged_not_repaired(built):
    r = built["pm"].loc[21]
    assert "R10c" in r["dq_flags"] and not r["include_default"]
    assert r["start_effective__actual"] == r["start_recorded__actual"] == pytest.approx(71.0)
    assert r["n_events_outside_window__actual"] == 1  # the event is kept, not moved
    assert r["minutes_r10c_extended__actual"] == pytest.approx(94.0 - 56.0)


def test_r09_pairs_zero_player_in(built):
    r = built["pm"].loc[23]
    assert "R09" in r["dq_flags"] and r["start_source"] == "r09_paired_record"
    assert r["start_effective__actual"] == pytest.approx(81.0)
    assert r["minutes__regulation"] == pytest.approx(10.0)


def test_r08_lower_bound_and_team_flag(built):
    pm = built["pm"]
    r = pm.loc[31]
    assert "R08" in r["dq_flags"] and r["start_source"] == "r08_first_event"
    assert r["start_effective__actual"] == pytest.approx(66.0)
    assert r["start_effective__regulation"] == pytest.approx(65.0)
    assert "R08t" in pm.loc[30, "dq_flags"]


def test_r12_missing_player_record(built):
    assert "R12" in built["pm"].loc[32, "dq_flags"]


def test_no_counted_event_outside_its_exposure(built):
    pm = built["pm"]
    inc = pm[pm["include_default"]]
    assert inc["n_events_outside_window__actual"].sum() == 0
    assert inc["n_events_outside_window__regulation"].sum() == 0


def test_unused_player_has_zero_minutes(built):
    r = built["pm"].loc[32]
    assert r["minutes__actual"] == 0 and r["minutes__regulation"] == 0


# --- profiles -----------------------------------------------------------------------------

def test_profiles_per_league_and_identity(built):
    prof = build_profiles(built["pm"].reset_index(drop=True)).set_index("profile_id")
    p_it, p_es = profile_id(10, 524, 181248), profile_id(10, 795, 181144)
    assert p_it in prof.index and p_es in prof.index
    assert prof.loc[p_it, "multi_league_player"] and prof.loc[p_es, "multi_league_player"]
    assert prof.loc[p_it, "player_id"] == prof.loc[p_es, "player_id"] == 10
    # R10c player-match is excluded from aggregation and its minutes are reported.
    p21 = prof.loc[profile_id(21, 524, 181248)] if profile_id(21, 524, 181248) in prof.index \
        else None
    assert p21 is None or p21["minutes__actual"] == 0
    pm = built["pm"]
    expected = pm[(pm["player_id"] == 10) & (pm["match_id"] == 1)]["minutes__regulation"].sum()
    assert prof.loc[p_it, "minutes__regulation"] == pytest.approx(expected)
    assert not prof.loc[p_it, "eligible_provisional_900__regulation"]
