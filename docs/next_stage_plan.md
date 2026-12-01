# Next research stage: planning memo (documentation only)

**Written:** 2026-11-17, after PR #14 (WP7 R1-R4, merge `12547b2`). **Status: proposal.** Nothing here
is approved, preregistered or implemented. No dataset was downloaded, no similarity, ranking, cluster
or embedding was computed, and the representation is not changed. Facts about third-party data come
from public web pages read on 2026-11-17 and are marked **verify** where a primary source (licence
text, repository) must still be read before any decision.

**Goal:** move from *same-player identity consistency* toward defensible, explainable *style
similarity between different players*, without overstating what exists.

**Update 2026-11-19 (WP8-0):** the external-data facts and the recommended sequence below were
**corrected and superseded by [`wp8_0_feasibility_memo.md`](wp8_0_feasibility_memo.md)**, which reads
the StatsBomb licence, `competitions.json`, specifications and the Wyscout collection at source (with
access dates). Where this plan and the memo differ, the memo governs. Notable corrections: the 2015/16
Big-5 StatsBomb release has competition entries for **all five leagues** and an announced 1,826 matches,
but a third-party issue reports only about **1,551 indexed matches** (Bundesliga 34 of 306), so coverage
is **unverified**; and the StatsBomb user agreement is **restrictive** (no redistribution, no commercial
exploitation of the data or derived analysis, logo attribution), so **written permission is the prudent
path before any public display** (no legal conclusion is drawn either way).

---

## 1. Where the evidence stands (WP6 + WP7)

| Question | Status | Evidence | Kind |
|---|---|---|---|
| Stable individual identity information within a season | **Supported** | WP6 H1-H3, preregistered; ν 0.859 | Preregistered |
| Recognition among teammates of the same role and width class, non-location features only | **Supported** | WP7 R1, ν 0.792; ADD-2 lower bound 0.647 | Preregistered (post-WP6 design) |
| Retrieval across temporally separated parts of a season | **Supported, reduced** | WP7 R2, ν 0.636; interleaved control 0.746 | Preregistered (post-WP6 design) |
| Team, position and deployment matter | **Yes** | WP6 oracles (B5 0.451 against 0.590); location alone 0.845 within team; R3 team top-1 93.7% | Descriptive |
| Selection of features on the same players | Screen stable; optimism unmeasured | WP7 R4 | Descriptive |
| Generalisation to other seasons, providers, new teams | **Unproven** | none | not tested |
| Similarity between different players | **Not validated** | none | not tested |

ν values from WP6 and WP7 use different representations, galleries, nulls and populations; differences
between them are descriptive, not measured losses of signal. The ν ≥ 0.10 bar is lenient: the verdicts
show that identity signal exists, not that the representation is good.

**Why identity retrieval is not enough.** Recognising the *same* player is necessary, not sufficient.
A representation can separate players perfectly (by deployment, by team habits, by noise-level
idiosyncrasies) and still produce meaningless neighbours.

---

## 2. Workstream A: external data feasibility (no download yet)

### A.1 What the existing features require
From `docs/feature_spec.md`: per-event start and end coordinates; event types with Wyscout-specific
subtypes (smart pass, head pass, high pass or launch, acceleration, ground attacking/defending and
loose-ball duels, air duels, clearance); lineups and substitution times (interval exposure ±2 min);
team possession context (D1 variants); stable player and team identifiers; match date and period.
A5 and D2 include duels, and about 10% of Wyscout duels have no player (R07). Several features (B3,
B5, B8, A3) depend on provider-specific tags and **cannot be reproduced one-to-one elsewhere**.

### A.2 Candidate sources (corrected 2026-11-19; see the memo for evidence grades and sources)

| Rank | Source | Verified coverage and terms | Fit | Main issues |
|---|---|---|---|---|
| 1 | **StatsBomb Open Data, 2015/16 Big 5** | `competitions.json` lists 2015/2016 for all five leagues; StatsBomb announced 1,826 matches, 98 teams, about 2,500 players; open issue #59 reports about 1,551 currently indexed matches (Bundesliga 34 of 306; event and lineup files reportedly still present; unverified) | Full-season events with coordinates; different season and provider | Restrictive user agreement; 15 of 23 Gate 1 columns directly reproducible, 8 only approximately; minutes must be derived; no birth date in the lineup spec |
| 2 | StatsBomb other seasons | Entries exist (La Liga 2004/05 to 2020/21, Ligue 1 2021/22 and 2022/23, others) but full-season status is not stated | Unknown | Needs a metadata-only check; do not plan on it |
| 3 | Wyscout public collection (v5) | CC BY 4.0; 2017/18 only (plus World Cup 2018, Euro 2016); birth dates included | Already used | No second season |
| 4 | PFF FC World Cup 2022 | Not read at source | Tournament, short | Same weaknesses as R5 |
| 5 | Commercial feeds | Licensed | Full seasons | Cost, redistribution limits |

### A.3 Identity and coverage requirements
- **Cross-provider player matching** (only needed if the same players are compared across providers):
  name normalisation, club, season, birth date or position, with manual review of every match.
  Wyscout's public player table has birth dates; whether the other source does is **verify**.
- **Within-provider new season** needs no matching but needs the **same eligibility**: ≥ 900 regulation
  minutes and ≥ 450 per half. Free sources rarely provide a full league-season.
- **Realistic coverage:** partial seasons give fewer qualifying players and lower reliability (WP6 found
  more minutes means better recognition), so any external test starts with a coverage audit
  (players per league, minutes distribution), not with retrieval.

### A.4 What an external test could and could not claim
- A **new provider** requires a new feature build and mapping, so it tests the *idea* of the
  representation, not the frozen features. Any non-reproducible feature must be dropped by a rule
  written *before* looking at results.
- A **new season from the same provider** would be the clean test (features reproducible) but is not
  publicly available.
- Licence limits decide what may be committed: raw data stays out of Git in every case; aggregates
  only; attribution as each licence requires.

### A.5 Recommended A deliverable (documentation only)
A verified **feasibility memo**: for each candidate the licence text, competitions and seasons
actually available, full-season coverage, field list against `feature_spec.md`, identifier
availability, and a go/no-go. No download.

---

## 3. Workstream B: Phase 3 player-to-player similarity validation (design only)

### B.1 What "style similarity" will mean
Two players are stylistically similar if, **in comparable roles and contexts**, they distribute their
actions alike: what they do (action mix), how they pass, where they operate and how much they
participate. It is defined by the frozen representation's blocks, not by outcomes. Three versions must be
kept apart and reported separately: (i) **unconditional** neighbours, (ii) **role-conditional**
neighbours (same coarse role), (iii) **team-blind** neighbours (teammates excluded), because team and
deployment inflate (i).

### B.2 Style against ability and performance
- No outcome variables in the representation (already so: no accuracy, win rates or key passes).
- Treat ability and context as **confounders to test**, not assumptions: for neighbour pairs, compare
  difference in minutes, team strength and league against random same-role pairs. If neighbour
  closeness tracks team strength or minutes, the "style" is partly status or deployment.
- Wording discipline: "plays similarly to", never "as good as" or "replacement for".

### B.3 Evaluating neighbour quality with no ground-truth label
No single test suffices; use independent, pre-specified lines of evidence, each reported even if
unfavourable:
1. **Necessary conditions (already met in part):** identity retrieval (WP6/WP7).
2. **Neighbourhood reliability (internal, no external data):** do a player's *neighbours* computed from
   odd matches agree with those from even matches, beyond what role, team and league alone give?
   (A different property from identity: it concerns *other* players.)
3. **Context-shift stability:** do neighbours persist when the player's context changes (early against
   late season; the few movers, descriptive only)?
4. **Negative controls and baselines:** role-only, role + width, location-only, minutes-only and shuffled
   neighbours must be beaten by a pre-declared margin.
5. **Independent validation targets (if obtainable):** expert or coach judgements. A small, blinded
   **triplet task** is the strongest option: for sampled query players, raters choose which of two
   candidate players (model neighbour against a matched foil from the same role and league) plays more
   like the query, without seeing model output. Alternatives: published positional or archetype labels
   from a separate source (weak, coarse), and external data (workstream A).
6. **Do not** invent a similarity label from the same features (circular).

### B.4 Confounding risks and controls
Team (squad composition and system), role (coarse DF/MD/FW only), league (provider and tagging
effects) and deployment (coach-assigned side and depth) all shape the features. Controls: report
neighbour composition (share of teammates, same-league and same-role neighbours against chance),
team-blind and role-conditional versions, stratified evaluation by role and league, and the exposure
effect (low-minute players get noisier neighbours).

### B.5 Interpretation, explanation and uncertainty
- **Explanation:** decompose a pair's distance by block (action mix, passing, location, volume) and by
  feature against the role distribution, so a user sees *why* two players are close.
- **Uncertainty:** resample matches to give an interval for each distance and a **rank interval** for a
  neighbour; show split-half neighbour agreement; mark low-exposure players; never display a point
  similarity score alone.
- **Scope statement on every output:** one season, one provider, style not quality, not a
  recommendation.

### B.6 Preventing cherry-picking
- Evaluate on a **pre-declared, seeded random sample of query players, stratified by role and league**;
  publish all results, including the worst cases.
- Any famous-player examples come from a list **fixed before viewing any output**, are labelled
  illustrative, and are never used to judge or tune the representation.
- No representation, weight or threshold change after viewing neighbours. A change creates a new
  version and needs a fresh locked holdout (for example a team subset reserved before development),
  acknowledging that Gate 1 saw all teams.
- Preregister the protocol, metrics and failure criteria before computing any neighbour list.

---

## 4. Comparison

| | A. External data feasibility | B. Phase 3 validation design |
|---|---|---|
| Scientific value | Enables the only test of generalisation to new seasons or sources | Defines what "similar" means and how to judge it; the core of the final product |
| Feasibility now | High (read-only research, one memo) | High as a document; execution depends on a validation target |
| Data needs | None for the memo; later a full-season source, which may not exist freely | Internal data suffices for B.3 items 1-4; item 5 needs raters or external data |
| Risk | Findings may be negative (no free full season) | Drafting without knowing which validation targets exist risks an untestable protocol |
| Contribution to the final project | Bounds the claims (generalisation) | Determines whether a similarity feature is defensible at all |

They are complementary: A decides which validation targets in B exist, and B defines what A's data
must support.

## 5. Recommended path (revised 2026-11-19)

**WP8-1 is complete (2026-11-19): Phase 3 Tier 1 protocol v1.0 FROZEN**,
[`phase3_similarity_protocol.md`](phase3_similarity_protocol.md). Gate 4 decisions G4.1-G4.10 approved by
Diogo (frozen Wyscout representation; role × width primary gallery; two within-half top-5 neighbourhoods;
practical threshold S_5 > 1.0 decided by the one-sided 95% team-cluster bootstrap lower bound; context
alignment and hubness descriptive; provisional language). **Not authorised:** G4.11 Tier 2 (recruitment,
data use, execution), **G4.12 implementation and execution of Tier 1**, G4.13 StatsBomb, G4.14 mover pilot
and R5. Review history: [`phase3_protocol_review_v0_2.md`](phase3_protocol_review_v0_2.md).

The earlier proposal (a feasibility memo, then a protocol draft) is replaced by a sequence that
starts the first player-to-player study early. Details, claims and limits of each step are in the memo
(sections 6 to 9).

1. **WP8-1, documentation:** write and freeze the **Phase 3 Tier-1 preregistration** (neighbourhood
   reproducibility, role and team confounding, explanation and uncertainty, anti-cherry-picking
   rules). **In parallel, Diogo registers with StatsBomb and asks in writing** whether non-commercial
   portfolio display of aggregated results is allowed, and identifies 3 to 5 prospective expert raters.
2. **WP8-2, the first similarity study (internal, explicitly provisional):** run the preregistered
   Tier-1 study on the existing Wyscout 2017/18 data. It can support reproducibility and confounding
   statements only, not that neighbours are stylistically similar.
3. **WP8-3, blinded expert triplet pilot:** the first independent evidence of style similarity, with a
   frozen protocol and thresholds fixed in advance.
4. **WP8-4, conditional:** StatsBomb 2015/16 replication and cross-provider test, only if the licence
   answer is acceptable. It tests a redesigned common-subset representation, never the frozen one.

The mover test (52 players; 29 with at least 300 minutes at both teams) and the World Cup build stay
optional and unauthorised. **Decisions needed from Diogo:** authorise G4.12 (implement and run WP8-2
once); send the StatsBomb registration and clarification request (optional, separate); decide later on a
small rater study (G4.11); keep R5 and the mover pilot optional.
