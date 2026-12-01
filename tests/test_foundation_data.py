"""Phase 1.1 checks against the real dataset (marked `data`; skipped when it is absent)."""

import pytest

from fpdna.audit.minutes import period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.foundation import report
from fpdna.foundation.events import (
    STRUCTURAL_END,
    STRUCTURAL_START,
    clean_events,
    placeholder_categories,
)
from fpdna.foundation.player_match import build_player_match
from fpdna.foundation.profiles import build_profiles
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
    return {"ev": ev, "pm": pm, "prof": build_profiles(pm), "apps": apps}


def test_one_row_per_listed_player_match(built):
    pm = built["pm"]
    assert len(pm) == len(built["apps"])
    assert not pm.duplicated(["match_id", "player_id"]).any()
    assert built["prof"]["profile_id"].is_unique


def test_event_reconciliation_with_phase0(built):
    """Phase 1.1 drops exactly the international competitions, nothing else."""
    all_ev = load_all_events()
    dom = all_ev["file_key"].isin(DOMESTIC_LEAGUES)
    assert set(built["ev"]["event_id"]) == set(all_ev.loc[dom, "event_id"])
    assert len(all_ev) - len(built["ev"]) == int((~dom).sum()) == 179_899


def test_counted_events_stay_inside_exposure(built):
    inc = built["pm"][built["pm"]["include_default"]]
    assert inc["n_events_outside_window__actual"].sum() == 0
    assert inc["n_events_outside_window__regulation"].sum() == 0


def test_only_conflict_events_are_uncounted(built):
    ev, pm = built["ev"], built["pm"]
    uncounted = ev["countable"].sum() - pm["n_events__actual"].sum()
    assert uncounted == pm.loc[~pm["include_default"], "n_events_outside_window__actual"].sum()


def test_team_minutes_identity_gaps_are_all_flagged(built):
    ident = report.team_minutes_identity(built["pm"])
    for b in ("regulation", "actual"):
        assert ident[b]["gap_over_0.01_min_without_any_timing_flag"] == 0


def test_structural_placeholder_categories_rederive():
    ev = load_all_events()
    ev = ev.assign(subtype_name=ev["subtype_name"].where(ev["type_name"] != "Offside",
                                                         "Offside"))
    assert placeholder_categories(ev, "start") == set(STRUCTURAL_START)
    assert placeholder_categories(ev, "end") == set(STRUCTURAL_END)


def test_profile_minutes_reconcile(built):
    pm, prof = built["pm"], built["prof"]
    inc = pm[pm["include_default"]]
    for b in ("regulation", "actual"):
        assert prof[f"minutes__{b}"].sum() == pytest.approx(inc[f"minutes__{b}"].sum())


def test_pinned_phase1_1_findings(built):
    flags = built["pm"]["dq_flags"].str.split(",").explode().value_counts()
    assert flags.get("R09", 0) == 8
    assert flags.get("R08", 0) == 41
    assert flags.get("R10c", 0) == 28
    prof = built["prof"]
    eligible = prof["eligible_provisional_900__regulation"] & (prof["role_code"] != "GK")
    assert eligible.sum() == 1506
