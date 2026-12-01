# Phase 1.2a: Exposure uncertainty and data-quality revision

**Scope:** the authorised Phase 1.2a only.
- Data-quality classification of unrecorded substitutes.
- Interval-valued playing time, with eligibility states.
- Descriptive possession and coverage analyses.
- The feature specification ([`docs/feature_spec.md`](../docs/feature_spec.md)).

**Not included:** features, positional zones, similarity, clustering, rankings, and any team or
league correction.

**Run:**

```bash
python scripts/build_phase1_2a.py
```

The run takes about 2.5 minutes. Player-level tables go to `data/processed/` (ignored by Git).
Aggregates go to [`phase1_2a/report.json`](phase1_2a/report.json), and every number below comes from
that file, except the half-width sensitivity in section 3 (see its note).

The Phase 1.1 pipeline and its columns are **unchanged**. Phase 1.2a adds columns next to them, so
the two treatments can be compared side by side.

## 1. Revised rule: classifying unrecorded substitutes

An *unrecorded substitute* is a bench player with countable events, no substitution record, and no
R09 pairing (Phase 1.1 rule R08). The rules below are applied **in this order**. They use only
observable evidence.

| Class | Exact criterion | Treatment |
|---|---|---|
| `off_pitch_disciplinary` | **Every** countable event of the player in the match is a Foul of subtype *Out of game foul* or *Protest* carrying a card tag (1701, 1702 or 1703) | Did not play: minutes exactly [0, 0]. The event is kept, attributed to the same player, and flagged `dq_off_pitch_event`. It is not an on-pitch action (left out of `countable_primary`). Teammates are unaffected. |
| `probable_missing_substitution` | Free substitution slots ≥ the number of unrecorded substitutes in the team-match (3-substitution limit, 2017/18 league rules); the player has ≥ 2 events; at least one teammate recorded as playing to full time had a last event (or, with no events, an entry time) at or before the player's first event | Entry is bounded between the earliest such teammate's last event and the player's own first event. Each *possible replaced player* has an exit between their last event and full time. The player's events count. |
| `probable_misattribution` | No free slot; every recorded incoming substitute has events; the player has exactly 1 event | Minutes [0, upper]. The event is kept and flagged `dq_attribution_suspect`, and left out of primary numerators. **Treated as suspected, never as confirmed.** |
| `ambiguous` | Anything else (for example, a single event while a slot was free) | As `probable_misattribution` |

**Counts:**

| Class | Players | Team-matches | By league |
|---|---|---|---|
| Off-pitch disciplinary | 16 | 15 | Spain 6, Italy 5, England 2, Germany 2, France 1 |
| Probable missing substitution | 22 | 22 | Italy 8, Germany 6, England 4, France 3, Spain 1 |
| Probable misattribution | **0** | 0 | — |
| Ambiguous | 3 | 3 | France 2, England 1 |

### Correction to the Phase 1.1 validation (PR #4)

The validation called the 15 "single event in a team that had used 3 substitutions" cases
*most plausibly misattributed events*. Inspecting the events refutes that:

- All of them are *Out of game foul* or *Protest* events carrying a card (11 yellow, 4 red).
- The line-up card fields confirm cards for these players.
- With one further case, this gives the 16 off-pitch disciplinary cases above.

The consistent explanation is disciplinary action against players **who were on the bench**. These
events are correctly attributed, but they are not on-pitch actions.

The consequences for Phase 1.1:
- It credited these 16 players with 204 regulation minutes (241 actual). The largest single
  case was 64 minutes.
- It flagged 278 of their teammates' player-matches (R08t) as possibly overstated. 187 of those are
  now exact, and the rest carry substitution or red-card intervals.

**Attribution-suspect events:** 8, from the 3 ambiguous players (4 passes, 3 duels, 1 free kick).
Including or excluding them changes those 3 profiles' open-play rate by at most 0.26%, and no
eligibility changes.

## 2. Interval-valued exposure

Each player-match gets `minutes_lo__{basis}` and `minutes_hi__{basis}` on **both** bases, built
from interval-valued boundary times. T04 = 2 minutes is the half-width, which is a new use of the
approved tolerance (see section 3).

| Boundary | Interval |
|---|---|
| Substitution at recorded minute m | τ runs from max(m − 2, last event of the replaced player) to min(m + 2, first event of the incoming player). **Both players share τ**, so their minutes cannot sum to more than the slot. |
| Red card at minute r | From max(r − 2, the player's last event) to r + 2. Skipped if the card came on the bench or after a substitution. |
| Unrecorded substitute | See section 1 |
| Record and events contradict beyond 2 minutes | Lower bound valid under either source; upper bound = match length. Marked `exposure_reliable = False`. |

The regulation basis uses the same rules on the nominal axis. Events in stoppage time are placed at
the end of their period there.

**Exposure classes** (68,887 player-matches):

| Class | Player-matches | Width (actual): median / 90th percentile / maximum, minutes |
|---|---|---|
| exact | 47,684 | 0 |
| substitution interval | 20,730 | 2.4 / 4.0 / 7.0 |
| red-card interval | 323 | 2.6 / 4.0 / 6.3 |
| record/event conflict (unreliable) | 60 | 57.5 / 98.4 / 107.3 |
| possible replaced player | 49 | 10.0 / 32.7 / 52.8 |
| unrecorded: missing substitution | 22 | 3.6 / 5.9 / 16.2 |
| unrecorded: off-pitch disciplinary | 16 | 0 |
| unrecorded: ambiguous (1 unreliable) | 3 | 13.9 / 81.5 / 98.4 |

**Validation:**

| Check | Regulation | Actual |
|---|---|---|
| lo > hi | 0 | 0 |
| **Simultaneous players:** team-matches whose lower bounds sum to more than 11 × match length | **0** | **0** |
| Team-matches without red cards or unrecorded substitutes whose upper bounds sum to less than 11 × match length | **0** | **0** |
| Phase 1.1 point value above the upper bound | 1,998 (≤ 1.96 min when from overlaps; 57 min for off-pitch players) | 2,082 (2,066 overlaps, ≤ 1.96 min; 16 off-pitch, up to 64 min) |
| Phase 1.1 point value below the lower bound | 1 (1.0 min) | 0 |

**Two Phase 1.1 inconsistencies these checks expose:**

1. **Overlap.** Under R10p, Phase 1.1 extended an incoming substitute's window back to their first
   event without shortening the replaced player's window. On 2,066 player-matches the two windows
   overlap by up to 1.96 minutes, which breaks the 11-player constraint. The shared τ resolves it.
2. **One regulation-basis case.** A player sent off at minute 89 has an event at 2H 45:13. Phase
   1.1 extended only his actual window, giving 89 regulation minutes. The event proves he was on
   the pitch through all of regulation time, so the lower bound is 90.

## 3. Sensitivity of the interval half-width

| Half-width | Record/event conflicts | 900 regulation minutes: certainly eligible / uncertain / unresolved / certainly ineligible |
|---|---|---|
| ±1 min | 218 | 1,496 / 12 / 7 / 904 |
| **±2 min** | **60** | **1,492 / 23 / 2 / 902** |

- At ±1 minute, 218 player-matches have events that contradict the record. That is incompatible
  with the minute-rounding seen in Phase 0, where the replaced player's last event comes a median
  2.1 minutes before the recorded minute. ±2 minutes is the narrowest of the two widths consistent
  with the evidence.
- Using T04 as the half-width **needs your explicit approval**, since T04 was approved for the
  R10 treatment.

*Note:* this comparison was computed by calling the Phase 1.2a exposure code with each
half-width. It is not part of `report.json` yet.

## 4. Eligibility under uncertainty

Statuses for outfield profiles (2,419):
- **Certainly eligible:** lower bound ≥ threshold.
- **Certainly ineligible:** upper bound < threshold.
- **Uncertain:** the threshold lies inside the interval.
- **Unresolved:** the threshold lies inside the interval, and an unreliable component is involved.

| Threshold / basis | Certainly eligible | Certainly ineligible | Uncertain | Unresolved |
|---|---|---|---|---|
| 600 regulation | 1,710 | 693 | 15 | 1 |
| **900 regulation** | **1,492** | **902** | **23** | **2** |
| 1,500 regulation | 1,074 | 1,325 | 18 | 2 |
| 900 actual | 1,531 | 860 | 26 | 2 |

**Scenarios, eligible outfield profiles:**

| Threshold / basis | Conservative | Permissive | Phase 1.1 point | Phase 1.1 + team-match exclusion |
|---|---|---|---|---|
| 600 regulation | 1,710 | 1,726 | 1,716 | 1,710 |
| 900 regulation | 1,492 | 1,517 | 1,506 | 1,493 |
| 1,500 regulation | 1,074 | 1,094 | 1,085 | 1,065 |
| 900 actual | 1,531 | 1,559 | 1,545 | 1,539 |

**900 regulation, by league:**

| League | Certainly eligible | Uncertain | Unresolved | Conservative | Permissive |
|---|---|---|---|---|---|
| England | 305 | 1 | 0 | 305 | 306 |
| France | 303 | 7 | 1 | 303 | 311 |
| Germany | 267 | 5 | 0 | 267 | 272 |
| Italy | 301 | 5 | 1 | 301 | 307 |
| Spain | 316 | 5 | 0 | 316 | 321 |

**By playing-time band** (Phase 1.1 point minutes):
- All 23 uncertain and 2 unresolved profiles are in the 450–900 band (10 + 1) or the 900–1,500
  band (13 + 1).
- Profiles below 450 or at 1,500 and above are all certain.

**By coarse role** (descriptor only, not validated): DF 5 uncertain, MD 8 + 1 unresolved, FW 10 +
1 unresolved.

## 5. League coverage and selection bias

- **The old exclusion approach is not equivalent to the bounds.** At 900 regulation minutes:
  - it drops **10** profiles that are certainly eligible;
  - it keeps **11** that are not certain.
- **Point estimates against bounds:** 14 profiles are eligible on the Phase 1.1 point but not
  certainly so, and 11 are ineligible on the point but not certainly so.
- **League composition** among eligible profiles changes by at most 0.3 percentage points across
  scenarios (for example, England 20.2% to 20.4%, France 20.3% to 20.5%).
  - This **does not** imply negligible selection bias.
  - Uncertainty is uneven: **France has 8 uncertain or unresolved profiles at 900, England 1**.
  - It is concentrated just around the threshold, which is where selection decisions matter.
  - The conservative scenario drops France's borderline profiles more than England's.
- **Which scenario to use** must be stated with every result. Both are reported here, and none is
  chosen.

**Rate uncertainty from exposure alone** (open-play actions per 90, conservatively eligible at 900,
1,492 profiles):
- Relative interval width: median 1.1%, 90th percentile 3.4%, maximum 9.2%.
- 801 profiles exceed 1%.
- These are worst-case bounds that assume every substitution sits at its extreme. Errors across
  matches are unlikely all to align, so the realistic uncertainty is smaller. But the bounds are
  what the data guarantee.

## 6. Team possession estimates (descriptive only, nothing adjusted)

| | Pass share | On-ball share (all types except interruptions, fouls and offsides) |
|---|---|---|
| Spread across team-matches (SD), regulation | 0.126 | 0.073 |
| Range | 0.15 to 0.85 | 0.25 to 0.75 |
| Home mean | 0.514 | 0.508 |
| Share of variance between teams | 0.33 | 0.35 |

- **Agreement:** Pearson 0.992 and Spearman 0.994 between the two estimates. Mean absolute
  difference 0.044; 95th percentile 0.102.
- **Regulation against actual basis:** r = 0.998 for both estimates.
- **Interpretation:**
  - The two estimates *rank* team-matches almost identically.
  - They differ in *scale*. The on-ball share is compressed toward 0.5 because duels are recorded
    for both teams.
  - An adjustment of the form rate × 0.5 ÷ possession would therefore change rates about twice as
    much with the pass-share estimate.
  - The choice of estimate is a methodological decision for Phase 1.2b. It cannot be made here.
- England has the widest spread of pass share across team-matches (SD 0.146; other leagues 0.118
  to 0.122).

## 7. Event coverage and stoppage time by league (regulation time)

| League | Stoppage min / match (1H + 2H) | Attributed events in stoppage | Passes / match | Duels / match | Fouls / match | Unattributed duels | Unattributed free kicks |
|---|---|---|---|---|---|---|---|
| England | **6.15** (1.95 + 4.20) | 6.0% | 819 | 433 | 19.7 | 10.3% | 6.3% |
| France | 4.67 (1.23 + 3.44) | 4.6% | 807 | 427 | 25.3 | 9.8% | 6.4% |
| Germany | 4.42 (1.20 + 3.22) | 4.4% | 823 | 447 | 26.8 | 9.6% | 4.9% |
| Italy | 5.57 (1.49 + 4.08) | 5.5% | **845** | 413 | 24.5 | 10.0% | 7.6% |
| Spain | **4.13** (0.78 + 3.35) | 4.2% | 809 | 430 | **27.2** | 10.2% | 7.7% |

- Stoppage time differs by about 2 minutes per match between England and Spain. Each time basis
  is therefore internally consistent but distributes exposure differently across leagues.
- Foul counts differ by up to 38% (England against Spain). Duel counts differ by up to 8%.
- These may be style, refereeing or tagging differences. One season cannot separate them.
- Placeholder coordinate shares (R04a and R04b ends) are nearly identical across leagues
  (5.9%–6.1% and 1.1%–1.2%).

## 8. Tests

| Suite | Tier | Result |
|---|---|---|
| `tests/test_exposure.py`: classification, flags never reassign, shared τ, conflict bounds, red-card interval, off-pitch zero, missing-substitution bounds, status rules, possession | Data-free (runs in CI) | 13 passed |
| `tests/test_exposure_data.py`: pinned classes, original events untouched, bounds ordered, the 11-player constraint, Phase 1.1 points outside bounds explained, status partition, possession consistency | Data (local) | 6 passed |
| **Total suite** | | **86 passed** (67 data-free, 19 data), `ruff` clean |

- **CI-equivalent run** (fresh environment from `constraints.txt`, dataset hidden): 67 passed, 19
  deselected.
- **Mutation check:** removing the first-event cap on the substitution time fails the shared-τ
  test.

## 9. Remaining uncertainties

1. **±2-minute interval half-width.** A new use of T04, which needs approval (section 3).
2. **Worst-case accumulation.** Profile bounds add worst cases across matches. A probabilistic
   treatment would be narrower, but would need an error model this data cannot validate.
3. **60 record/event conflicts and 1 unreliable ambiguous case.** These are the only unreliable
   intervals. They make 2 profiles unresolved at 900.
4. **Three ambiguous unrecorded players.** Their mechanism is unknown. The effect is negligible
   (0.26% at most).
5. **The off-pitch rule depends on Wyscout's foul subtypes** (*Out of game foul*, *Protest*).
   It is checked against the line-up card fields, but not against an external source.
6. **Choosing a possession estimate** changes the size of any adjustment by about a factor of 2.
   It is not decided.
7. **League differences** in stoppage time, fouls and duels cannot be attributed to style,
   refereeing or tagging.
8. **Eligibility scenario.** Conservative or permissive must be declared per analysis. The
   uncertain profiles are unevenly spread across leagues.
