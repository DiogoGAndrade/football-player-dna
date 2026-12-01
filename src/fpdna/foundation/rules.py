"""Register of data-quality rules applied in Phase 1.1.

Every rule flags records; none deletes or moves them. Defaults and sensitivity variants follow
the Phase 1 plan (PR #2), with the resolutions recorded in reports/phase1_1_data_foundation.md
where the plan was underspecified.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    rule_id: str
    level: str  # "event", "player_match" or "team_match"
    issue: str
    default: str
    sensitivity: str


RULES: tuple[Rule, ...] = (
    Rule("R01", "event", "Event duplicates another event's content (ids differ)",
         "Keep the lowest event id; flag the others and exclude them from counts",
         "Keep both"),
    Rule("R02", "event", "Coordinate outside [0, 100]",
         "Keep the original; clean coordinate clipped to [0, 100]", "Set to missing"),
    Rule("R03", "event", "Only one position recorded",
         "End position missing (no imputation)", "None"),
    Rule("R04a", "event",
         "Structural placeholder: coordinate category is always (0,0) or (100,100)",
         "Keep the original; clean coordinate missing for the whole category", "None"),
    Rule("R04b", "event",
         "Individual placeholder: exact (0,0) or (100,100) outside structural categories "
         "(corner-kick starts exempt)",
         "Keep the original; clean coordinate missing", "Keep the coordinate"),
    Rule("R05", "event", "Offside without a subtype",
         "Clean subtype 'Offside'; original kept", "None"),
    Rule("R06", "event", "Penalty shoot-out period", "Not playing time; excluded from counts",
         "None"),
    Rule("R07", "event", "No player attributed (playerId 0)",
         "Excluded from player counts; kept for team-level use", "Duel-free feature set "
         "(Phase 1.5)"),
    Rule("R08", "player_match",
         "Bench player with events but no substitution record (and no R09 pairing)",
         "Minutes start at the first event, floored to the minute (lower bound); the "
         "team-match is flagged because the replaced teammate is unknown",
         "Exclude the team-match from aggregation"),
    # Phase 1.2a split of R08 (see exposure.classify_unrecorded and docs/research_log.md).
    Rule("R08-OP", "player_match",
         "Unrecorded bench player whose only events are carded off-pitch fouls "
         "('Out of game foul' / 'Protest')",
         "Did not play: exposure exactly [0, 0]; events kept, flagged dq_off_pitch_event, "
         "excluded from on-pitch counts. Never creates playing time.", "None"),
    Rule("R08-MS", "player_match",
         "Probable missing substitution record (free slot, >= 2 events, compatible replaced "
         "teammate)",
         "Entry bounded between the earliest compatible teammate's last event and own first "
         "event; possible replaced players get exit bounds", "Phase 1.1 lower-bound point"),
    Rule("R08-MA", "player_match",
         "Probable misattribution (no free slot, consistent records, exactly one event)",
         "Suspected, never confirmed: exposure [0, upper]; event kept, flagged "
         "dq_attribution_suspect, excluded from primary counts", "Include the event"),
    Rule("R08-AM", "player_match", "Ambiguous unrecorded player (any other case)",
         "As R08-MA", "Include the event"),
    Rule("R09", "player_match", "Substitution recorded with playerIn = 0",
         "Pair with unrecorded substitutes of the same team by time order when counts match "
         "and each minute <= first event + tolerance; use the recorded minute",
         "Treat as R08"),
    Rule("R10p", "player_match",
         "Events outside the recorded window by at most the tolerance (minute precision)",
         "Window extended to the event (exposure and count use the same window); flagged",
         "Tolerance 0, 1, 3 or 5 minutes"),
    Rule("R10c", "player_match",
         "Events outside the window by more than the tolerance (genuine conflict between the "
         "substitution/card record and event attribution)",
         "Window unchanged; player-match flagged and excluded from default aggregation",
         "Include with the window extended to cover the events"),
    Rule("R11", "team_match", "First half shorter than 44 minutes (possible truncated log)",
         "Flag only", "Exclude the match"),
    Rule("R12", "player_match", "Listed player missing from players.json",
         "Kept with role missing", "None"),
    Rule("R13", "player_match", "players.json currentTeamId is extraction-time and mixed-type",
         "Never used; team comes from line-ups", "None"),
)

RULE_IDS = tuple(r.rule_id for r in RULES)

# Rule R14 (open play after a set piece) is a feature-level rule scheduled for Phase 1.5.
# Phase 1.1 uses its default: only the set-piece action itself is excluded from open play.
