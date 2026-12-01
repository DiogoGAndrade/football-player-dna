# Phase 1.1 validation

**Purpose:** to check three points about the merged Phase 1.1 data foundation. **No pipeline
change was made.**

**Run:**

```bash
python scripts/validate_phase1_1.py
```

The script rebuilds the tables from the merged code and writes aggregates to
[`phase1_1/validation.json`](phase1_1/validation.json). Every number below comes from that file,
except section 2.3, which was checked separately on the generated tables (see its note).

## 1. Event-count reconciliation (Phase 0 against Phase 1.1)

| Competition | Phase 0 (raw) | Paper Table 1 | Phase 1.1 (`events_clean`) | Included |
|---|---|---|---|---|
| England | 643,150 | 643,150 | 643,150 | yes |
| France | 632,807 | 632,807 | 632,807 | yes |
| Germany | 519,407 | 519,407 | 519,407 | yes |
| Italy | 647,372 | 647,372 | 647,372 | yes |
| Spain | 628,659 | 628,659 | 628,659 | yes |
| World Cup 2018 | 101,759 | 101,759 | 0 | no (decision D1) |
| Euro 2016 | 78,140 | 78,140 | 0 | no (decision D1) |
| **Total** | **3,251,294** | 3,251,294 | **3,071,395** | |

- **The difference is 179,899 events**, exactly 101,759 + 78,140, the two international
  competitions.
- **No events were lost:**
  - The set of event ids in `events_clean` **equals** the set of league event ids in the raw files.
  - No league event is missing, and no international event appears.
  - `events_clean` has no duplicate ids.
  - The 14 R01 duplicates are still present, flagged rather than removed.
- A new data-integration test pins this (`test_event_reconciliation_with_phase0`).

## 2. Team-matches with a missing substitution record (R08)

### 2.1 Where the problem occurs

- **40 team-matches** (1.1% of 3,652), spread over **31 teams**.
  - No team has more than 3 affected team-matches, and 2 teams have 3.
  - Away 25, home 15.
- **By league:**

| League | Affected team-matches | Share of that league's team-matches |
|---|---|---|
| Italy | 13 | 1.7% |
| Germany | 8 | 1.3% |
| England | 7 | 0.9% |
| France | 6 | 0.8% |
| Spain | 6 | 0.8% |

  Serie A has about twice the rate of France or Spain.

### 2.2 The exclusion variant (drop the whole team-match)

| Group | Profiles | Changed | Median minutes lost | Lose 900 eligibility | Eligible profiles: median / max change in open-play actions per 90 |
|---|---|---|---|---|---|
| **All** | 2,621 | 471 (18.0%) | 90 | 13 | 0.65% / 4.9% |
| England | 515 | 85 (16.5%) | 90 | 1 | 0.65% / 3.2% |
| France | 542 | 66 (12.2%) | 90 | 1 | 0.76% / 3.2% |
| Germany | 473 | 100 (21.1%) | 90 | 3 | 0.52% / 3.8% |
| Italy | 534 | 143 (26.8%) | 90 | 3 | 0.57% / 4.6% |
| Spain | 557 | 77 (13.8%) | 90 | 5 | 0.81% / 4.9% |
| DF | 896 | 152 (17.0%) | 90 | 4 | 0.74% / 4.9% |
| MD | 949 | 190 (20.0%) | 90 | 3 | 0.61% / 4.6% |
| FW | 574 | 95 (16.6%) | 90 | 6 | 0.44% / 3.6% |
| under 450 min | 669 | 40 (6.0%) | 44 | 0 | — |
| 450–900 min | 325 | 41 (12.6%) | 75 | 0 | — |
| 900–1,500 min | 441 | 80 (18.1%) | 90 | **13** | 0.97% / 4.6% |
| 1,500 min or more | 1,186 | 310 (26.1%) | 90 | 0 | 0.57% / 4.9% |

Roles are the coarse, static labels from `players.json`, used here only as descriptors.

**Potential selection bias.** Dropping whole team-matches is not neutral:

- **By league:** it removes data at about twice the rate in Serie A and the Bundesliga as in Ligue 1
  and La Liga.
- **By playing time:** it removes the most from regular players. About one in four profiles with
  1,500 minutes or more loses at least a match.
- **At the threshold:** it pushes borderline profiles below 900 minutes. All 13 lost eligibilities
  are in the 900–1,500 band.
- **By team:** the affected teams are those with recording problems, so players at those clubs
  are more likely to be removed from an eligible sample.

The effect on rates is small (mean +0.3%). The effect on **who is eligible** is not neutral.

### 2.3 The alternative: keep the records, and bound the uncertain minutes

Instead of dropping or trusting the uncertain minutes, the validation computes **lower and upper
bounds**:

- **Unrecorded substitute:**
  - Lower bound: entry at their first event (the Phase 1.1 default).
  - Upper bound: entry right after the earliest final event among teammates who could have been
    replaced.
- **Replacement candidates:** players recorded as playing to full time with no event after the
  substitute's first event. Their upper bound is the recorded minutes. Their lower bound is minutes
  until their own last event.
- **Every other teammate:** events after the substitute's entry prove they were on the pitch, so
  their recorded minutes stand.
- **Where no teammate is compatible:** the bounds cannot be computed, and the case is marked
  **unresolved**, not exact.

**Results:**
- **Candidates per team-match:** 1 candidate in 18 team-matches, 2 to 3 in 4, 5 or more in 11, and
  none in 7.
- 163 profiles have uncertain minutes. Interval width: median 2.0 minutes, 90th percentile 13.1,
  maximum 45.2.
- **Status of outfield profiles at the provisional 900 minutes:**
  - certainly eligible: 1,419;
  - certainly not eligible: 884;
  - uncertain: 1;
  - **touching an unresolved conflict: 115**, including 86 eligible profiles under the default.
- **The 13 profiles that the exclusion variant makes ineligible:**
  - **8 are certainly eligible** under the bounds;
  - 4 touch an unresolved conflict;
  - 1 is uncertain.

  Exclusion therefore discards information that settles their status.

**R08 covers two different situations.** This was found during validation; it is not acted on here.

| Recorded substitutions in the team-match | Unrecorded substitutes | Their events |
|---|---|---|
| 2 | 26 | 20 have 5 or more events, 3 have 1 |
| **3 (the 2017/18 maximum)** | **15, in 14 team-matches** | **every one has exactly 1 event** |

- In those 14 team-matches, every recorded incoming substitute has events, so the substitution
  records look internally consistent.
- A fourth substitution was not permitted.
- The most plausible explanation is a **single misattributed event**, not a missing substitution
  record. All 7 unresolved team-matches are of this kind (4 of them in Spain).
- This is an inference. The data cannot prove it.

*Note:* the split by recorded substitutions, and the check that each recorded incoming substitute
has events, were computed on the generated `player_match` table. They are not yet part of
`validation.json`.

**Recommendation (for decision, not implemented):**
- Split R08 into two rules:
  - **R08a**, missing substitution record (team has fewer than 3 recorded substitutions). Bound
    the minutes.
  - **R08b**, probable misattributed single event (team already has 3). Give no minutes, flag
    the event, and treat teammates' minutes as recorded.
- Report the interval status alongside any eligibility decision.
- Never silently drop the team-matches.

## 3. Impact of the two-minute tolerance (R10p)

The comparison is against a consistent baseline: the recorded windows, counting only the events
that fall inside them. No R10p case overlaps with R08 or R09, and none is extended on both sides.

| | Regulation | Actual |
|---|---|---|
| Player-matches extended | 2,096 | 2,096 |
| Minutes added, total | 685.7 (0.019% of all minutes) | 733.5 (0.019%) |
| Minutes added per player-match: median / 90th / 99th percentile / maximum | 0.27 / 0.64 / 1.57 / 1.96 | 0.29 / 0.68 / 1.65 / 1.96 |
| Relative to recorded minutes: median / 90th percentile | 1.5% / 5.9% | 1.3% / 4.4% |
| Player-matches changed by more than 10% (short appearances) | 100 | 59 |
| Recorded window of zero length, made non-zero | 62 | 5 |
| Open-play events brought into the count | 2,786 | 2,925 |
| Profiles crossing 900 | 0 | 0 |
| Eligible profiles whose rate changes (of 1,506) | 720 | 743 |
| Absolute change in open-play actions per 90: median / 99th percentile / maximum | 0 / 0.80% / 1.72% | 0 / 0.74% / 1.58% |
| Mean signed change (by league) | +0.09% (+0.074% to +0.100%) | +0.09% (+0.077% to +0.098%) |
| Lowest Spearman within any league × role | 0.9993 | 0.9994 |

**Findings:**
- **Profiles and rankings:** the effect is negligible.
- **Short appearances:** within a single short appearance the change can be large (100
  player-matches above 10%), so player-match-level rates for short appearances should not be read on
  their own.
- **A small systematic bias:** extending a window exactly to an event adds an event at the edge of
  the window, which raises rates by about +0.09%. The bias is nearly uniform across leagues.
- **Records preserved:**
  - Recorded windows (`start_recorded__*`, `end_recorded__*`) and effective windows
    (`start_effective__*`, `end_effective__*`) are both kept.
  - So are the extension distances on each side (`minutes_outside_before_start`,
    `minutes_outside_after_end`) and `dq_flags`.
  - Every R10p effective window contains its recorded window.
  - No event timestamp is changed.

## 4. What this changes

The **Phase 1.1 default treatment is unchanged**: R08 lower bound, flagged; R10p extended; R10c
excluded. Three items go forward as decisions:

1. **Split R08 into R08a and R08b** (section 2.3).
2. **Use interval-valued exposure** for eligibility and sensitivity, instead of excluding team-matches.
3. **Never interpret player-match-level rates from short appearances** in isolation.
