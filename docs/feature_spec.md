# Feature specification (revision 2, Phase 1.2b)

**Status:** revision 2 is implemented in `src/fpdna/features/` (Phase 1.2b). Revision 1 was the
Phase 1.2a specification.

## Revision 2: changes after the pre-implementation review

These were found by checking revision 1 against the data before writing code
(`reports/phase1_2b_style_features.md`, section 1).

1. **B1, B2, B6 and B7 now exclude crosses** from both numerator and denominator.
   - 30.8% of *inaccurate* crosses have no end position, against ≤ 1.1% for every other outfield
     pass subtype.
   - Including crosses in a coordinate-complete subset would tilt crossers' values toward their
     accurate crosses, letting accuracy (performance) into style.
   - Crosses keep their own feature, B4.
2. **Passing-style features use every attempted pass, accurate or not.**
   - Inaccurate passes are longer: 30.5% are 30 m or more, against 13.7% of accurate passes.
   - Filtering on accuracy would therefore build performance into style.
   - Correlation with E1 (pass accuracy) is reported as a diagnostic only.
3. **Action-mix shares are not a partition.** The interception tag (1401) appears on 64,317
   passes, so A1 and A5 overlap. No feature is defined as a remainder.
4. **Per-90 values are intervals.** Validation statistics use the midpoint exposure, with a
   sensitivity check at the lower and upper bounds.
5. **Minimum denominators (T22) are evaluated, not assumed.** D_min ∈ {0, 10, 20, 30, 50}.
6. **The location grid (T19) is evaluated** against a 3 × 3 alternative.
7. **Duel-free variants** exist for every duel-dependent feature, for the attribution
   sensitivity.
8. **Crosses are removed only where a reliable destination is required.** Crossing behaviour is
   style, so crosses stay in every feature that can use them validly. **D6, crosses per 90**, is
   added as a crossing descriptor that needs no end position.

### Exact population and denominator of every pass- and action-based feature (rev 2)

"Open-play actions" means `open_play_action`: passes, duels, shots and other on-ball actions,
with set pieces excluded. Every feature counts attempted actions, accurate or not.

| Feature | Population (numerator ⊂ denominator) | Denominator | Includes crosses? | Conditional on non-cross passes? |
|---|---|---|---|---|
| A1 pass share | Open-play passes | Open-play actions | **Yes** | No |
| A2–A6 action shares | The named actions | Open-play actions | Yes (as actions) | No |
| B1 forward-pass share | Non-cross passes with Δx ≥ 10 | **Non-cross passes with complete start and end coordinates** | No | **Yes** |
| B2 long-pass share | Non-cross passes ≥ 30 m | as B1 | No | **Yes** |
| B3 high-pass share | High pass or Launch | All open-play passes | **Yes** (in the denominator) | No |
| B4 cross share | Crosses | All open-play passes | **Yes** | No |
| B5 smart-pass share | Smart passes | All open-play passes | Yes (in the denominator) | No |
| B6 progressive-pass share | Progressive non-cross passes | as B1 | No | **Yes** |
| B7 final-third-entry share | Entering non-cross passes | as B1 | No | **Yes** |
| B8 head-pass share | Head passes | All open-play passes | Yes (in the denominator) | No |
| C1, C2, C5 location | Start positions of open-play actions | Open-play actions with start coordinates | **Yes** (start positions are reliable) | No |
| D1 actions per 90 | Open-play actions | Exposure (interval) | **Yes** | No |
| D6 crosses per 90 | Crosses | Exposure (interval) | **Yes** | No |

B1, B2, B6 and B7 must always be described as **"among non-cross passes"**. They do not describe
a player's passing as a whole.

The sections below are revision 1, kept for traceability, with the changes above applied where
marked **(rev 2)**.

Every numerical constant marked *(proposed)* is unapproved and listed in the Phase 1 plan's
threshold table (PR #2).

**Two principles:**

- **Style and performance are kept apart.** Families A to D describe *how* a player acts
  (playing style). Family E describes *how successfully* (performance) and **never enters the style
  representation**. Families F and G are separate, optional profiles.
- **Every value is reproducible.** It is defined only in terms of columns of `events_clean`,
  `player_match_1_2a` and `profiles_1_2a`, which `scripts/build_phase1_2a.py` produces.

## 1. Common definitions

### 1.1 Unit and eligibility

- **Unit:** the profile, meaning player × league × season (`profile_id`). The five 2017/18 domestic
  leagues only.
- **Eligibility:** every analysis states its eligibility scenario explicitly.
  - **Conservative:** `certainly_eligible` only.
  - **Permissive:** every status except `certainly_ineligible`.
  - Statuses are reported at 600, 900 and 1,500 minutes on each basis. 900 regulation minutes is
    the provisional reference.
- **Outfield only.** Goalkeeper locations are placeholders.

### 1.2 Event masks

| Mask | Definition |
|---|---|
| `countable_primary` | `attributed` and `in_play`, not an R01 duplicate (`dq_r01_duplicate`), not attribution-suspect (`dq_attribution_suspect`), not an off-pitch event (`dq_off_pitch_event`) |
| `open_play_action` | `countable_primary` and `type_name` in {Pass, Duel, Shot, Others on the ball} |
| `open_play_pass` | `open_play_action` and `type_name == "Pass"` (every pass subtype, crosses included) |
| `set_piece` | `countable_primary` and `type_name == "Free Kick"` (corner, free kick, free-kick cross, free-kick shot, goal kick, penalty, throw-in) |

- **Where set pieces are excluded:** from **numerators, denominators and spatial distributions**
  of families A to D. They appear only in family F.
- **After a set piece (R14):**
  - *Default:* only the set-piece action itself is excluded.
  - *Sensitivity:* also exclude open-play actions by the same team within 5 s, then 10 s, of its
    own set piece. The exploratory evidence on the PR #2 branch puts these at 7.5% and 13.9% of
    open-play actions. That is not yet re-measured in Phase 1.2a.

### 1.3 Time bases (never mixed)

Each feature is computed separately on each basis:

| Basis | Events counted | Exposure |
|---|---|---|
| `regulation` | Events with `in_regulation` | `rate_minutes_lo__regulation` to `rate_minutes_hi__regulation` |
| `actual` | All in-play events | `rate_minutes_lo__actual` to `rate_minutes_hi__actual` |

- **Per-90 values are intervals:** `[90 × n / hi, 90 × n / lo]`. `timebase.per90()` refuses a
  count and an exposure from different bases.
- **Share features** (numerator and denominator are both event counts on the same basis) need no
  exposure, and are point values.
- **No primary basis is chosen** until the feature-level criteria (T05 to T07) have been evaluated.

### 1.4 Coordinates

- Only `x_clean`, `y_clean`, `end_x_clean` and `end_y_clean` are used. Placeholders (R04a, R04b)
  and out-of-range values (R02) are already resolved there.
- **The frame:** the acting team attacks towards x = 100, and y = 100 is that team's right
  touchline. Units are percent of pitch length and width.
- **Coordinate-complete subset.** A feature that needs a coordinate counts only events where that
  coordinate is present, **in both the numerator and the denominator**. The number of events left
  out is stored with the feature as `n_excluded_missing_coord`.
- **Pitch scale (proposed T20):** 105 × 68 m. Metric distance is
  `d = sqrt((Δx × 1.05)² + (Δy × 0.68)²)` metres. Every metric feature carries this assumption.

### 1.5 Missing values

| Situation | Result |
|---|---|
| Denominator below *D_min* (proposed T22 = 30) | Share is `NA` (to be shrunk in Phase 2, never imputed here) |
| Rate exposure lower bound is 0 | Per-90 interval upper bound is `NA` |
| Profile with an unreliable exposure (`any_unreliable_exposure`) | Value is computed but carries the flag |
| Coordinate missing | Handled as in 1.4. Not imputed. |

### 1.6 Team and league context

- Raw values only. **No possession, team or league adjustment** is applied.
- Possession-adjusted variants of family D (rate × 0.5 ÷ possession; proposed T23) are
  *candidates* for Phase 1.2b evaluation only.
- The two possession estimates are described in the Phase 1.2a report.

## 2. Playing-style features

### Family A: action mix

Shares of the profile's open-play actions (`open_play_action`).

| ID | Feature | Numerator | Known limitations |
|---|---|---|---|
| A1 | Pass share | `open_play_pass` | |
| A2 | Take-on share | Duel, subtype *Ground attacking duel* | The Wyscout subtype covers any attacking ground duel by the ball carrier, not only dribbles. 8.2% of these duels have no player attached (R07). |
| A3 | Carry share (proxy) | Others on the ball, subtype *Acceleration* | Only tagged accelerations. Carries in general are not recorded. |
| A4 | Shot share | Shot | |
| A5 | Defensive-action share | Any of: Duel subtype *Ground defending duel* or *Ground loose ball duel*; Others on the ball subtype *Clearance*; any open-play action with tag 1401 (interception). Each event is counted once. | R07: 10.6% and 12.1% of those duel subtypes have no player attached. |
| A6 | Aerial share | Duel, subtype *Air duel* | 7.3% unattributed (R07) |

### Family B: passing style

Shares of the profile's `open_play_pass` events.

**(rev 2)** For B1, B2, B6 and B7, the denominator is open-play *non-cross* passes with complete
start and end coordinates, and the numerator is drawn from the same set. All B features count
attempted passes, accurate or not.

| ID | Feature | Numerator | Needs coordinates | Known limitations |
|---|---|---|---|---|
| B1 | Forward-pass share | `end_x_clean − x_clean ≥ 10` (proposed T21) | Start and end | End positions are missing for 12,422 inaccurate crosses (R04b). They fall outside the coordinate-complete subset, and how many are excluded is reported. |
| B2 | Long-pass share | Metric distance ≥ 30 m (proposed T21) | Start and end | Pitch-scale assumption (T20) |
| B3 | High-pass share | Subtype *High pass* or *Launch* | No | |
| B4 | Cross share | Subtype *Cross* | No | Free-kick crosses are set pieces (family F) |
| B5 | Smart-pass share | Subtype *Smart pass* | No | Wyscout's own definition |
| B6 | Progressive-pass share | `x_clean ≥ 40` and metric distance to the goal centre (100, 50) falls by ≥ 25% (proposed T21) | Start and end | As B1 and B2 |
| B7 | Final-third entry share | `x_clean < 66.7` and `end_x_clean ≥ 66.7` | Start and end | As B1 |
| B8 | Head-pass share | Subtype *Head pass* | No | |

### Family C: location

Over the coordinate-complete open-play actions.

| ID | Feature | Definition | Known limitations |
|---|---|---|---|
| C1 | Zone distribution | Shares of start positions in a 6 × 4 grid (proposed T19). x is cut every 16.67 and y every 25. Cells are indexed (column, row). Left and right are kept, not mirrored. | Locations are where the ball was played, **not** where the player stood. Never read as a position. |
| C2 | Penalty-box share | `x_clean ≥ 84.29` and `20.35 ≤ y_clean ≤ 79.65` | Derived from a 16.5 m × 40.32 m box on the 105 × 68 m assumption. This replaces the rounded 84, 19 to 81 in the revision-2 plan. |
| C3 | Team-relative depth | Mean over matches of D, where D is the player's median `x_clean` minus the median of the team's outfield players' medians. Only player-matches with at least T03 minutes and actions are used. | A continuous descriptor, not a zone. Matches are equally weighted. |
| C4 | Lateral offset | Mean over matches of `abs(median y_clean − 50)` | As C3 |
| C5 | Side preference | Share of open-play actions with `y_clean < 50` | Descriptive. Kept separate from C4. |

### Family D: volume per 90

Raw, as intervals per basis.

| ID | Feature | Numerator | Known limitations |
|---|---|---|---|
| D1 | Open-play actions per 90 | `open_play_action` | Strongly team-dependent: a within-zone team share of 0.45 in the exploratory evidence |
| D2 | Defensive actions per 90 | The A5 numerator | R07, and opponent possession |
| D3 | Aerial duels per 90 | The A6 numerator | R07 |
| D4 | Shots per 90 | The A4 numerator | |
| D5 | Take-ons per 90 | The A2 numerator | R07 |

## 3. Performance descriptors (family E, never in the style representation)

| ID | Descriptor | Definition | Known limitations |
|---|---|---|---|
| E1 | Pass accuracy | `open_play_pass` with tag 1801, divided by `open_play_pass` with tag 1801 or 1802 | Depends on pass difficulty and team context |
| E2 | Duel win share | Duels with tag 703, divided by duels with tag 701, 702 or 703 | Neutral outcomes (702) are in the denominator. Affected by R07. |
| E3 | Key passes per 100 passes | `open_play_pass` with tag 302, × 100 ÷ `open_play_pass` | **Depends on teammates converting, on chances created, and on Wyscout's definition of a key pass.** It may say something about creative role, but it is not a style feature. |
| E4 | Shot accuracy | Shots with tag 1801, divided by shots | Shot placement is known only from tags 1201 to 1223. End coordinates are placeholders. |

## 4. Separate optional profiles

**F. Set-piece profile.** Per 90, as intervals, from `set_piece` events:

| ID | Feature |
|---|---|
| F1 | Corners taken |
| F2 | Free kicks (Free Kick, Free kick cross, Free kick shot) |
| F3 | Throw-ins |
| F4 | Penalties |

These reflect the role a player is given within the team, not open-play style.

**G. Discipline** (descriptive):

| ID | Feature | Definition |
|---|---|---|
| G1 | On-pitch fouls committed per 90 | `type_name == "Foul"` and `countable_primary`. Off-pitch events (`dq_off_pitch_event`) are counted separately. |
| G2 | Cards | From the line-up card fields |

## 5. Not measurable from this data

- Off-ball movement, pressing intensity and positioning without the ball.
- Goalkeeper actions: their locations are placeholders.
- Shot end location as coordinates. Only the goal-zone tags exist.
- Expected-goals values: none are provided, and none is built here.
- Whether a player plays left or right in any single match is only weakly observable (C5).

## 6. Checks required before any feature is used (Phase 1.2b)

1. Every feature is computed on both bases. Basis criteria T05 to T07 are evaluated per feature.
2. Split-half reliability (odd against even matches) and team share of variance (ICC), on **all**
   eligible profiles under both eligibility scenarios. They are also reported within broad,
   validated groups only. Unvalidated positional zones are never the only stratification.
3. Duel-attribution sensitivity (T09) for A2, A5, A6, D2, D3 and D5.
4. R14 sensitivity (5 s and 10 s) for every family A to D feature.
5. Coordinate-complete exclusion counts for B1, B2, B6, B7 and C, by league.
6. Unit tests on hand-built event sequences for every definition above.
