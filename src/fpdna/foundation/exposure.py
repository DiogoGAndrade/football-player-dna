"""Phase 1.2a: unrecorded-substitute classification and interval-valued exposure.

Nothing here modifies the Phase 1.1 columns; it adds columns next to them so the two
treatments can be compared.

Unrecorded substitutes (bench players with countable events but no substitution record that
R09 could pair) are classified from observable evidence only:

* ``probable_missing_substitution``: the team still had a free substitution slot
  (fewer than MAX_SUBSTITUTIONS records), the player has at least 2 events, and at least one
  teammate recorded as playing to full time has no event after the player's first event (a
  compatible replaced player).
* ``probable_misattribution``: the team had already used every slot, every recorded incoming
  substitute has events (the records look internally consistent), and the player has exactly
  one event.
* ``ambiguous``: anything else, for example a single event while a slot was free.

No event is ever reassigned. Events of ``probable_misattribution`` and ``ambiguous`` players are
flagged as attribution-suspect and left out of primary player numerators.

Exposure is an interval [lo, hi] per player-match and basis, built from interval-valued
boundary times:

* substitution time tau: from max(recorded - tol, last event of the replaced player) to
  min(recorded + tol, first event of the incoming player); the two players share one tau, so
  their minutes can never sum to more than the slot's duration.
* red card: from max(recorded - tol, the player's last event) to recorded + tol.
* unrecorded substitute: entry between the earliest last event among compatible replaced
  candidates and the player's own first event; candidates' exits between their last event and
  full time.
* when record and events contradict each other beyond the tolerance, only bounds valid under
  either source are kept, the upper bound falls back to the physical limit (match length),
  and the interval is marked unreliable.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpdna.audit.minutes import CLOCK_START, NOMINAL_LENGTH, MatchClock
from fpdna.foundation.timebase import BASES, col

MAX_SUBSTITUTIONS = 3  # 2017/18 top-five domestic leagues; no extra time in league matches.
# Foul subtypes that do not require being on the pitch (e.g. dissent from the bench).
OFF_PITCH_FOUL_SUBTYPES = ("Out of game foul", "Protest")
CARD_TAGS = (1701, 1702, 1703)
THRESHOLDS = (600.0, 900.0, 1500.0)
STATUS = ("certainly_eligible", "certainly_ineligible", "uncertain", "unresolved")


def nominal_clamped(period: pd.Series, event_sec: pd.Series) -> pd.Series:
    """Elapsed nominal minutes, with stoppage-time events placed at the period's end."""
    cap = period.map(NOMINAL_LENGTH).astype(float)
    return period.map(CLOCK_START).astype(float) + np.minimum(event_sec / 60.0, cap)


def event_extents(ev: pd.DataFrame) -> pd.DataFrame:
    c = ev[ev["countable"]].assign(t_nom=lambda d: nominal_clamped(d["period"], d["event_sec"]))
    g = c.groupby(["match_id", "player_id"])
    return pd.DataFrame({
        "first__actual": g["t_actual"].min(), "last__actual": g["t_actual"].max(),
        "first__regulation": g["t_nom"].min(), "last__regulation": g["t_nom"].max(),
    }).reset_index()


def _off_pitch_disciplinary(ev: pd.DataFrame) -> set[tuple[int, int]]:
    """Player-matches whose countable events are all card-carrying off-pitch fouls."""
    c = ev[ev["countable"]]
    ok = (c["type_name"] == "Foul") & c["subtype_name"].isin(OFF_PITCH_FOUL_SUBTYPES) \
        & c["tags"].map(lambda t: any(x in t for x in CARD_TAGS))
    allok = ok.groupby([c["match_id"], c["player_id"]]).all()
    return set(allok.index[allok])


def classify_unrecorded(pm: pd.DataFrame, substitutions: pd.DataFrame,
                        ev: pd.DataFrame) -> pd.DataFrame:
    """One row per unrecorded substitute with its class and the evidence behind it.

    Order of the rules: off-pitch disciplinary, probable missing substitution, probable
    misattribution, ambiguous.
    """
    orphan = pm["dq_flags"].str.split(",").map(lambda v: "R08" in v)
    off_pitch = _off_pitch_disciplinary(ev)
    rows = []
    for (mid, tid), o in pm[orphan].groupby(["match_id", "team_id"]):
        g = pm[(pm["match_id"] == mid) & (pm["team_id"] == tid)]
        subs = substitutions[(substitutions["match_id"] == mid)
                             & (substitutions["team_id"] == tid)]
        recorded = len(subs)
        ins = g[g["start_source"].isin(["substitution_record", "r09_paired_record"])]
        silent = int((ins["n_events_total"] == 0).sum())
        full = g[(g["end_reason"] == "full_time") & (g["minutes__actual"] > 0)
                 & ~g.index.isin(o.index)]
        last = full["last_actual"].fillna(full["start_effective__actual"])
        for r in o.itertuples():
            cand = int((last <= r.first_actual).sum())
            free = MAX_SUBSTITUTIONS - recorded
            if (mid, r.player_id) in off_pitch:
                cls = "off_pitch_disciplinary"
            elif free >= len(o) and r.n_events_total >= 2 and cand >= 1:
                cls = "probable_missing_substitution"
            elif free <= 0 and silent == 0 and r.n_events_total == 1:
                cls = "probable_misattribution"
            else:
                cls = "ambiguous"
            rows.append({"match_id": mid, "team_id": tid, "player_id": r.player_id,
                         "unrecorded_class": cls, "recorded_substitutions": recorded,
                         "free_slots": free, "unrecorded_in_team_match": len(o),
                         "recorded_incoming_without_events": silent,
                         "n_events": int(r.n_events_total), "compatible_candidates": cand})
    return pd.DataFrame(rows)


def flag_suspect_events(ev: pd.DataFrame, classes: pd.DataFrame) -> pd.DataFrame:
    """Flag (never reassign) events of unrecorded players that are not trusted as on-pitch.

    * ``dq_attribution_suspect``: events of probable-misattribution and ambiguous players.
    * ``dq_off_pitch_event``: card-carrying off-pitch fouls of players who did not play.
    Both are kept in the table and left out of ``countable_primary`` (on-pitch actions).
    """
    def keys(kinds):
        s = classes[classes["unrecorded_class"].isin(kinds)]
        return set(zip(s["match_id"], s["player_id"], strict=True))

    sus = keys(["probable_misattribution", "ambiguous"])
    off = keys(["off_pitch_disciplinary"])
    ev = ev.copy()
    mp = list(zip(ev["match_id"], ev["player_id"], strict=True))
    ev["dq_attribution_suspect"] = [k in sus for k in mp]
    ev["dq_off_pitch_event"] = [k in off for k in mp]
    ev["countable_primary"] = ev["countable"] & ~ev["dq_attribution_suspect"] \
        & ~ev["dq_off_pitch_event"]
    return ev


def exposure_bounds(pm: pd.DataFrame, ev: pd.DataFrame, substitutions: pd.DataFrame,
                    lengths: pd.DataFrame, classes: pd.DataFrame,
                    tolerance: float, red_tolerance: float | None = None) -> pd.DataFrame:
    """Add [lo, hi] minutes per basis, a reliability flag and the exposure class.

    ``tolerance`` is the substitution-time half-width; ``red_tolerance`` the red-card one
    (defaults to ``tolerance``). Both are provisional modelling assumptions (research log,
    2026-11-11), not measured recording errors.
    """
    red_tol = tolerance if red_tolerance is None else red_tolerance
    pm = pm.merge(event_extents(ev), on=["match_id", "player_id"], how="left")
    cls = classes.set_index(["match_id", "player_id"])["unrecorded_class"]
    key = list(zip(pm["match_id"], pm["player_id"], strict=True))
    pm["unrecorded_class"] = [cls.get(k) for k in key]
    clocks = {mid: MatchClock(row.to_dict()) for mid, row in lengths.iterrows()}
    idx = {k: i for i, k in enumerate(key)}
    n = len(pm)
    T = {b: pm[col("match_minutes", b)].to_numpy(float) for b in BASES}
    # Boundary intervals; default: starters [0,0], full time [T,T].
    s_lo = {b: np.zeros(n) for b in BASES}
    s_hi = {b: np.zeros(n) for b in BASES}
    e_lo = {b: T[b].copy() for b in BASES}
    e_hi = {b: T[b].copy() for b in BASES}
    reliable = np.ones(n, dtype=bool)
    exposure_class = np.full(n, "exact", dtype=object)
    first = {b: pm[f"first__{b}"].to_numpy(float) for b in BASES}
    last = {b: pm[f"last__{b}"].to_numpy(float) for b in BASES}
    unused = (pm["status"] == "bench").to_numpy() & (pm["start_source"] == "not_used").to_numpy()
    for b in BASES:
        s_lo[b][unused] = s_hi[b][unused] = e_lo[b][unused] = e_hi[b][unused] = 0.0

    def tau(mid, minute):
        a, nom = clocks[mid].elapsed(minute)
        return {"actual": a, "regulation": nom}

    # Substitutions (including R09-paired ones; playerIn = 0 unpaired leaves no incoming row).
    r09 = pm[pm["start_source"] == "r09_paired_record"]
    r09_by = {(m, t): g.sort_values("first_actual") for (m, t), g in
              r09.groupby(["match_id", "team_id"])}
    for (mid, tid), subs in substitutions.groupby(["match_id", "team_id"]):
        if mid not in clocks:
            continue
        zero_in = iter(r09_by.get((mid, tid), pd.DataFrame()).itertuples()) \
            if (mid, tid) in r09_by else iter(())
        for s in subs.sort_values("minute").itertuples():
            out_i = idx.get((mid, s.player_out))
            in_pid = s.player_in
            if in_pid == 0:
                nxt = next(zero_in, None)
                in_pid = nxt.player_id if nxt is not None else None
            in_i = idx.get((mid, in_pid)) if in_pid is not None else None
            m_e = tau(mid, s.minute)
            conflict = False
            for b in BASES:
                lo = m_e[b] - tolerance
                hi = m_e[b] + tolerance
                if out_i is not None and not np.isnan(last[b][out_i]):
                    lo = max(lo, last[b][out_i])
                if in_i is not None and not np.isnan(first[b][in_i]):
                    hi = min(hi, first[b][in_i])
                lo, hi = max(lo, 0.0), min(hi, T[b][out_i if out_i is not None else in_i])
                if lo > hi + 1e-9:
                    conflict = True
                    lo_safe = max(0.0, m_e[b] - tolerance)
                    if out_i is not None:
                        e_lo[b][out_i], e_hi[b][out_i] = lo_safe, T[b][out_i]
                    if in_i is not None:
                        s_lo[b][in_i] = 0.0
                        s_hi[b][in_i] = T[b][in_i]
                else:
                    if out_i is not None:
                        e_lo[b][out_i], e_hi[b][out_i] = lo, hi
                    if in_i is not None:
                        s_lo[b][in_i], s_hi[b][in_i] = lo, hi
            for i in (out_i, in_i):
                if i is None:
                    continue
                if conflict:
                    reliable[i] = False
                    exposure_class[i] = "record_event_conflict"
                elif exposure_class[i] == "exact":
                    exposure_class[i] = "substitution_interval"

    # Red cards.
    off_pitch = (pm["unrecorded_class"] == "off_pitch_disciplinary").to_numpy()
    on_pitch = ((pm["minutes__actual"] > 0).to_numpy()
                | pm["unrecorded_class"].notna().to_numpy()) & ~off_pitch
    for i in np.flatnonzero(pm["red_card_minute"].notna().to_numpy() & on_pitch):
        mid = pm.at[i, "match_id"]
        m_e = tau(mid, pm.at[i, "red_card_minute"])
        if m_e["actual"] < s_lo["actual"][i]:  # card before entry: shown on the bench
            continue
        exit_is_full_time = e_hi["actual"][i] >= T["actual"][i] - 1e-9
        if not exit_is_full_time and m_e["actual"] >= e_lo["actual"][i]:
            continue  # already substituted before the card (card shown off the pitch)
        conflict = False
        prior_conflict = exposure_class[i] == "record_event_conflict"
        for b in BASES:
            lo = m_e[b] - red_tol
            if not np.isnan(last[b][i]):
                lo = max(lo, last[b][i])
            hi = min(m_e[b] + red_tol, T[b][i])
            if lo > hi + 1e-9:
                conflict = True
                lo, hi = max(0.0, m_e[b] - red_tol), T[b][i]
            if prior_conflict:  # sources already disagree: keep the union of hypotheses
                e_lo[b][i] = min(e_lo[b][i], max(0.0, lo))
                e_hi[b][i] = max(e_hi[b][i], hi)
            else:
                e_lo[b][i], e_hi[b][i] = max(0.0, lo), hi
        if conflict or prior_conflict:
            reliable[i] = False
            exposure_class[i] = "record_event_conflict"
        elif exposure_class[i] in ("exact", "substitution_interval"):
            exposure_class[i] = "red_card_interval"

    # Unrecorded substitutes and their compatible replaced candidates.
    for i in np.flatnonzero(off_pitch):  # did not play: exactly zero minutes
        for b in BASES:
            s_lo[b][i] = s_hi[b][i] = e_lo[b][i] = e_hi[b][i] = 0.0
        exposure_class[i] = "unrecorded_off_pitch_disciplinary"
    for (mid, tid), o in classes[classes["unrecorded_class"] != "off_pitch_disciplinary"] \
            .groupby(["match_id", "team_id"]):
        g = pm[(pm["match_id"] == mid) & (pm["team_id"] == tid)]
        orph = [idx[(mid, p)] for p in o["player_id"]]
        full = g[(g["end_reason"] == "full_time") & (g["minutes__actual"] > 0)
                 & ~g.index.isin(orph)]
        first_orphan = min(first["actual"][i] for i in orph)
        # Same rule as classify_unrecorded: last event (or entry time if no events) at or
        # before the unrecorded substitute's first event.
        last_or_entry = full["last_actual"].fillna(full["start_effective__actual"])
        cand = [i for i, v in last_or_entry.items() if v <= first_orphan]
        for b in BASES:
            cand_last = [last[b][i] if not np.isnan(last[b][i]) else s_hi[b][i] for i in cand]
            for i in cand:
                e_lo[b][i] = last[b][i] if not np.isnan(last[b][i]) else s_hi[b][i]
                e_hi[b][i] = T[b][i]
            for i, c in zip(orph, o["unrecorded_class"], strict=True):
                earliest = min(cand_last) if cand_last else None
                s_lo[b][i] = earliest if earliest is not None else 0.0
                if c == "probable_missing_substitution":
                    s_hi[b][i] = first[b][i]
                else:  # may not have played at all
                    s_hi[b][i] = T[b][i]
        for i in cand:
            exposure_class[i] = "possible_replaced_player"
        for i, c in zip(orph, o["unrecorded_class"], strict=True):
            exposure_class[i] = f"unrecorded_{c}"
            if not cand:
                reliable[i] = False

    for b in BASES:
        lo = np.maximum(0.0, e_lo[b] - s_hi[b])
        hi = np.maximum(0.0, e_hi[b] - s_lo[b])
        pm[col("minutes_lo", b)] = np.minimum(lo, hi)
        pm[col("minutes_hi", b)] = hi
    pm["exposure_reliable"] = reliable
    pm["exposure_class"] = exposure_class
    return pm


def primary_counts(pm: pd.DataFrame, ev: pd.DataFrame) -> pd.DataFrame:
    """All of a player's countable events (minus suspect ones), on each basis.

    With interval exposure the window no longer filters a player's own events: an attributed
    event is evidence that the player was on the pitch.
    """
    c = ev[ev["countable_primary"]]
    g = c.groupby(["match_id", "player_id"])
    agg = pd.DataFrame({
        col("n_events_primary", "actual"): g.size(),
        col("n_events_primary", "regulation"): g["in_regulation"].sum(),
        col("n_open_play_primary", "actual"): g["open_play"].sum(),
        col("n_open_play_primary", "regulation"): (c["open_play"] & c["in_regulation"])
        .groupby([c["match_id"], c["player_id"]]).sum(),
    }).reset_index()
    pm = pm.merge(agg, on=["match_id", "player_id"], how="left")
    for cname in agg.columns[2:]:
        pm[cname] = pm[cname].fillna(0).astype(int)
    # Player-matches whose events are not trusted for rates: record/event conflicts and
    # attribution-suspect players. Their exposure still counts toward eligibility bounds.
    suspect = pm["unrecorded_class"].isin(["probable_misattribution", "ambiguous"])
    pm["in_primary_rates"] = ~suspect & (pm["exposure_class"] != "record_event_conflict")
    return pm


def eligibility_status(lo: pd.Series, hi: pd.Series, any_unreliable: pd.Series,
                       threshold: float) -> pd.Series:
    """certainly_eligible / certainly_ineligible / uncertain / unresolved."""
    return pd.Series(np.select(
        [lo >= threshold, hi < threshold, any_unreliable],
        ["certainly_eligible", "certainly_ineligible", "unresolved"], default="uncertain"),
        index=lo.index)


def profile_bounds(pm: pd.DataFrame) -> pd.DataFrame:
    """Eligibility bounds (all player-matches) and rate exposure (primary rows only)."""
    keys = ["player_id", "league", "competition_id", "season_id"]
    g = pm.groupby(keys)
    out = pd.DataFrame({
        "any_unreliable_exposure": g["exposure_reliable"].agg(lambda s: not s.all()),
        "n_uncertain_player_matches": g.apply(
            lambda d: int((d[col("minutes_hi", "actual")] - d[col("minutes_lo", "actual")]
                           > 1e-9).sum()), include_groups=False),
    })
    for b in BASES:
        out[col("minutes_lo", b)] = g[col("minutes_lo", b)].sum()
        out[col("minutes_hi", b)] = g[col("minutes_hi", b)].sum()
    prim = pm[pm["in_primary_rates"]].groupby(keys)
    for b in BASES:
        out[col("rate_minutes_lo", b)] = prim[col("minutes_lo", b)].sum()
        out[col("rate_minutes_hi", b)] = prim[col("minutes_hi", b)].sum()
        out[col("n_events_primary", b)] = prim[col("n_events_primary", b)].sum()
        out[col("n_open_play_primary", b)] = prim[col("n_open_play_primary", b)].sum()
    out = out.reset_index()
    for b in BASES:
        for t in THRESHOLDS:
            out[f"eligibility_{int(t)}__{b}"] = eligibility_status(
                out[col("minutes_lo", b)], out[col("minutes_hi", b)],
                out["any_unreliable_exposure"], t)
    return out
