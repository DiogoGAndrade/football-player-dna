"""Phase 1.2a checks against the real dataset (marked `data`; skipped when it is absent)."""

import pytest

from fpdna.audit.minutes import period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.foundation import context
from fpdna.foundation.events import clean_events
from fpdna.foundation.exposure import (
    classify_unrecorded,
    exposure_bounds,
    flag_suspect_events,
    primary_counts,
    profile_bounds,
)
from fpdna.foundation.player_match import build_player_match
from fpdna.paths import raw_dir

pytestmark = [
    pytest.mark.data,
    pytest.mark.skipif(not (raw_dir() / "provenance.json").exists(),
                       reason="raw data not downloaded (run scripts/download_data.py)"),
]


@pytest.fixture(scope="module")
def built():
    events = load_all_events(DOMESTIC_LEAGUES)
    mt = load_matches()
    m = mt["matches"][mt["matches"]["file_key"].isin(DOMESTIC_LEAGUES)]
    ids = set(m["match_id"])
    apps = mt["appearances"][mt["appearances"]["match_id"].isin(ids)]
    subs = mt["substitutions"][mt["substitutions"]["match_id"].isin(ids)]
    tms = mt["team_matches"][mt["team_matches"]["match_id"].isin(ids)]
    lengths = period_lengths(events)
    ev = clean_events(events, lengths)
    pm = build_player_match(ev, apps, subs, lengths, m, tms, load_players())
    cls = classify_unrecorded(pm, subs, ev)
    ev = flag_suspect_events(ev, cls)
    pmb = primary_counts(exposure_bounds(pm, ev, subs, lengths, cls, 2.0), ev)
    return {"ev": ev, "pm": pmb, "cls": cls, "raw": events}


def test_pinned_classification(built):
    counts = built["cls"]["unrecorded_class"].value_counts().to_dict()
    assert counts == {"probable_missing_substitution": 22, "off_pitch_disciplinary": 16,
                      "ambiguous": 3}


def test_original_events_untouched(built):
    ev, raw = built["ev"], built["raw"]
    assert len(ev) == len(raw)
    merged = raw[["event_id", "player_id", "event_sec"]].merge(
        ev[["event_id", "player_id", "event_sec"]], on="event_id", suffixes=("", "_c"))
    assert (merged["player_id"] == merged["player_id_c"]).all()
    assert (merged["event_sec"] == merged["event_sec_c"]).all()


def test_bounds_ordered_and_simultaneous_player_constraint(built):
    pm = built["pm"]
    for b in ("regulation", "actual"):
        assert (pm[f"minutes_lo__{b}"] <= pm[f"minutes_hi__{b}"] + 1e-9).all()
        g = pm.groupby(["match_id", "team_id"])
        T = g[f"match_minutes__{b}"].first()
        assert (g[f"minutes_lo__{b}"].sum() <= 11 * T + 1e-6).all()
        red = g["red_card_minute"].apply(lambda s: s.notna().any())
        orph = g["unrecorded_class"].apply(lambda s: s.notna().any())
        clean = ~red & ~orph
        assert (g[f"minutes_hi__{b}"].sum()[clean] >= 11 * T[clean] - 1e-6).all()


def test_phase1_1_points_outside_bounds_are_explained(built):
    """Only substitution overlaps (<= the 2-minute tolerance) and off-pitch players exceed hi."""
    pm = built["pm"]
    above = pm["minutes__actual"] > pm["minutes_hi__actual"] + 1e-6
    cls = pm.loc[above, "exposure_class"]
    assert set(cls) <= {"substitution_interval", "unrecorded_off_pitch_disciplinary"}
    sub = above & (pm["exposure_class"] == "substitution_interval")
    assert (pm.loc[sub, "minutes__actual"] - pm.loc[sub, "minutes_hi__actual"]).max() <= 2.0
    assert (pm["minutes__actual"] < pm["minutes_lo__actual"] - 1e-6).sum() == 0


def test_profile_status_partition(built):
    pb = profile_bounds(built["pm"])
    s = pb["eligibility_900__regulation"]
    assert set(s.unique()) <= {"certainly_eligible", "certainly_ineligible", "uncertain",
                               "unresolved"}
    assert (pb.loc[s == "certainly_eligible", "minutes_lo__regulation"] >= 900).all()
    assert (pb.loc[s == "certainly_ineligible", "minutes_hi__regulation"] < 900).all()


def test_possession_estimates_are_consistent(built):
    pos = context.possession_estimates(built["ev"])
    assert context.check_shares_sum_to_one(pos) < 1e-9
    assert len(pos) == 2 * built["pm"]["match_id"].nunique()
