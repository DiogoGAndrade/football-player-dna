"""Reconstruct minutes played per player and match from line-ups, substitutions and cards.

Conventions, each checked against the event stream in the Phase 0 audit:

* Substitution and card ``minute`` values are on a running match clock where the second half
  starts at 45, extra time at 90 and 105, and stoppage time continues past 45/90 (e.g. 94).
* A substitution recorded at minute 46 is a half-time change: it takes effect at the start of
  the second half.
* Period length is taken as the timestamp of the last event in that period, so "actual"
  minutes include stoppage time. "Nominal" minutes cap each period at 45 (or 15 in extra time),
  the convention behind most published per-90 figures.
* The penalty shoot-out period (``P``) is not playing time and is excluded.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PLAY_PERIODS = ("1H", "2H", "E1", "E2")
NOMINAL_LENGTH = {"1H": 45.0, "2H": 45.0, "E1": 15.0, "E2": 15.0}
CLOCK_START = {"1H": 0.0, "2H": 45.0, "E1": 90.0, "E2": 105.0}


def is_regulation_event(period: pd.Series, event_sec: pd.Series) -> pd.Series:
    """True for events inside regulation time of a playing period (not stoppage time).

    This is the numerator that matches *nominal* exposure. Pair all in-play events with
    *actual* exposure instead; never mix the two.
    """
    cap = period.map(NOMINAL_LENGTH).astype(float) * 60.0
    return event_sec.astype(float).le(cap) & period.isin(PLAY_PERIODS)


def period_lengths(events: pd.DataFrame) -> pd.DataFrame:
    """Per match, the length in minutes of each played period (last event timestamp)."""
    ev = events[events["period"].isin(PLAY_PERIODS)]
    lengths = ev.groupby(["match_id", "period"])["event_sec"].max().div(60).unstack()
    return lengths.reindex(columns=list(PLAY_PERIODS))


def clock_to_period(minute: float, has_extra_time: bool) -> tuple[str, float]:
    """Map a recorded clock minute to (period, minutes into that period)."""
    if minute <= 45:
        return "1H", float(minute)
    if minute <= 46:
        return "2H", 0.0  # half-time change
    if minute <= 90 or not has_extra_time:
        return "2H", float(minute) - 45.0
    if minute <= 105:
        return "E1", float(minute) - 90.0
    return "E2", float(minute) - 105.0


class MatchClock:
    """Converts clock minutes to elapsed actual and nominal minutes for one match."""

    def __init__(self, lengths: dict[str, float]):
        self.periods = [p for p in PLAY_PERIODS if p in lengths and not np.isnan(lengths[p])]
        self.lengths = {p: float(lengths[p]) for p in self.periods}
        self.has_extra_time = "E1" in self.periods
        self.start_actual, self.start_nominal = {}, {}
        acc_a = acc_n = 0.0
        for p in self.periods:
            self.start_actual[p], self.start_nominal[p] = acc_a, acc_n
            acc_a += self.lengths[p]
            acc_n += NOMINAL_LENGTH[p]
        self.total_actual, self.total_nominal = acc_a, acc_n

    def elapsed(self, minute: float) -> tuple[float, float]:
        period, offset = clock_to_period(minute, self.has_extra_time)
        if period not in self.lengths:  # e.g. a clock minute in a period with no events
            return self.total_actual, self.total_nominal
        offset = max(0.0, offset)
        actual = self.start_actual[period] + min(offset, self.lengths[period])
        nominal = self.start_nominal[period] + min(offset, NOMINAL_LENGTH[period])
        return actual, nominal

    def event_elapsed(self, period: str, event_sec: float) -> float:
        return self.start_actual[period] + event_sec / 60.0


def reconstruct_minutes(appearances: pd.DataFrame, substitutions: pd.DataFrame,
                        lengths: pd.DataFrame) -> pd.DataFrame:
    """One row per player listed in a match (starters and bench) with minutes played.

    ``appearances`` needs match_id, team_id, player_id, status ('starter'/'bench'), red_cards
    (clock minute of a red card, 0 if none). ``substitutions`` needs match_id, team_id,
    player_in, player_out, minute.
    """
    subs_by_match = {mid: g for mid, g in substitutions.groupby("match_id")}
    rows = []
    for mid, apps in appearances.groupby("match_id", sort=False):
        clock = MatchClock(lengths.loc[mid].to_dict())
        subs = subs_by_match.get(mid)
        sub_in, sub_out = {}, {}
        if subs is not None:
            for s in subs.itertuples(index=False):
                sub_in[(s.team_id, s.player_in)] = s.minute
                sub_out[(s.team_id, s.player_out)] = s.minute
        for a in apps.itertuples(index=False):
            key = (a.team_id, a.player_id)
            on_pitch = a.status == "starter" or key in sub_in
            start_a = start_n = 0.0
            end_a, end_n = clock.total_actual, clock.total_nominal
            end_reason = "full_time"
            red = a.red_cards
            if not on_pitch:
                start_a = start_n = end_a = end_n = 0.0
                end_reason = "unused"
            else:
                if key in sub_in and a.status != "starter":
                    start_a, start_n = clock.elapsed(sub_in[key])
                if key in sub_out:
                    end_a, end_n = clock.elapsed(sub_out[key])
                    end_reason = "subbed_off"
                if red is not None and not np.isnan(red) and red > 0:
                    ra, rn = clock.elapsed(red)
                    if ra < end_a:
                        end_a, end_n, end_reason = ra, rn, "sent_off"
            rows.append({
                "match_id": mid, "team_id": a.team_id, "player_id": a.player_id,
                "status": a.status, "start_actual": start_a, "end_actual": end_a,
                "start_nominal": start_n, "end_nominal": end_n,
                "minutes_actual": max(0.0, end_a - start_a),
                "minutes_nominal": max(0.0, end_n - start_n),
                "end_reason": end_reason,
                "sub_in_minute": sub_in.get(key) if a.status != "starter" else None,
                "sub_out_minute": sub_out.get(key),
                "red_card_minute": red if (red is not None and not np.isnan(red) and red > 0)
                else None,
                "match_minutes_actual": clock.total_actual,
                "match_minutes_nominal": clock.total_nominal,
            })
    return pd.DataFrame(rows)


def events_outside_interval(events: pd.DataFrame, minutes: pd.DataFrame,
                            lengths: pd.DataFrame, tolerance: float = 2.0) -> pd.DataFrame:
    """Events by a player that fall outside their reconstructed on-pitch interval.

    The tolerance (minutes) absorbs the one-minute resolution of substitution times.
    """
    ev = events[(events["player_id"] != 0) & events["period"].isin(PLAY_PERIODS)]
    starts = {}
    for mid, row in lengths.iterrows():
        clock = MatchClock(row.to_dict())
        starts[mid] = clock.start_actual
    offset = np.array([starts[m].get(p, np.nan) for m, p in zip(ev["match_id"], ev["period"],
                                                                 strict=True)])
    ev = ev.assign(elapsed=offset + ev["event_sec"].to_numpy() / 60.0)
    merged = ev.merge(minutes[["match_id", "player_id", "start_actual", "end_actual"]],
                      on=["match_id", "player_id"], how="left")
    outside = (merged["elapsed"] < merged["start_actual"] - tolerance) | (
        merged["elapsed"] > merged["end_actual"] + tolerance) | merged["start_actual"].isna()
    return merged[outside]
