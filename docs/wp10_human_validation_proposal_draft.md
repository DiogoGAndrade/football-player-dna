# WP10 (proposal, v0.1 DRAFT): independent expert validation feasibility pilot

**Status: proposal for Diogo's decision. Nothing is authorised, recruited, collected or generated.** Written
2026-11-22 after WP9 (PR #20, merge `8045dfd`). This is a **newly registered exploratory human-validation
study**, not a retroactive execution of the original Tier 2 protocol (G4.11), whose prerequisite (C1
supported) was not met and which stays unauthorised. WP8 and WP9 results are not reinterpreted.

## 1. Question
Do independent football experts judge the model's proposed neighbours to be more similar in playing style
than comparable non-neighbours? Internal reproducibility (WP8/WP9) says the lists are partly stable; it says
nothing about whether they are *right*. The pilot tests **feasibility** (can we get usable, agreeing
judgements?) and gives a first, uncertain reading of model agreement. It does not confirm validity.

## 2. Design (small, blinded, triplet)
- **Evaluators:** 4 to 6 people who know the 2017/18 leagues (at least 3 completing); independent of the
  project; each rates familiarity per player.
- **Queries:** about 36 from the WP9 population H, **seeded and stratified**: 12 per role (DF, MD, FW), in each
  role half *stable* (E3 c10 >= 3) and half *unstable* (c10 < 1), mixed exposure. No famous-player or
  intuitive choices; selection by a registered seed from aggregate-defined strata.
- **Item:** query A, a candidate B and a comparator C; question "which plays more like A?" with options B, C,
  "cannot judge", plus confidence (1 to 3). Order and position randomised; the source of B and C is hidden.
- **Candidates B:** the model's consensus neighbour (top-10 in both parts; full-season lists for the pilot).
  **Comparators C (negative control and baseline):**
  1. a role-, width- and exposure-matched candidate from the same pool far from A (outer half of the ranks):
     the negative control;
  2. a **context-only neighbour** (nearest by location or team-mean), so agreement beyond context can be
     seen. Each B is paired with both kinds of C in separate items.
- **Independent evidence:** raters use their own football knowledge or footage they access legitimately.
  They never see features, scores, Wyscout-derived charts or ranks (those are not independent of the model).
- **Measurements:** completion and time per item; share "cannot judge" (by role); **inter-rater agreement
  first** (Krippendorff alpha or Fleiss kappa, query-clustered intervals); only if agreement is adequate, the
  share of judgeable items where B is chosen over C, against 50%, by role and by stable/unstable stratum, with
  query-clustered intervals; descriptive.
- **Missing, familiarity and uncertainty:** items with fewer than 3 judgeable ratings are excluded from the
  model-agreement analysis but reported; no imputation; a familiarity rating and a guessed-identity check per
  item; confidence is reported, not used to filter after seeing results.

## 3. Registered feasibility gates (proposed; Diogo sets them before any rating)
At least 3 evaluators complete; at least 70% of items judgeable by 3 or more raters; agreement above a
threshold fixed in advance (for example alpha >= 0.4) **before** model agreement is interpreted; otherwise the
result is "not feasible as designed" and is reported as such. No success threshold on model agreement in the
pilot: it is a feasibility and estimation study.

## 4. Exploratory pilot versus later confirmation
Pilot data are not reused as confirmation. A later confirmatory study would use new queries (ideally another
season or provider), a preregistered agreement threshold, a larger rater panel and its own gate. The WP9
usability floor (X = 20%) is only an operational trigger for considering this pilot; it is not validation, and
defenders (18.9% in WP9) are expected to be hardest to judge.

## 5. Risks and limits
Familiarity, club prestige and name cues; raters may recognise players from footage; selection bias if only
stable queries were used (hence both strata); small panel and item numbers (wide intervals); style versus
quality confusion (instruct: style, not ability); one season and one provider; no ground truth, so agreement
among experts is the target, not "truth". An agreeing panel could still share a bias.

## 6. Licensing and data handling (not legal advice)
- The Wyscout public event data (CC BY 4.0) contain **no video**. Football **footage** is copyrighted by
  broadcasters and leagues; copying, embedding, redistributing or sharing clips with raters is not cleared by
  that licence. Do not generate or distribute clip packs.
- Safe options: raters rely on their own knowledge or on footage they already access under their own
  legitimate subscriptions, with no redistribution by the project; any project-supplied clips would need
  written rights clearance first. Event-based visuals derived from Wyscout are permitted by CC BY but are
  **not independent** of the model, so they are excluded from the rating material.
- StatsBomb open data has a separate agreement (no redistribution, attribution rules; see
  `docs/wp8_0_feasibility_memo.md`); it is not part of this pilot.
- Rater data: consent, minimum personal data, pseudonymous rater codes, storage outside Git; ratings
  committed only as aggregates. Player names stay out of committed outputs.

## 7. Smallest next milestone and approval boundary
**WP10-0 (documentation and metadata only):** (a) turn this draft into a protocol v0.1 with gates, seeds,
strata and analysis plan; (b) a **metadata-only count** of queries per role by stability band and exposure in
H (aggregates, no names, no ratings, no materials); (c) a footage and rater-access plan. This needs Diogo's
approval to write and review (documentation PR). **Not covered by that approval:** recruiting raters, building
any item set or comparison material, collecting ratings, acquiring footage or external data, or any code that
generates player comparisons for humans. Each is a separate gate after the protocol is approved.
