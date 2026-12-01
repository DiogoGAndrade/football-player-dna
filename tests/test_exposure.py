"""Unit tests for Phase 1.2a: classification, attribution flags, exposure bounds, context."""

import numpy as np
import pandas as pd
import pytest
from exposure_fixtures import (
    LENGTHS,
    appearances,
    events,
    matches,
    players,
    substitutions,
    team_matches,
)

from fpdna.foundation import context
from fpdna.foundation.events import clean_events
from fpdna.foundation.exposure import (
    classify_unrecorded,
    eligibility_status,
    exposure_bounds,
    flag_suspect_events,
    primary_counts,
    profile_bounds,
)
from fpdna.foundation.player_match import build_player_match


@pytest.fixture(scope="module")
def built():
    raw = events()
    raw_copy = raw.copy(deep=True)
    ev = clean_events(raw, LENGTHS)
    subs = substitutions()
    pm = build_player_match(ev, appearances(), subs, LENGTHS, matches(), team_matches(),
                            players())
    cls = classify_unrecorded(pm, subs, ev)
    ev2 = flag_suspect_events(ev, cls)
    pmb = primary_counts(exposure_bounds(pm, ev2, subs, LENGTHS, cls, 2.0), ev2)
    return {"raw": raw, "raw_copy": raw_copy, "ev": ev2, "cls": cls.set_index("player_id"),
            "pm": pmb.set_index("player_id", drop=False)}


def b(row, basis):
    return (row[f"minutes_lo__{basis}"], row[f"minutes_hi__{basis}"])


# --- classification -------------------------------------------------------------------------

def test_classes(built):
    cls = built["cls"]["unrecorded_class"]
    assert cls[114] == "off_pitch_disciplinary"
    assert cls[213] == "probable_missing_substitution"
    assert cls[314] == "probable_misattribution"
    assert cls[414] == "ambiguous"  # a free slot, but a single event


def test_events_are_flagged_never_reassigned(built):
    pd.testing.assert_frame_equal(built["raw"], built["raw_copy"])
    ev = built["ev"]
    off = ev[ev["player_id"] == 114]
    assert off["dq_off_pitch_event"].all() and not off["countable_primary"].any()
    sus = ev[ev["player_id"] == 314]
    assert sus["dq_attribution_suspect"].all() and not sus["countable_primary"].any()
    assert len(sus) == 1  # still attributed to the same player
    ok = ev[ev["player_id"] == 213]
    assert ok["countable_primary"].all()


# --- exposure bounds ------------------------------------------------------------------------

def test_substitution_interval_shared_by_both_players(built):
    pm = built["pm"]
    # tau in [max(61-2, 60), min(61+2, 62)] = [60, 62] on the actual axis.
    assert b(pm.loc[101], "actual") == pytest.approx((60.0, 62.0))
    assert b(pm.loc[111], "actual") == pytest.approx((32.0, 34.0))
    assert b(pm.loc[101], "regulation") == pytest.approx((59.0, 61.0))
    assert b(pm.loc[111], "regulation") == pytest.approx((29.0, 31.0))
    # The pair never exceeds the slot: lo sum <= T <= hi sum.
    lo = pm.loc[101, "minutes_lo__actual"] + pm.loc[111, "minutes_lo__actual"]
    hi = pm.loc[101, "minutes_hi__actual"] + pm.loc[111, "minutes_hi__actual"]
    assert lo <= 94.0 + 1e-9 <= hi + 1e-9


def test_conflict_keeps_bounds_valid_under_either_source(built):
    pm = built["pm"]
    r = pm.loc[102]
    assert r["exposure_class"] == "record_event_conflict" and not r["exposure_reliable"]
    assert b(r, "actual") == pytest.approx((69.0, 94.0))
    assert not pm.loc[112, "exposure_reliable"]
    assert pm.loc[112, "minutes_lo__actual"] == 0.0
    assert not r["in_primary_rates"]


def test_red_card_interval(built):
    r = built["pm"].loc[104]
    assert r["exposure_class"] == "red_card_interval"
    assert b(r, "actual") == pytest.approx((70.5, 73.0))


def test_off_pitch_player_has_zero_minutes(built):
    r = built["pm"].loc[114]
    assert b(r, "actual") == (0.0, 0.0) and b(r, "regulation") == (0.0, 0.0)
    assert r["exposure_reliable"]


def test_missing_substitution_bounds(built):
    pm = built["pm"]
    # Entry between the earliest candidate's last event (20) and own first event (66).
    assert b(pm.loc[213], "actual") == pytest.approx((94.0 - 66.0, 94.0 - 20.0))
    assert pm.loc[203, "exposure_class"] == "possible_replaced_player"
    assert b(pm.loc[203], "actual") == pytest.approx((20.0, 94.0))
    assert pm.loc[204, "exposure_class"] == "exact"  # active after the entry: not replaced


def test_misattribution_and_ambiguous_lower_bound_zero(built):
    pm = built["pm"]
    assert pm.loc[314, "minutes_lo__actual"] == 0.0
    assert pm.loc[414, "minutes_lo__actual"] == 0.0
    assert not pm.loc[314, "in_primary_rates"] and not pm.loc[414, "in_primary_rates"]


def test_bounds_are_ordered(built):
    pm = built["pm"]
    for basis in ("actual", "regulation"):
        assert (pm[f"minutes_lo__{basis}"] <= pm[f"minutes_hi__{basis}"] + 1e-9).all()


def test_primary_counts_exclude_suspect_and_off_pitch(built):
    pm = built["pm"]
    assert pm.loc[114, "n_events_primary__actual"] == 0
    assert pm.loc[314, "n_events_primary__actual"] == 0
    assert pm.loc[213, "n_events_primary__actual"] == 3


# --- eligibility --------------------------------------------------------------------------

def test_eligibility_status_rules():
    lo = pd.Series([950.0, 100.0, 880.0, 880.0])
    hi = pd.Series([990.0, 800.0, 920.0, 920.0])
    unrel = pd.Series([False, False, False, True])
    s = eligibility_status(lo, hi, unrel, 900.0)
    assert list(s) == ["certainly_eligible", "certainly_ineligible", "uncertain", "unresolved"]
    # An unreliable component does not matter when the lower bound already decides it.
    s2 = eligibility_status(pd.Series([950.0]), pd.Series([2000.0]), pd.Series([True]), 900.0)
    assert s2.iloc[0] == "certainly_eligible"


def test_profile_bounds_columns(built):
    pb = profile_bounds(built["pm"].reset_index(drop=True))
    for c in ("minutes_lo__regulation", "minutes_hi__actual", "eligibility_900__regulation",
              "any_unreliable_exposure", "rate_minutes_lo__actual"):
        assert c in pb.columns
    assert (pb["minutes_lo__regulation"] <= pb["minutes_hi__regulation"] + 1e-9).all()


# --- possession --------------------------------------------------------------------------

def test_possession_shares_sum_to_one(built):
    pos = context.possession_estimates(built["ev"])
    assert context.check_shares_sum_to_one(pos) < 1e-12
    row = pos[(pos["match_id"] == 10) & (pos["team_id"] == 1)].iloc[0]
    # Match 10: team 1 makes 12 passes (101, 111, 102, 105 twice; 112, 103, 113, 104 once);
    # team 2 makes 9. The off-pitch foul is not a pass.
    assert row["pass_share__actual"] == pytest.approx(12 / 21)
    assert np.isfinite(row["on_ball_share__regulation"])
