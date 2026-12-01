"""Phase 1.2b invariants on the real dataset (marked `data`; skipped when it is absent)."""

import pandas as pd
import pytest

from fpdna.audit.minutes import period_lengths
from fpdna.data.load import DOMESTIC_LEAGUES, load_all_events, load_matches, load_players
from fpdna.features.compute import FEATURES, GRID_FEATURES, aggregate, compute
from fpdna.features.counts import GRIDS, player_match_counts
from fpdna.foundation.events import clean_events
from fpdna.foundation.exposure import classify_unrecorded, flag_suspect_events
from fpdna.foundation.player_match import build_player_match
from fpdna.paths import raw_dir

pytestmark = [
    pytest.mark.data,
    pytest.mark.skipif(not (raw_dir() / "provenance.json").exists(),
                       reason="raw data not downloaded (run scripts/download_data.py)"),
]


@pytest.fixture(scope="module")
def counts():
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
    ev = flag_suspect_events(ev, classify_unrecorded(pm, subs, ev))
    return {"ev": ev, "c": player_match_counts(ev)}


def test_count_invariants(counts):
    c = counts["c"]
    for b in ("regulation", "actual"):
        assert (c[f"nc_pass_coord__{b}"] <= c[f"pass__{b}"] - c[f"cross__{b}"]).all()
        assert (c[f"pass__{b}"] <= c[f"act__{b}"]).all()
        for g, (nx, ny) in GRIDS.items():
            cells = [f"grid{g}_{i}{j}__{b}" for i in range(nx) for j in range(ny)]
            assert (c[cells].sum(axis=1) == c[f"act_coord__{b}"]).all()
    assert (c["act__regulation"] <= c["act__actual"]).all()


def test_off_pitch_and_suspect_events_never_counted(counts):
    ev, c = counts["ev"], counts["c"]
    excluded = ev[ev["dq_off_pitch_event"] | ev["dq_attribution_suspect"]]
    assert len(excluded) == 24  # 16 off-pitch + 8 attribution-suspect (Phase 1.2a)
    keys = excluded[["match_id", "player_id"]].drop_duplicates()
    sub = c.merge(keys, on=["match_id", "player_id"])
    assert (sub["foul__actual"] == 0).all() and (sub["act__actual"] == 0).all()


def test_shares_in_unit_interval(counts):
    c = counts["c"].copy()
    for b in ("regulation", "actual"):
        c[f"minutes_lo__{b}"] = c[f"minutes_hi__{b}"] = 90.0
    agg = aggregate(c.drop(columns=["match_id"]), ["player_id"])
    f = compute(agg, tuple(x for x in FEATURES if x.kind == "share")
                + GRID_FEATURES["6x4"])
    vals = f.to_numpy(dtype=float)
    finite = vals[~pd.isna(vals)]  # NaN = denominator of zero, which is allowed
    assert finite.size > 0 and finite.min() >= 0 and finite.max() <= 1


def test_performance_never_in_style_numerators():
    style_counts = {f.numerator for f in FEATURES if f.role == "style"} | \
        {f.denominator for f in FEATURES if f.role == "style" and f.denominator}
    performance = {"pass_acc_num", "pass_acc_den", "duel_won", "duel_outcome", "key_pass",
                   "shot_on_target"}
    assert not (style_counts & performance)
    assert isinstance(pd.__version__, str)
