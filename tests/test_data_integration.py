"""Validation checks against the real downloaded files. Skipped when data/raw is absent.

These pin the Phase 0 findings so a re-download or a code change that breaks them fails loudly.
"""

import pytest

from fpdna.audit import checks
from fpdna.audit.minutes import events_outside_interval, period_lengths, reconstruct_minutes
from fpdna.data.download import verify
from fpdna.data.load import load_all_events, load_matches, load_players
from fpdna.data.sources import required_sources
from fpdna.paths import raw_dir

pytestmark = [
    pytest.mark.data,
    pytest.mark.skipif(not (raw_dir() / "provenance.json").exists(),
                       reason="raw data not downloaded (run scripts/download_data.py)"),
]


@pytest.fixture(scope="module")
def data():
    mt = load_matches()
    return {"events": load_all_events(), "players": load_players(), **mt}


def test_downloads_match_pinned_checksums():
    for src in required_sources():
        verify(raw_dir() / "downloads" / src.filename, src)


def test_counts_reproduce_paper_table1(data):
    ev, m, ap = data["events"], data["matches"], data["appearances"]
    for key, paper in checks.PAPER_TABLE1.items():
        assert (m["file_key"] == key).sum() == paper["matches"], key
        assert (ev["file_key"] == key).sum() == paper["events"], key
        listed = ap[(ap["file_key"] == key) & (ap["player_id"] != 0)]["player_id"].nunique()
        assert listed == paper["players"], key


def test_referential_integrity(data):
    r = checks.event_integrity(data["events"], data["matches"], data["team_matches"],
                               data["appearances"], data["players"],
                               data["events"][["team_id"]].drop_duplicates())
    assert r["duplicate_event_ids"] == 0
    assert r["event_matches_missing_from_matches"] == 0
    assert r["matches_without_events"] == 0
    assert r["event_team_not_in_match"] == 0
    assert r["event_players_missing_from_players_json"] == 0
    assert r["event_player_matches_not_in_lineup_or_bench"] == 0
    assert r["event_player_team_differs_from_lineup_team"] == 0


def test_every_team_match_has_eleven_starters(data):
    assert (data["team_matches"]["n_lineup"] == 11).all()


def test_minutes_reconstruction_agrees_with_events(data):
    ev = data["events"]
    lengths = period_lengths(ev)
    mins = reconstruct_minutes(data["appearances"], data["substitutions"], lengths)
    outside = events_outside_interval(ev, mins, lengths)
    attributed = ((ev["player_id"] != 0) & ev["period"].isin(["1H", "2H", "E1", "E2"])).sum()
    assert len(outside) / attributed < 0.001
    played = mins[mins["minutes_actual"] > 0]
    assert (played["minutes_nominal"] <= 120 + 1e-9).all()
