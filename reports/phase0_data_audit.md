# Phase 0: Data feasibility and integrity audit

**Dataset:** Wyscout soccer match event dataset (Pappalardo & Massucco, 2019), CC BY 4.0. See
[`docs/data_provenance.md`](../docs/data_provenance.md).
**Run:** 2026-11-10, `python scripts/run_audit.py`. Every number below comes from
[`phase0/audit_results.json`](phase0/audit_results.json), which holds aggregates only.
**Scope:** this is an audit only. No features, clustering or similarity have been computed, and none
of the figures below is a statement about any player's style or ability.

## 1. Verdict

**The dataset is suitable for the intended study, within a narrower scope than the proposal
assumed.**

- It holds up as a basis for per-90, on-ball style features for outfield players in the five
  2017/18 domestic leagues.
- The counts reproduce the paper exactly.
- References between events, matches, teams and players are complete.
- Minutes can be rebuilt from line-ups, substitutions and red cards, and the event stream confirms
  them.

Five limitations shape the design (section 9):

1. Positions are a single static label per player.
2. About 10% of domestic duels have no player attached.
3. Goalkeeper event locations and shot end locations are placeholders.
4. The international tournaments were tagged differently.
5. There is one season, so league strength cannot be identified.

## 2. Files and integrity of the download

- All 7 required files matched the size and MD5 published by Figshare.
- Each Figshare article states CC BY 4.0.
- Extracted contents:
  - `events/`: 7 JSON files, 956 MB.
  - `matches/`: 7 JSON files.
  - `players.json`, `teams.json`, `competitions.json`, and two id-to-name CSV files.

## 3. Counts compared with the paper (Table 1)

| Competition | Matches | Paper | Events | Paper | Teams | Players listed¹ | Paper | Players with events |
|---|---|---|---|---|---|---|---|---|
| Spain | 380 | 380 | 628,659 | 628,659 | 20 | 619 | 619 | 557 |
| England | 380 | 380 | 643,150 | 643,150 | 20 | 603 | 603 | 514 |
| Italy | 380 | 380 | 647,372 | 647,372 | 20 | 686 | 686 | 533 |
| Germany | 306 | 306 | 519,407 | 519,407 | 18 | 537 | 537 | 473 |
| France | 380 | 380 | 632,807 | 632,807 | 20 | 629 | 629 | 541 |
| World Cup 2018 | 64 | 64 | 101,759 | 101,759 | 32 | 736 | 736 | 602 |
| Euro 2016 | 51 | 51 | 78,140 | 78,140 | 24 | 552 | 552 | 452 |
| **Total** | **1,941** | 1,941 | **3,251,294** | 3,251,294 | 142 | see below | 4,299 | 3,035 unique |

¹ Players named in a line-up or on a bench at least once.

- **Matches and events reproduce the paper exactly.**
- **Players per competition** match the paper exactly when "players" means everyone listed in
  line-ups and benches. That includes unused substitutes, so it is not the same as players who
  played.
- **The paper's total of 4,299 players is not reproduced.**
  - Summing the per-competition figures gives 4,362.
  - Counting unique players across all competitions gives 3,618.
  - `players.json` has 3,603 records.
  - The paper does not say how 4,299 was derived. This is recorded as unexplained, not corrected.
- Players with any recorded minutes: 3,037 (unique). Players with at least one event: 3,035.

## 4. Structure and referential integrity

- **Fields as they actually are.** A few differ from the paper's description:
  - `players.json` uses `shortName`, not `shortName2`.
  - Line-up `goals`, `yellowCards` and `redCards` are **strings**. Goals can be `"null"`.
  - Card fields hold the **clock minute of the card**, with `"0"` meaning no card.
  - The mapping CSVs list 10 event types, including *Interruption*, *Save attempt* and
    *Goalkeeper leaving line*, where the paper's Table 2 lists 7.
  - Every event type/subtype pair (35) and every tag (57) in the data appears in the mapping CSVs.
- **Integrity checks, all with zero failures:**
  - duplicate event ids;
  - events pointing to a missing match or team;
  - matches without events;
  - an event's team not among the match's two teams;
  - an event's player missing from `players.json`;
  - an event's player not in that match's line-up or bench, or listed for the other team.
- **Line-ups:** all 3,882 team-matches have `hasFormation = 1` and exactly 11 starters. Benches hold
  4 to 13 players.
- **Status:** all 1,941 matches are `Played`.
  - The domestic leagues are all `Regular`.
  - The World Cup has 1 `ExtraTime` and 4 `Penalties` matches. Euro 2016 has 2 and 3.
- **Seasons:** one `seasonId` per competition.
  - Domestic leagues run from 2017-08-04 to 2018-05-20.
  - The World Cup runs June to July 2018. Euro 2016 runs June to July 2016.
- **Minor defects:**
  - 14 events duplicate another event's content. Only their ids differ.
  - 5 rows have coordinates of -1 or 101.
  - 741 events have a single position (739 of them fouls).
  - 8,182 offside events have no subtype.
  - 147 events fall in the penalty shoot-out period and are excluded from playing time.
- **`players.json`:**
  - `currentTeamId` mixes int, null and the string `"null"`. It reflects the time of extraction,
    not the 2017/18 club, so each player's team must come from line-ups.
  - 15 players listed in line-ups have no record in `players.json`. None of them has any events.

## 5. Missing player attribution

226,038 events (7.0%) have `playerId = 0`.

| Type | Events with playerId 0 |
|---|---|
| Interruption (ball out, whistle) | 130,067 (expected: not a player action) |
| Duel | 83,200 |
| Free kick | 12,102 |
| Other types | 669 |

**Duels need attention.**

- In the five leagues, 9.6% to 10.3% of duels have no player.
- In the World Cup and Euro 2016 the figure is 0%.
- 99.93% of these unattributed duels have an opposite-team duel at the *identical* timestamp, and
  92.5% of those partner duels are attributed. By comparison, only 17.1% of attributed duels pair
  at an identical timestamp.

The evidence is consistent with these being the unidentified **counterpart side** of a duel that is
recorded for the opponent, rather than duels that were lost entirely. Even so, a player's duel
counts miss the duels in which their own side was not identified. That bias is similar in size
across the five leagues, but it may not be uniform across players. Duel volume features should be
treated with caution and tested in ablation.

## 6. Minutes reconstruction

**Method** ([`src/fpdna/audit/minutes.py`](../src/fpdna/audit/minutes.py)):

- Starters play from kick-off. Substitutes play from their substitution minute.
- A player's time ends at full time, when substituted, or at a red card, whichever comes first.
- Each period's actual length is the timestamp of its last event.
- Two measures are produced:
  - *Actual* minutes include stoppage time.
  - *Nominal* minutes cap each period at 45 minutes (15 in extra time).

**Clock convention, measured rather than assumed:**

- Substitution minutes run on a 0 to 90+ clock: the second half starts at 45, and stoppage time
  continues past 90 (up to 97 seen in regular matches).
- Substitutions at minute 46 (704 of them) are half-time changes. The substitute's first event has
  a median clock time of 45.7.
- Excluding half-time changes:
  - a substitute's first event comes a median of 0.75 minutes after the recorded minute;
  - the replaced player's last event comes 2.12 minutes before it;
  - **98.9%** of substitutions agree with the event timing to within one minute.
- Red cards: 338 foul events carry a red or second-yellow tag. 336 of them match a red-card minute in
  the line-up.

**Validation of the reconstructed minutes:**

| Check | Result |
|---|---|
| Player-match rows | 74,098 (42,367 full matches, 11,097 substituted off, 327 sent off, 20,307 unused) |
| Attributed in-play events outside the player's on-pitch window (±2 min) | 601 of 3,025,109 (0.020%), in 84 player-matches |
| Team minutes = 11 × match length − time lost to red cards | holds for 3,879 of 3,882 team-matches |
| Bench players with events but no substitution record (0 minutes) | 55 player-matches |
| Substitutions recorded with `playerIn = 0` | 8, in 3 Serie A matches |

- **Period lengths:**
  - First half: median 46.1 minutes, range 42.9 to 55.0.
  - Second half: median 48.6 minutes, range 44.2 to 59.0.
  - Three matches have a first half shorter than 44 minutes, which suggests the event log may be
    cut short there.
- **Actual against nominal:** in the domestic leagues, actual minutes run a median 5.6% above
  nominal. Per-90 rates will be computed on nominal minutes, with actual minutes kept for
  sensitivity checks.
- **Remaining defects (about 60 player-matches):**
  - Recommended rule for Phase 1: when a bench player has events but no substitution record, start
    their minutes at their first event, and flag the row.
  - When a team has an unmatched `playerIn = 0` substitution, use that substitution's minute instead.

## 7. Positions and roles

- **Position is a single, static label per player** (`role`: GK, DF, MD or FW). It comes from
  `players.json` and is described in the paper as the player's main role.
- Line-ups hold **no per-match position and no formation shape**.
- The data therefore cannot show a position change during a match, or between matches. Any such
  change can only be inferred from where a player's events happen.
- **Evidence from event locations.** This covers 1,450 outfield players with at least 900 minutes
  and at least 10 qualifying matches. A qualifying match means 60 or more minutes and 20 or more
  events. All locations are in the attacking-direction frame.

| Role | Players | Mean x, 5th to 95th percentile | Distance from centre line, 5th to 95th percentile | Spread between players (x) | Spread across one player's matches (x) |
|---|---|---|---|---|---|
| DF | 596 | 30.7 to 51.9 | 11.4 to 37.5 | 7.3 | 5.3 |
| MD | 565 | 43.2 to 63.5 | 3.8 to 30.6 | 6.6 | 5.0 |
| FW | 289 | 57.6 to 68.6 | 4.3 to 25.9 | 3.6 | 4.8 |

Spreads are standard deviations, in pitch-percentage units.

- **61% of DF players** have an average distance from the centre line above 20. This is consistent
  with "DF" mixing full-backs and centre-backs.
- Roles overlap little in average depth:
  - 0.5% of midfielders play deeper than the median defender;
  - 3.7% of midfielders play higher than the median forward.
- For forwards, one player's average position varies more from match to match than forwards differ
  from each other. Locations from a single match are noisy. Location features need season-level
  aggregation.
- **Implication:** comparing players within a role is not enough. Position groups should be refined
  from event locations, as the proposal planned. The share of players reclassified must be reported.

## 8. Feasibility of per-90 features

- **Volume:**
  - Median attributed events per 90 (at least 900 nominal minutes), regulation basis: DF 66 to 74,
    MD 70 to 75, FW 58 to 60, depending on the league. The actual basis gives medians within 0.6
    of these.
  - *Correction (2026-11-10):* an earlier version of this report divided all events, including
    stoppage time, by nominal minutes, and gave DF 71 to 78, MD 74 to 79, FW 60 to 64. That mixed
    an actual-time numerator with a regulation-time denominator. Both bases now pair consistently:
    - **regulation:** events in regulation time ÷ nominal minutes;
    - **actual:** all in-play events ÷ actual minutes.
  - Stoppage time holds 4.2% (Spain) to 6.0% (England) of attributed in-play events. Because this
    differs by league, mixing the bases would bias cross-league comparisons.
  - Matches average 1,654 (Spain) to 1,704 (Italy) events.
  - Passes per match run from 839 (Spain) to 888 (Italy).
- **Tags:**
  - 100% of passes carry an accuracy tag.
  - 99.9% of duels carry a won, lost or neutral tag.
  - The other details the proposal needs are present. As tags: key pass, through ball, high or
    low, interception, clearance, take-on side and counter-attack. As subtypes: cross, smart pass,
    launch, head pass and acceleration.
- **Coordinate frame verified.**
  - Paired duels at the same timestamp have x coordinates summing to a median of exactly 100, and
    95% sum to within ±2. Coordinates are therefore in each acting team's attacking direction.
  - Shots average x = 84.8.
- **Unusable locations:**
  - 100% of shot end positions are (0,0) or (100,100). Where a shot ended is available only through
    the goal-zone tags.
  - 100% of *Save attempt* and *Goalkeeper leaving line* start positions are corner placeholders.
- **Eligible outfield player-seasons** (five leagues, nominal minutes summed per player and league):

| League | Outfield with minutes | ≥ 600 | ≥ 900 | ≥ 1,500 |
|---|---|---|---|---|
| England | 477 | 339 | 306 | 234 |
| France | 501 | 355 | 306 | 229 |
| Germany | 440 | 312 | 269 | 182 |
| Italy | 494 | 351 | 306 | 218 |
| Spain | 507 | 359 | 319 | 221 |
| **Total** | 2,419 | **1,716** | **1,506** | **1,084** |

  - At 900 minutes this gives **1,506** player-seasons, not the roughly 2,000 the proposal
    estimated.
  - Per role at 900 minutes: DF 104 to 128 per league, MD 110 to 127, FW 55 to 72. The proposal's
    sensitivity checks at 600 and 1,500 minutes remain possible.
- **Player mobility:**
  - 74 players played for two or more teams in the same league.
  - 50 players appear in two or more of the five leagues.
  - 454 league players also appear in the World Cup or Euro 2016.

## 9. Limitations that could distort similarity

1. **One historical season.**
   - League strength cannot be identified.
   - League differences in style and in tagging cannot be separated. Per-match volumes differ by
     about 3% (events) and 6% (passes) between leagues.
   - Results are a 2017/18 snapshot, never a current assessment.
2. **The international tournaments are not comparable.**
   - They have no *Interruption* events and no unattributed duels, so they appear to have been
     tagged under a different scheme.
   - They involve national teams, a different season for Euro 2016, and at most 7 matches per team.
   - They should be excluded from the similarity space.
3. **Coarse, static roles.** DF covers both full-backs and centre-backs, and there is no per-match
   position. Without refinement, similarity within a role would partly measure position.
4. **Duel attribution gap.** About 10% of domestic duels have no player. Defensive volume features
   are biased downward by an amount that is unknown for each player.
5. **No off-ball information.** Pressing, movement and positioning without the ball cannot be seen
   in event data.
6. **Placeholder locations.** Goalkeeper actions and shot end positions carry placeholder
   coordinates. Goalkeepers are out of scope.
7. **Team and context dependence.** Volume features follow team possession. Possession can be
   derived from team event counts, but the team-adjusted view and the teammate-neighbour check are
   needed before any similarity is interpreted.
8. **Sample size.** Many squad players fall below 900 minutes, and the counts of eligible forwards
   per league are modest (55 to 72).
9. **Small data defects.** About 60 player-matches have incomplete substitution records, there are
   14 duplicated events and 5 out-of-range coordinates. They are small, but cleaning rules must
   state how each is handled.

## 10. Tests performed

`pytest` result: **42 passed** in total.

- 37 tests run without the dataset, and these run in CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)).
- 5 data-integration tests are marked `data`. They run only locally, against `data/raw/`.

- **Unit tests on synthetic fixtures:**
  - clock-minute mapping, including half-time changes, stoppage time and extra time;
  - minutes for starters, substitutes, sent-off players and unused substitutes;
  - the team-minutes identity;
  - flagging of events outside a player's on-pitch window;
  - JSON flattening, including `"null"` strings, offsides without a subtype and single-position
    events;
  - checksum verification and rejection of zip path traversal;
  - the manifest's integrity.
- **Repository hygiene:**
  - raw data, caches, archives, `.env` files, private notes and build artefacts are ignored;
  - project files are not ignored;
  - nothing under `data/` is tracked.
- **Data integration:** these tests skip automatically if the raw data is absent. They check that:
  - the pinned checksums match;
  - the counts reproduce Table 1;
  - referential integrity holds;
  - every team-match has 11 starters;
  - fewer than 0.1% of events fall outside a player's reconstructed minutes.
- `ruff` linting is clean.

## 11. Recommended next phase (needs approval)

**Phase 1: canonical tables and a pre-registered feature specification.** No modelling yet.

1. Cleaning rules: duplicates, out-of-range coordinates, bench players with events, `playerIn = 0`
   substitutions, and the penalty shoot-out period.
2. Canonical player-match and player-league-season tables with nominal and actual minutes, saved to
   ignored storage.
3. A position-group refinement rule based on event locations, with the reclassification rate
   reported.
4. A written feature specification: action mix, location, possession-adjusted per-90 rates. Each
   feature gets a data-quality note, for example duel features flagged because of the attribution
   gap.
5. Before any similarity is computed, pre-register the minute thresholds, the split-half retrieval
   protocol (odd and even matches) and the random baseline.

Decisions needed:

- confirm that the World Cup and Euro 2016 are excluded from the similarity space;
- confirm that nominal minutes are the per-90 basis;
- confirm the player-league-season unit for players who moved between leagues.
