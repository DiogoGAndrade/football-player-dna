# WP8-0 memo: external-data feasibility and preliminary Phase 3 validation concept

**Written:** 2026-11-19; **revised 2026-11-19 (coverage ledger and licence wording, section 1a).**
**Status:** read-only assessment; **proposal, nothing approved or preregistered.**
No dataset was downloaded, no licence accepted, no data pipeline written, and no distance, similarity,
ranking, embedding or dashboard computed. The frozen WP6/WP7 findings are unchanged.

**Evidence grades used throughout**
- **[V]** verified by reading the primary source on 2026-11-19 (source and access date in section 7).
- **[A]** arithmetic or logical consequence of verified facts.
- **[I]** inference, not stated by a source.
- **[?]** unknown; needs a further check before any decision.

---

## 1. Corrections to the earlier plan (`docs/next_stage_plan.md`, 2026-11-17)

| Earlier statement | Corrected |
|---|---|
| StatsBomb free La Liga data is "mainly the Messi release" and the 2015/16 Big-5 release "verify whether full seasons" | **[V]** `competitions.json` (80 entries, read directly) lists **2015/2016 for all five leagues**: La Liga (11/27), Premier League (2/27), Serie A (12/27), 1. Bundesliga (9/27), Ligue 1 (7/27). **[V]** StatsBomb's own post *announced* "1,826 matches, 98 teams, ~2,500 players". **The first version of this memo inferred "full seasons in all five leagues" from arithmetic. That inference is withdrawn for the current repository:** an open issue reports that the *indexed* matches are fewer (section 1a). |
| "Free for public use under a registration and user agreement; terms to verify" | **[V]** The agreement text was read in full; it is **restrictive** (section 3 below), notably for any public portfolio use. |
| StatsBomb specification facts "to verify" | **[V]** from the 2019 specification PDFs (events v4.0.0, lineups v2.0.0): see section 4. They are dated May 2019; the live data may have evolved **[?]**. |

## 1a. StatsBomb 2015/16 Big 5 coverage ledger (revised after hudl/open-data issue #59)

Issue #59 ("Bundesliga 2015/16 match file appears to contain only 34 matches instead of full season",
https://github.com/hudl/open-data/issues/59), read on 2026-11-19; **status: open**. It was filed and
commented by **third-party users**, not by StatsBomb. Its statements are **reports [R]**, not facts I
verified: I did not download the match, event or lineup files.

| Layer | What is known | Grade |
|---|---|---|
| **Announced coverage** | StatsBomb's 2023 post: 1,826 matches, 98 teams, ~2,500 players for the five leagues. The post gives no per-league breakdown | **[V]** that the claim was made; its content is StatsBomb's claim |
| **Competition entries** | `competitions.json` lists 2015/2016 for all five leagues. The 9/27 (Bundesliga) entry has `match_available` 2024-05-19 (the issue says the entry is unchanged) | **[V]** |
| **Currently indexed matches** (`data/matches/<competition>/<season>.json` on master) | Reported by the issue author: Premier League 380, La Liga 380, Serie A 380, **Ligue 1 377**, **Bundesliga 34**; total **1,551** against 1,826 announced | **[R]** (one user, confirmed by a second) |
| **Cause (reported)** | A commenter traced it to the bulk export of 2026-05-26 (commit `b0bc9f2`, "Added 1647 new games, updated 1213 games"): `matches/9/27.json` went from 306 matches (2023 commits) to 34, exactly Bayer Leverkusen's fixtures, suggesting a Leverkusen-only filter | **[R]** |
| **Available event and lineup files** | The same commenter reports that all 272 dropped Bundesliga matches still have `events/<id>.json` and `lineups/<id>.json` on master (examples given), and that in the whole repository only 274 event/lineup files lack an index entry (272 Bundesliga, 1 La Liga 2007/08, 1 FA WSL 2018/19), every indexed match having its files | **[R]**, not independently verified |
| **Not verified by me** | Any per-league match count; whether the 272 files exist and are complete; the 3 Ligue 1 matches missing from the reported index (not discussed in the issue); schema and quality of those files; player and team counts | **[?]** |

**Consequences**
- The repository is **mutable** (bulk updates through 2026). Any future use must **pin and record a
  commit hash** and must not discover matches only through the `matches/` index.
- A usable Bundesliga 2015/16 would need the 306-match index restored upstream or recovered from an
  older commit (the issue cites `b878744`), then **checked** against event and lineup files.
- Until a metadata-and-file-existence check is done, the defensible statement is: **five competition
  entries exist and StatsBomb announced full seasons, but the currently indexed coverage is reported to
  be about 1,551 of 1,826 matches, and full-season coverage is unverified.** If the Bundesliga files
  are not usable, a four-league study (about 1,517 indexed matches) is conceivable but would change
  the league mix against the Wyscout data.
- This changes nothing in the WP6/WP7 findings.

**Licence: README against Agreement (two distinct documents).** The **README** states the data is
"freely available for public use for research projects and genuine interest in football analytics" and
asks that published research, analysis or insights credit StatsBomb with its logo **[V]**. The **Public
Data User Agreement** adds binding terms: no distribution, reproduction or provision of the data to
third parties (1.2.1), no commercial exploitation of the data "or any analysis derived" (1.2.2), logo
attribution (1.4), data ownership (7), and a statement that analyses "may be shared publicly" **[V]**.
These are not contradictory, but **whether a particular public, non-commercial portfolio display is
allowed depends on wording and facts that cannot be settled here** (for example what counts as
commercial exploitation of derived analysis). This memo draws **no legal conclusion either way**. The
prudent path is to **obtain written permission before publishing any potentially restricted
StatsBomb-derived material**, and meanwhile to keep raw data and player-level tables private and
commit only aggregates.

---

## 2. Ranked shortlist of external datasets

| Rank | Dataset | Why | Verdict |
|---|---|---|---|
| **1** | **StatsBomb Open Data, 2015/16 Big 5** (five competition entries; **announced** 1,826 matches; **currently indexed about 1,551, reported**; full-season status unverified) | The only free source with near-full league-seasons, event coordinates and a similar league structure; a different season (two years earlier) and provider | **Serious but uncertain candidate: mutable repository, coverage to verify, restrictive agreement, provider differences** |
| 2 | StatsBomb other seasons (La Liga 2004/05 to 2020/21; Ligue 1 2021/22 and 2022/23; MLS 2023, etc.) | Many entries exist **[V]**, but whether each is a full season or a subset of matches is **not stated in `competitions.json`** **[?]** | Unverified; do not plan on it. Needs a metadata-only check of the match lists |
| 3 | Wyscout public dataset (figshare collection v5, posted 2020-01-28) | **[V]** One season (2017/18) of five leagues plus World Cup 2018 and Euro 2016; CC BY 4.0; birth dates included; **no other season** in the collection | Already used. Gives no new season. Its tournaments are the short-sample R5 option (G3.6, not approved) |
| 4 | PFF FC World Cup 2022 free release | Event and tracking data for a tournament **[V from a search snippet only; terms not read]** | Same weaknesses as R5 (at most 7 matches per team, tournament context). Not assessed further |
| 5 | Commercial feeds (Wyscout, Opta, StatsBomb) | Full seasons, many years | Out of scope: licence cost and redistribution limits **[I]** |

No credible source offering a materially better validation opportunity than rank 1 was found. SoccerNet
and Metrica samples were not assessed **[?]**.

---

## 3. StatsBomb licence and usage constraints (verified)

Source: the "StatsBomb Public Data User Agreement" (`LICENSE.pdf` in the repository; standard terms
last updated 8 September 2023), read in full from the PDF text **[V]**.

| Topic | What the agreement says **[V]** | Consequence |
|---|---|---|
| Purpose | Free data "to encourage and facilitate research"; analysis may be "shared publicly" (the README separately encourages public research use) | Research use is the intended case |
| Registration | StatsBomb "ask[s]" users to register (name and email) via its resource centre | A user step, not done here |
| Redistribution | The user may not "edit, distort, distribute, reproduce, sell or in any way provide the data to any external or third party" (1.2.1) | **Raw data and player-level tables must stay out of Git and any public site.** Aggregates only |
| Commercial use | The user may not "commercially exploit the data or any analysis derived from the use of the Service" (1.2.2) | **Open question for a public portfolio or any scouting product** (what counts as commercial is not defined). No legal conclusion is drawn here; **written clarification from StatsBomb is the prudent route before publishing** |
| Attribution | Publications "formed from StatsBomb Data" must carry the StatsBomb brand logo (1.4); the README also asks to state the source as StatsBomb | Required on any public output |
| Ownership | All data is StatsBomb's property; no licensing, sale or exploitation without prior written consent (7) | Same as above |
| Continuity | StatsBomb may withhold the service at any time and suspend users (2.1, 6) | Do not make the project depend on continued access |
| Warranties | "As is"; no warranty of accuracy or completeness (3) | Data quality is unwarranted; add our own audit |

**Wyscout public dataset [V]:** CC BY 4.0 with citation of Pappalardo et al. (2019) (and PlayeRank) as
requested by the collection page. Far more permissive than StatsBomb's agreement.

**Consequence for the project (not legal advice):** keep raw data and player-level tables private and
commit aggregates only. For any **public** display of StatsBomb-derived material, **seek written
permission first**; this memo neither asserts that such use is prohibited nor that it is permitted. The
Wyscout-based work is unaffected.

---

## 4. Verified StatsBomb content relevant to the features

From the 2019 specification PDFs **[V]** unless marked:

- **Pitch coordinates:** (x, y) with the centre at (60, 40), so a **120 × 80** frame (the page's own
  example); Wyscout uses [0, 100] percentages **[V]**.
- **Events** include Pass, Carry (with `end_location`), Dribble, Duel (types *Aerial Lost*, *Tackle*),
  Pressure, Ball Recovery, Interception, Clearance, Block, Shot, Foul Committed/Won, Ball Receipt,
  Miscontrol, Dispossessed, Substitution, Player On/Off, Starting XI, Tactical Shift.
- **Pass attributes:** `length`, `angle`, `height` (Ground, Low, High), `end_location`, `cross`,
  `switch`, `cut-back`, `shot-assist`, `technique` (including *Through Ball*), `body_part` (including
  *Head*), `recipient`.
- **Every event** carries `team`, `player`, `position` at the time of the event, `location`,
  `play_pattern`, `under_pressure`, `counterpress`, `possession`.
- **Lineups v2.0.0:** `player_id`, `player_name`, nickname, jersey number, **country**; **no birth date,
  position or minutes in this spec version**. Minutes would have to be derived from Starting XI,
  Substitution and Player Off/On events and periods **[I]**, then checked against the data.
- **Identifiers** are StatsBomb's own; there is no Wyscout key **[V by absence]**.
- **Caveats:** the PDFs are from May 2019 and the repository is updated through 2026 **[V]**, so the
  current schema and any extra fields must be checked on a small sample later **[?]**; the PDF text
  contains encoding damage in names, so name matching needs normalisation **[V]**.

---

## 5. Feature-compatibility assessment (existing Wyscout features against StatsBomb)

Classes: **D** directly reproducible (same definition, rescaling only); **A** reproducible only by
approximation (different definition or provider-specific tag); **N** cannot be reproduced.
Assessment is **[I]** from the specification, not tested on data.

| Feature (`docs/feature_spec.md`) | Class | Note |
|---|---|---|
| A1 pass share | **A** | Passes are direct, but Wyscout's "open-play actions" denominator differs from StatsBomb's richer event set (carries, pressures, receipts); the denominator must be redefined to mimic Wyscout, and set pieces excluded through `play_pattern` |
| A2 take-on share | **A** | Wyscout "ground attacking duel" is broader than a StatsBomb Dribble |
| A3 carry share (proxy) | **A / N** | Wyscout only has tagged accelerations; StatsBomb records all carries. Different semantics, not a proxy for the same thing |
| A5 defensive-action share | **A** | Tackles, interceptions, clearances map; StatsBomb adds Pressure and Block, which Wyscout does not log; the mapping rule must be fixed in advance |
| A6 aerial share | **A** | Aerial Lost is a duel type; aerial wins appear as attributes on other events, so the share is asymmetric |
| B1, B2, B6, B7 (forward, long, progressive, final-third-entry share) | **D** (after a unit convention) | Start and end coordinates exist; thresholds in metres depend on a pitch-size convention (Wyscout used 105 × 68 m; StatsBomb units are a nominal 120 × 80 frame), as in WP6 |
| B3 high-pass share | **A** | Wyscout "High pass or Launch" against StatsBomb height *High Pass* |
| B4 cross share | **D** | `cross` flag |
| B8 head-pass share | **D** | `body_part` Head |
| B5 smart-pass share (not in Gate 1) | **A** | *Through Ball* is similar but not the same |
| C1, C5 zone and side | **D** (check orientation) | Start locations exist; axis orientation and the left/right convention must be verified **[?]** |
| C3, C4 depth and width | **D** | Needs all outfield players' event locations per match, as now |
| D1 actions per 90 | **A** | The level depends on each provider's tagging density; rank standardisation within provider partly absorbs it, but not the shape |
| D2 defensive actions per 90 | **A** | Same reason |
| Exposure and minutes (Phase 1.2a: lineups, substitutions, ±2 min) | **A** | Derivable from events, but the whole exposure and eligibility logic would be rebuilt and re-audited |

**Summary (counting the 23 Gate 1 columns, the folded grid being 6):** **15 are directly reproducible**
after unit and orientation checks (B1, B2, B4, B6, B7, B8, the 6 grid columns, C3, C4, C5), **8 only by
approximation** (A1, A2, A3, A5, A6, B3, D1, D2), and A3 may not be reproducible in meaning at all.
Even the "direct" columns inherit provider differences in coordinate capture. A StatsBomb run therefore
uses a **redesigned, "common-subset" representation**, and the 8 approximate columns need a rule written
before any data is seen.

## 6. What an external test can and cannot support

**Do not treat a new provider with a redesigned feature set as validation of the frozen Wyscout
representation.** Three distinct designs, with their claims:

| Design | Needs | Can support | Cannot support |
|---|---|---|---|
| **A1: StatsBomb 2015/16 split-half replication** (a WP6-style identity test inside StatsBomb with a pre-declared common-subset representation) | StatsBomb access, minutes derivation, common-subset spec | Identity consistency reappears in an independent provider, season and set of matches (conceptual replication) | That the frozen Wyscout representation works there; independence of players (many play in both seasons); style similarity |
| **A2: Cross-provider same-player test** (2015/16 StatsBomb against 2017/18 Wyscout, players present in both) | A1 plus player matching (name, club, nationality, with manual review) | Whether identity signal survives a provider change and a two-year gap in a common-subset representation | Pure style stability: provider differences, ageing, club moves and role changes are all confounded; the match sample is only the players in both datasets **[?]** |
| A3: Frozen-feature transfer | Not possible | n/a | 8 of 23 columns need approximation, so the frozen representation itself cannot be tested |

**Risk of confusing provider with style:** tagging density, event definitions, pitch scaling and
exposure derivation differ. Mitigations: within-provider standardisation, a pre-declared common-subset
representation, a provider-only control (shuffle players within provider) and reporting results per
provider and per feature block. Provider effects can never be fully separated from style.

**Expected coverage [I]:** at most the announced 1,826 league matches (the structure of the Wyscout
2017/18 data), but the *currently indexed* coverage is reported to be 1,551 (section 1a), so the number
of players above the 900-minute rule is **[?]** until coverage is verified and minutes are derived.

---

## 7. Sources and access dates (all accessed 2026-11-19)

- StatsBomb Open Data repository README: https://github.com/hudl/open-data (read through a fetch tool).
- StatsBomb Public Data User Agreement (standard terms, 8 September 2023):
  https://github.com/hudl/open-data/blob/master/LICENSE.pdf (full text read from the saved PDF).
- `competitions.json` (80 entries, raw file, read directly in the browser):
  https://raw.githubusercontent.com/hudl/open-data/master/data/competitions.json
- StatsBomb post "The 2015/16 Big 5 Leagues Free Data Release: La Liga" (archive page dated 28 June
  2023): https://blogarchive.statsbomb.com/news/the-2015-16-big-5-leagues-free-data-release-la-liga/
- Specifications in `https://github.com/hudl/open-data/tree/master/doc`: *Open Events Structure and
  Data Specification v4.0.0* (8 May 2019), *Open Lineups Specification v2.0.0* (1 May 2019),
  *Data Specification v1.1* (13 May 2019).
- Wyscout collection: https://figshare.com/collections/Soccer_match_event_dataset/4415000 (version 5,
  2020-01-28; the page was readable in the browser, not through the fetch tool).
- Pappalardo et al. (2019), *Scientific Data* 6:236 (open copy):
  https://pmc.ncbi.nlm.nih.gov/articles/PMC6817871/ (CC BY 4.0; 2017/18 plus World Cup 2018 and Euro
  2016; `birthDate` field; coordinates in [0, 100]).
- hudl/open-data issue #59 (Bundesliga 2015/16 index reduced to 34 matches; third-party report, open):
  https://github.com/hudl/open-data/issues/59 (read 2026-11-19 in the browser; files not checked).
- Earlier search snippets (PFF FC World Cup 2022, StatsBomb Messi release) were not read at source and
  are not relied on.

---

## 8. Preliminary Phase 3 validation concept (no distances computed)

### 8.1 Four separate questions (never merge them)
1. **Neighbourhood reproducibility** (necessary): a player's nearest-neighbour set computed from
   disjoint sets of matches agrees beyond what chance, role, team and league give. Internal, no new data.
2. **Role and team confounding:** how much of reproducibility is explained by team, role, league,
   deployment and exposure. Reported as composition against chance and as team-blind and
   role-conditional versions.
3. **Explainability of distances:** decomposition by block and feature, and a rank interval, so a pair
   can be explained and its uncertainty shown.
4. **Independent evidence that two players play alike:** something not derived from the same features.
   **Questions 1 to 3 are necessary but not sufficient for this.**

### 8.2 Independent validation targets (feasibility)
| Target | Feasibility | What it supports | Weaknesses |
|---|---|---|---|
| **Blinded expert triplet study** | Feasible as a **small pilot**: for each query, experts choose which of two candidates plays more like the query; candidates are a model neighbour and a foil matched on role, league, minutes and league-level team strength; presentation order and model identity hidden | Agreement of the representation with human football judgement | Needs 3 to 5 qualified, willing raters; knowledge of the players (famous-player familiarity) must be controlled by sampling non-famous players; no video rights, so raters rely on knowledge or neutral descriptors; inter-rater agreement may be low, which would itself weaken the target; light consent and data-protection handling; power is modest **[I]** |
| Cross-provider identity (A2) | Conditional on the StatsBomb licence and registration | Provider-robust identity | Not similarity; confounds listed above |
| Movers within a season | Descriptive only: 52 players, 29 with at least 300 lower-bound minutes at both teams, 20 with at least 450 | Team-independence of identity | Underpowered; non-random transfers; time separation |
| Published role labels or third-party "similar player" lists | Weak | Coarse sanity check | Coarse; third-party tools are not independent of event features; licences unknown **[?]** |
| Famous-player examples | **Not a validity target** | Illustration only after the study | Cherry-picking risk |

### 8.3 Safeguards (unchanged from the plan)
Seeded, role- and league-stratified query sample; all results published, including the worst; any
named-player examples fixed before viewing and labelled illustrative; no representation change after
viewing neighbours; every score shown with an interval and a scope statement (one season, one provider,
style not quality).

---

## 9. Realistic path: A, B and C compared

| | A. External data and cross-provider evaluation | B. Internally validated, provisional prototype | C. Limited external expert evaluation |
|---|---|---|---|
| Question answered | Does identity signal survive a provider and season change? | Are neighbour sets reproducible, explainable and confounder-aware? | Do experts agree the neighbours play alike? |
| Data and permissions | StatsBomb registration, clarification for public use, new feature build | None new | Volunteer raters, consent, protocol |
| Effort | High (minutes derivation, mapping, matching) | Moderate | Moderate, after B produces candidates |
| Main risk | Licence, provider confounding | Reproducible but meaningless neighbours | Low rater agreement, small sample |
| Claims if it succeeds | Identity is not a Wyscout-2017/18 artefact (for a common-subset representation) | Neighbourhoods are stable and not just team or role; **explicitly provisional** | The representation agrees with expert judgement (the first independent evidence of style similarity) |
| Cannot support | Frozen-feature transfer; style validity | That neighbours are stylistically similar | Generalisation to other seasons or providers |

### Recommended sequence (the first player-to-player study is not postponed)
1. **WP8-1 (immediate, documentation): write and freeze the Phase 3 Tier-1 preregistration**
   (neighbourhood reproducibility, confounding diagnostics, explanation and uncertainty, safeguards).
   In parallel, **Diogo's low-cost actions:** register with StatsBomb and **ask in writing** whether
   non-commercial portfolio display of aggregated results is permitted (this has external lead time,
   so start it now), and identify 3 to 5 prospective expert raters.
2. **WP8-2 (the first similarity study, B):** run the preregistered Tier-1 study on the existing
   Wyscout 2017/18 data. Label it **provisional**: reproducibility and confounding only.
3. **WP8-3 (C pilot):** a small blinded triplet study using candidates from WP8-2, with a frozen
   protocol and pre-declared agreement and acceptance thresholds.
4. **WP8-4 (A, conditional):** the StatsBomb replication (A1) and cross-provider test (A2) only if
   the licence clarification is acceptable and the first steps justify the effort. Start with a
   metadata-only coverage check, still without a data build.

The mover test and the World Cup build stay optional and unauthorised.

**Decisions needed from Diogo:** (1) approve WP8-1; (2) register with StatsBomb and send the
licence-clarification request (an action only Diogo can take); (3) whether a small blinded rater study
is acceptable in principle and who the raters could be; (4) keep R5 and the mover pilot optional.
