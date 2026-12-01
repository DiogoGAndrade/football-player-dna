# Phase 1.1: Data foundation

**Scope:** the five domestic leagues of 2017/18 (D1), all players listed in line-ups. This phase
contains no features, positional zones, similarity, clustering or rankings.

**Run:**

```bash
python scripts/build_phase1_1.py
```

- The run takes about 2 minutes, including 8 rule-variant rebuilds.
- Player-level tables go to `data/processed/`, which Git ignores.
- Aggregate results go to [`phase1_1/foundation_report.json`](phase1_1/foundation_report.json).
  Every number below comes from that file.

**Specification:** the Phase 1 plan, revision 2, in PR #2. That plan is not merged and its thresholds
are not approved. The only threshold approved for this phase is **T04 = 2 minutes**. The 900-minute
eligibility is a *provisional reference* and is applied only as a flag.

## 1. Rules that were underspecified, and how the evidence resolved them

The plan's defaults were checked against the data before implementation. Four needed resolving:

| Rule | Plan said | Evidence | Implemented |
|---|---|---|---|
| R04 (placeholder coordinates) | Goalkeeper start positions and shot end positions only | Two patterns exist. (a) **Structural**: in 5 start categories and 12 end categories, *every* non-missing value is (0,0) or (100,100). The next-highest category is 49%, so no cut-off is needed. (b) **Individual**: 12,415 of 12,422 cross end positions at (0,0) or (100,100) are on *inaccurate* crosses, against 0 at the opposite corners. Corner kicks start at (100,100) and (100,0) in nearly equal numbers (8,901 and 8,423), so (100,100) is a real position for them. | **R04a**: clean coordinate set to missing for the whole category. **R04b**: any other exact (0,0) or (100,100) pair set to missing, except corner-kick starts. Originals preserved. |
| R08 (substitute with events, no substitution record) | Start at the first event | 46 such players, plus the 8 R09 cases. Most of their teams have only 2 recorded substitutions, so a whole substitution record is missing. Neither the entry time nor the replaced teammate is known. | Start at the first event, rounded down to the minute: an evidence-based **lower bound** on minutes. Teammates are flagged **R08t**, because one of them has overstated minutes and the data cannot say which. |
| R09 (substitution with `playerIn = 0`) | Pair by time order if the minute is at most the first event + 2 | 8 records in 3 matches. Each match has exactly as many unrecorded substitutes (3/3, 3/3, 2/2), and every pairing is consistent. | As planned. The recorded minute is used. |
| R10 (events outside the playing window) | Extend the window to cover every event | Two different populations. **Precision**: 2,096 player-matches, all within 1.96 minutes (median 0.27). **Conflicts**: 28 player-matches beyond 2 minutes, up to 47.5 minutes, the worst with 43 events after a recorded substitution. In a conflict, either the substitution or card record or the event attribution is wrong, and the data cannot tell which. | **R10p** (≤ 2 min): window extended to the event, with exposure and count using the same window. Flagged. **R10c** (> 2 min): window **not** changed, events **not** moved; the player-match is flagged and left out of default aggregation. A variant with extended windows is reported (section 5). |

R14 (open play after a set piece) is a feature rule, scheduled for Phase 1.5. Phase 1.1 uses its
default: only the set-piece action itself is excluded from open play.

## 2. Tables

All three tables are in `data/processed/`. Their full schemas, with the dtype and missing count of
every column, are in the JSON report under `schemas`.

| Table | Rows | Key | Content |
|---|---|---|---|
| `events_clean` | 3,071,395 | `event_id` (unique) | Original event columns (unchanged), clean subtype and coordinates, 10 rule flags, `t_actual`, `t_nominal`, and the masks `in_regulation`, `countable` and `open_play` |
| `player_match` | 68,887 (68,859 in default aggregation) | (`match_id`, `player_id`) (unique) | Recorded and effective windows on both bases, start source, end reason, the R10 distances on each side, minutes and event counts on each basis, `dq_flags`, `include_default`, plus league, season, side, opponent and role |
| `profiles` | 2,621 (2,419 outfield) | `profile_id` = `{player}-{competition}-{season}` (unique; also unique on player × league × season) | Minutes and counts on both bases, matches, starts, teams, `multi_team`, `multi_league_player`, flag counts, minutes left out under R10c, and `eligible_provisional_900__regulation` |

- `player_match` has exactly one row per line-up or bench entry in the five leagues.
- **Profiles:** 50 players have profiles in more than one league, and 74 profiles cover more than one
  team. Player identity is kept in `player_id`.
- **Eligible outfield profiles (provisional 900 regulation minutes):** 1,506. England 306, France
  306, Germany 269, Italy 306, Spain 319.

### Missing values (all explained)

| Column | Missing | Reason |
|---|---|---|
| `x_clean`, `y_clean` | 53,413 | R04a starts (52,988) + R04b starts (425) |
| `end_x_clean`, `end_y_clean` | 220,668 | R03 (709) + R04a ends (183,369) + R04b ends (36,590) |
| `t_nominal` | 154,216 | Events in stoppage time, which are not on the regulation basis |
| `subtype_name` (original) | 7,821 | Offsides. `subtype_clean` has no missing values. |
| `first_*`, `last_*` | 18,365 | Player-matches with no countable event (mostly unused substitutes) |
| `sub_in_minute`, `sub_out_minute`, `red_card_minute` | By design | Missing when there is no such record |
| `role_code` (`player_match`) | 23 | R12: 15 players missing from `players.json`, none of whom has events or a profile |

## 3. Consistency checks

| Check | Result |
|---|---|
| Counted events inside their own exposure window, in default rows | **0 outside**, on both bases |
| Countable events not counted on the actual basis | 160 = exactly the out-of-window events of the 28 R10c player-matches |
| Countable regulation events not counted | 127, likewise all in R10c rows |
| Team minutes = 11 × match length − time lost to red cards | Holds exactly in every team-match with no timing flag. All 1,630 (regulation) and 1,679 (actual) team-matches with a gap above 0.01 minutes carry a timing flag (R08, R08t, R09, R10p or R10c). 99th percentile gap: 2.4 minutes (regulation), 2.7 (actual). Maximum 65 and 77, from R08 team-matches. |
| Profile minutes = sum of default player-match minutes | Holds on both bases |
| Original event columns | Unchanged; a test compares the data before and after cleaning |

## 4. Impact of each rule

**Event rules** (five leagues, 3,071,395 events):

| Rule | Events | Attributed events | Matches | Players |
|---|---|---|---|---|
| R01 duplicate | 14 | 2 | 10 | 2 |
| R02 out of range | 3 | 3 | 2 | 3 |
| R03 single position | 709 | 709 | 511 | 563 |
| R04a start | 52,988 | 51,878 | 1,826 | 243 |
| R04a end | 183,369 | 53,263 | 1,826 | 2,222 |
| R04b start | 425 | 0 | 321 | 0 |
| R04b end | 36,590 | 33,451 | 1,826 | 2,329 |
| R05 offside subtype | 7,821 | 7,793 | 1,771 | 1,366 |
| R06 shoot-out | 0 | 0 | 0 | 0 (none in league matches) |
| R07 unattributed | 226,038 | — | 1,826 | — |

**R04b by type.** The flagged values are compared with the count at the *opposite* corners, (0,100)
and (100,0). Genuine corner positions should appear at both pairs about equally.

- **Clear placeholders:** crosses (12,422 against 0), simple passes (1,282 against 1), high passes
  (549 against 4), head passes, launches, clearances and touches.
- **Ambiguous:**
  - Duel end positions: 4 to 6 times as many flagged values as opposite-corner values (for
    example, 4,594 against 1,059). Some flagged duel ends could be genuine.
  - *Goalkeeper leaving line* ends: more values at the opposite corners (760) than flagged (562), so
    those values are probably placeholders too.
  - No planned feature uses duel or goalkeeper end positions. This is recorded as a limitation rather
    than tuned.

**Player-match rules:**

| Rule | Player-matches | Players | Matches | Events in those player-matches | Minutes added (actual / regulation) | Largest single change |
|---|---|---|---|---|---|---|
| R08 | 41 | 41 | 40 | 367 | 691.0 / 567.0 | 64.0 min |
| R08t (teammates flagged) | 734 | 599 | 40 | 28,853 | 6.0 / 5.6 (from R10p) | 1.1 min |
| R09 | 8 | 8 | 3 | 84 | 132.8 / 95.0 | 38.9 min |
| R10p | 2,096 | 1,153 | 1,296 | 49,668 (3,175 outside the recorded window) | 733.5 / 685.7 | 1.96 min |
| R10c | 28 | 27 | 26 | 1,758 (160 outside the window) | 0 (left out of aggregation) | — |
| R11 | 108 | 108 | 3 | 4,643 | (flag only) | — |
| R12 | 23 | 15 | 22 | 0 | 0 | — |

### Events outside the window: recording precision against genuine conflicts

| Interpretation | Cause | Player-matches | Events outside | Median / max distance (min) |
|---|---|---|---|---|
| Minute-level recording precision (≤ 2 min) | Substitute acts before the recorded entry minute | 1,901 | 2,821 | 0.27 / 1.96 |
| | Replaced player acts after the recorded exit minute | 170 | 294 | 0.49 / 1.96 |
| | Event after the red-card minute | 25 | 60 | 0.50 / 1.49 |
| Genuine conflict or record error (> 2 min) | Replaced player after exit | 22 | 146 | 4.94 / 47.54 |
| | Substitute before entry | 4 | 7 | 3.99 / 13.44 |
| | After the red-card minute | 2 | 7 | 2.41 / 2.63 |

Distance histogram (player-matches):

| Distance (min) | Player-matches |
|---|---|
| ≤ 0.5 | 1,607 |
| 0.5 to 1 | 404 |
| 1 to 2 | 85 |
| 2 to 3 | 10 |
| 3 to 5 | 6 |
| 5 to 10 | 4 |
| 10 to 30 | 5 |
| over 30 | 3 |

2,011 of the 2,124 cases (94.7%) are within 1 minute, consistent with substitution and card times
recorded to the whole minute.

## 5. Alternatives and sensitivity

**Tolerance (T04).** "Precision" means the window is extended. "Conflict" means the player-match is
flagged and left out of aggregation.

| Tolerance | Precision player-matches | Conflict player-matches | Players / matches in conflict | Events outside: precision / conflict | Profiles crossing 900 | Eligible profiles with open-play per-90 changed by > 1% (regulation) | Largest relative change |
|---|---|---|---|---|---|---|---|
| 0 min | 0 | 2,124 | 1,168 / 1,307 | 0 / 3,335 | 29 | 139 | 5.6% |
| 1 min | 2,011 | 113 | 111 / 91 | 2,970 / 365 | 1 | 17 | 7.1% |
| **2 min** | **2,096** | **28** | **27 / 26** | **3,175 / 160** | — | — | — |
| 3 min | 2,106 | 18 | 17 / 17 | 3,200 / 135 | 0 | 2 | 1.8% |
| 5 min | 2,112 | 12 | 12 / 11 | 3,217 / 118 | 0 | 2 | 1.8% |

- Zero tolerance treats every rounding difference as a conflict, and would drop 2,124
  player-matches.
- From 2 minutes up, eligibility does not change. Only 2 eligible profiles move by more than 1%.

**Other rule variants** (compared with the default; outfield eligibility at 900 regulation minutes):

| Variant | Profiles whose minutes change | Profiles crossing 900 | Eligible profiles with open-play per-90 changed by > 1% | Largest relative change |
|---|---|---|---|---|
| Without R09 | 4 | 0 | 0 | 0.3% |
| Without R08 and R09 | 36 | 0 | 3 | 3.6% |
| R10c included, with extended windows | 27 | 0 | 7 | 2.7% |
| **R08 team-matches excluded** | **471** | **13** | **103** | 4.9% |
| R11 matches excluded | 84 | 1 | 10 | 3.0% |

**The largest single source of uncertainty is R08.** In 40 team-matches a substitution record is
missing, so one unknown teammate's minutes are overstated. Leaving those team-matches out changes
471 profiles and moves 13 across the provisional threshold. This should be one of the standard
sensitivity checks in every later phase.

## 6. The two time bases (descriptive only)

The choice between bases follows criteria T05 to T07 in Phase 1.2, on the final features.

| League | Ratio of minutes, actual to regulation | Ratio of events, actual to regulation |
|---|---|---|
| England | 1.068 | 1.064 |
| Italy | 1.062 | 1.058 |
| France | 1.052 | 1.049 |
| Germany | 1.049 | 1.046 |
| Spain | 1.046 | 1.044 |

- **Open-play actions per 90**, eligible outfield profiles:
  - Spearman ρ between the bases is **0.995 to 0.999** in every league × role.
  - Mean differences are at most **0.04 pooled SD**. Medians differ by at most 0.74 actions per
    90.
- **Exposure and events scale together**, so rates hardly move. But stoppage time differs by league
  (4.6% to 6.8% extra minutes). Each rate therefore keeps its basis, and mixing bases is blocked.
- **Eligibility depends on the basis.** At the same 900-minute mark, the actual basis would make
  1,545 outfield profiles eligible, against 1,506 on the regulation basis. The 900 reference is
  defined on regulation minutes only.
- **Mixing guard:** `per90()` raises `BasisMismatchError` when a count and an exposure carry
  different bases, and every column carries its basis as a suffix (`__regulation` or `__actual`).

## 7. Tests

| Suite | Content | Result |
|---|---|---|
| `tests/test_foundation.py` (data-free, runs in CI) | Every rule on a synthetic match with known answers, the basis guard, originals left unchanged, both bases, R10 precision against conflict, R08, R09, R12, profiles for a player in two leagues | 17 passed |
| `tests/test_foundation_data.py` (marked `data`, local) | One row per listed player-match, no counted event outside its exposure, only conflict events left uncounted, team-minutes gaps all flagged, R04a categories re-derived from all seven competitions, profile minutes reconcile, pinned counts (R09 8, R08 41, R10c 28, eligible 1,506) | 7 passed |
| Earlier suites | Phase 0 unit, hygiene and data tests | All pass |
| **Total** | | **66 passed** (54 data-free, 12 data), `ruff` clean |

- **CI-equivalent run:** a fresh environment from `constraints.txt` with the dataset hidden gives
  54 passed, 12 deselected.
- **Mutation check:** disabling the R10 precision extension makes 2 unit tests fail, so the tests
  detect a broken rule.

## 8. Limitations and open uncertainties

1. **R08 overstates an unknown teammate's minutes** in 40 team-matches. This is the largest rule
   effect (section 5).
2. **R10c (28 player-matches):** it is not known which source is wrong. Left out by default;
   included as a sensitivity.
3. **R04b is ambiguous for duel and goalkeeper end positions** (section 4). Not used by planned
   features.
4. **R11:** 3 matches may have cut-off event logs. Flagged only.
5. **Minute resolution:** substitution and card times are whole minutes, so window edges are uncertain
   by up to about 1 minute. This is handled by R10p, but exposure is never more precise than that.
6. **R14 (open play after set pieces)** has not been evaluated yet (Phase 1.5).
7. **Team context and league tagging** are untouched in this phase. No correction is applied. Raw
   counts here are not context-independent descriptions of a player.
8. **Correction to the Phase 1 plan's exploratory evidence.** Its within-zone reliability and team
   ICC figures used only profiles with an *assigned* zone (1,070 of 1,506). Leaving out mixed and
   uncertain profiles can make those statistics look better than they are. Later phases must report
   them for all eligible profiles, and across plausible positional definitions.
