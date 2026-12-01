# WP10-0: expert-validation feasibility protocol (v0.2 DRAFT)

**Status: DRAFT for Diogo's review. Documentation and metadata-only counts. Nothing is authorised beyond this
document: no evaluator is contacted or recruited, no rating collected, no comparison material or player list
generated, no footage acquired, no new distance or ranking computed.** v0.1 written 2026-11-23; **v0.2
(2026-11-23)** applies Diogo's review: G5 is now a descriptive diagnostic (no model-performance threshold),
agreement is reported per comparator condition, workload is estimated instead of assumed, the controls are
described exactly, and unverified reputation or team-strength matching is removed.
This is a **new exploratory human-validation feasibility study**, not the original Tier 2 (G4.11), whose
prerequisite was not met. It cannot validate, confirm or revise anything in WP6-WP9 (WP8 and WP9 are not
changed). The frozen representation and pools are not changed or optimised. **Scientific execution and the
final feasibility thresholds remain subject to separate approval.**

**Feasibility classification: NOT YET FEASIBLE.** Blocker: independent evaluator knowledge and legitimate
evidence access have not been established and cannot be guaranteed by the project. The next step is a
screening inquiry (WP10-1, `docs/wp10_1_screening_package_draft.md` when prepared), which needs its own
authorisation before anyone is contacted.

## 1. Research question and estimand
**Question.** Do independent football evaluators judge the model's proposed neighbour more similar in
**playing style** than the comparators described in section 4?
**Estimand (descriptive, per comparator condition).** For a judgeable item (query A, model neighbour B,
comparator C): the proportion of judgeable ratings choosing B over C, averaged over items within a query
stratum and role. It is read only under the agreement rules of section 8. The pilot estimates feasibility and
agreement; it has **no success or failure threshold on model agreement**.

**What the design does and does not separate from style validity.**
- *Same position:* A, B and C share role and season-width class by construction.
- *Location and deployment:* partly, through a location-only comparator (C_ctx) and width matching.
- *Team or tactical context:* **not independently controlled** (section 4).
- *Reputation or perceived ability:* **not controlled by design.** No reputation measure is verified, and team
  strength is not treated as a proxy. Raters are instructed to judge style, not quality; this remains a
  limitation.
- *Rater familiarity:* per-player familiarity tiers and a rule that only items known to the rater are rated.
- *Candidate selection bias:* seeded stratified sampling by code only, names never used in selection.

## 2. Query population and strata (decisions A, B)
**Target population:** the WP9 harmonised population H (1,117 single-team 2017/18 outfield profiles in five
leagues: DF 470, MD 433, FW 214). Conclusions apply to H-like players only; not to goalkeepers, multi-team
players, other seasons or providers.

**Metadata counts (committed WP9 aggregates; E3, k = 10, weighted c10; no names):**

| Role | n | stable (c10 >= 3) | moderate (1 to < 3) | unstable (< 1) |
|---|---|---|---|---|
| DF | 470 | 89 | 279 | 102 |
| MD | 433 | 171 | 207 | 55 |
| FW | 214 | 133 | 76 | **5** |
| All | 1,117 | 393 | 562 | 162 |

Queries per league (all roles): England 229, France 242, Germany 197, Italy 230, Spain 219.

**Findings.** The strata can be populated without choosing players, except the absolute unstable band for
forwards (5 queries). Using only the extremes would leave the moderate band (50% of H, 562) unsampled, so
three strata are used.
**Rule (proposed).** Stability stratum = **within-role tertile of E3 c10** (ties by a registered seed), so each
role has equal-size strata; absolute c10 is a reported covariate. Full study: 36 queries = 3 roles x 3
tertiles x 4. Within each cell, a registered seed draws from the profile codes, covering the five leagues as
evenly as the cell allows and spreading exposure; draws are blind to names (the name lookup happens after the
draw is fixed and stays local). A seeded ordered reserve per cell replaces a query only through the
familiarity screen of section 6, in seed order, never by judgement. Estimates are per stratum; any pooled
figure is reweighted by the known stratum sizes in H and flagged descriptive.
**Limits stated up front:** small sample; strata come from WP9's E3 part-level lists; no famous or intuitive
players; queries lost to the familiarity screen are counted and reported by stratum (the screen can bias
towards well-known players).

## 3. Selecting the model neighbour (decision C)
Fixed **before any rating**; never changed by responses or by WP9 outcomes:
- **B = the nearest neighbour of the query in the full-season representation** (frozen primary configuration,
  G_rw pool, one profile per person, identity and teammate exclusions, standard fractional-tie rule; a tie at
  rank 1 broken by a registered seed). WP9's bands only label queries; **WP9 outcomes are not used to choose
  neighbours, tune the model or filter candidates.**
- Computing full-season lists is a **new real computation**, done only in a later separately authorised step
  (section 11); not done here.

## 4. Comparators: what each can and cannot establish (decision D)
All comparators come from A's own pool (same role and width class, not a teammate, not the same person,
exposure within a registered minutes tolerance of B) and are drawn by a registered seed, never by
inspection. **No team-strength, reputation or ability matching is used.** Each query yields up to three items
(B against each comparator).

| Comparator | Definition | Can establish | Cannot establish |
|---|---|---|---|
| **C_far** (easy negative control) | pool candidate in the outer half of A's full-season ranks | that raters and items are usable: gross style differences are recognised; a basis for the descriptive diagnostic in section 9 | style validity of the model; anything about near neighbours |
| **C_ctx** (location-only baseline) | nearest candidate by the **location-only** representation (the registered X2 block: where on the pitch the player operates), excluding B and the model's top-10 | whether raters prefer B over a candidate that is close only in pitch location, i.e. a preference that goes beyond location features | control of **team or tactical context** (a location-only list is not a tactical or team control); B may still share location or context with A; reputation |
| **C_near** (hard comparator) | a candidate ranked 11 to 30 in the frozen full-season ranking | whether raters distinguish rank 1 from nearby lower ranks (graded discrimination at the boundary) | absolute similarity; any agreement with the model's ordering beyond this small rank contrast; WP9 shows lists shift between parts, so rank 1 against rank 11-30 is a weak contrast |

## 5. Evaluators (requirements)
At least 4 independent evaluators to start (3 must complete), with **declared direct knowledge of 2017/18
football in at least two of the five leagues**, no affiliation with the project, no commercial interest in the
players, consent given. Panel league coverage should span the five leagues. Raters are never shown features,
distances, ranks, model scores or Wyscout-derived charts.

## 6. Evidence, familiarity and "cannot judge" (decision E)
Per player and before any item, each rater gives one tier: **K** (direct historical knowledge: followed that
player's 2017/18 play closely), **F** (footage access: legitimate access to 2017/18 matches and has actually
watched that player), or **N** (insufficient). An item is **judgeable for a rater only if A, B and C are all K
or F**; otherwise it is not assigned, or recorded "cannot judge" (CJ). No assumption that any rater knows any
player. Because candidates span five leagues, cross-league items may often be CJ: the main expected risk,
**measured, not hidden**. Raters judge playing style, not ability, and answer CJ rather than guess. A
per-item tick "I think I recognised which player the model chose" checks leakage.

## 7. Blinding and randomisation
Rater-facing material shows only the label needed to recall each player (name, club, 2017/18), no
model-derived information. Blinded to: the source of B and C, ranks, condition type, stability stratum. Not
blinded: player identity (needed for knowledge-based judgement). Item order, left/right position and the B/C
assignment are randomised per rater by registered seeds; seeds and the item table stay local and are
committed only as aggregates.

## 8. Missing ratings, agreement and analysis (decision F)
- **Cannot judge and missing:** CJ and unassigned items are **missing, not a third answer, never imputed**.
  Judgeability and CJ rates are reported **by role, stratum, comparator condition, league pair (same or
  cross-league) and rater**. Items with fewer than 3 judgeable ratings are excluded from model-agreement
  analysis but counted and reported. A sensitivity treats CJ as a third category.
- **Agreement (Krippendorff's alpha, nominal, missing allowed):** reported **overall, separately for each
  comparator condition (C_far, C_ctx, C_near), and by role**, plus mean pairwise percent agreement. Alpha
  >= 0.40 is a **provisional feasibility criterion**, not evidence of football ground truth: experts can agree
  and share a bias, and alpha can be high where items are easy. An acceptable overall alpha does **not** excuse
  a low alpha in a harder condition: **a condition's model-agreement result is read only if that condition's own
  alpha >= 0.40**; otherwise it is reported as "agreement insufficient" with the share shown and flagged
  uninterpretable.
- **Uncertainty with a small panel:** bootstrap intervals over items clustered by query; leave-one-rater-out
  alpha (range reported) to show dependence on single raters; the number of raters per item and the number of
  judgeable ratings behind every figure; alpha with 4 to 6 raters is unstable, so intervals are expected to be
  wide and are not narrowed by pooling conditions.
- **Model agreement (only for conditions that pass the agreement rule and only if the feasibility gates pass):**
  per condition, share of judgeable ratings choosing B, per item then averaged within strata and roles, with a
  two-way cluster bootstrap over queries and raters; by role, stratum and league; descriptive, no p-values, no
  pooling across conditions, no success threshold.
- **Always reported:** all conditions, roles and strata, including defenders, weak and negative findings; no
  subset chosen after seeing ratings.

## 9. Feasibility gates and descriptive diagnostics (decision G; thresholds proposed, fixed by Diogo before any rating)
**Feasibility gates (availability, judgeability, agreement, data quality only; they say nothing about the
model):**
- **G1 panel:** at least 4 raters pass the knowledge screen; at least 3 complete at least 80% of assigned items.
- **G2 judgeability:** at least 70% of items judgeable by 3 or more raters overall and at least 50% in each
  role (a failing role is reported as not feasible, not dropped).
- **G3 agreement:** overall alpha >= 0.40 **and** per-condition alpha reported; conditions below 0.40 are
  flagged under section 8 (provisional criterion).
- **G4 burden:** median measured time per rater within a limit set by Diogo **after stage 1** (section 10); no
  duration is assumed in advance.
- **G5 data quality:** completion and missing-data patterns documented; no systematic leakage (the
  recognised-as-model tick not systematically above chance).
**Descriptive diagnostics (not gates; no pass or fail):**
- **D1 negative control:** the share of judgeable ratings choosing B over C_far, with its interval. It
  documents whether the task behaves as expected; it is **not** a model-performance success or failure
  criterion and is not used to declare the pilot successful or unsuccessful. If it is near 50%, that is
  reported with the caution that raters or items may be unusable, and the other conditions are read with that
  caution.
- **D2:** CJ and judgeability patterns (section 8) and per-rater workload actually observed.
Outcome classes: **feasible as designed** (G1 to G5), **feasible for some roles or conditions only**, **not
feasible as designed** (reported as such; no workaround after seeing ratings). These classes describe
feasibility only.

## 10. Evaluator workload and a first-stage feasibility sample
**No duration is assumed.** Time per item (t) is unknown: it depends on recall, familiarity and whether
footage is consulted. The estimates below are a sensitivity grid (t = 2, 3, 5 minutes per rated item), upper
bounds because CJ items are quicker; the familiarity screen (tiers per player, assumed 15 to 30 seconds per
player) is added separately.

| Design | Items | Ratings per item | Items per rater (5 raters) | Rating time at t = 2 / 3 / 5 min | Players to tier per rater |
|---|---|---|---|---|---|
| A: full, all raters rate all items | 108 (36 queries x 3) | 5 | 108 | 3.6 / 5.4 / 9.0 h | up to about 180 (45 to 90 min) |
| B: full, each item by 3 of 5 raters | 108 | 3 | about 65 | 2.2 / 3.2 / 5.4 h | about 110 (30 to 55 min) |
| C: as B, C_far on 12 queries only | 84 (36 + 36 + 12) | 3 | about 50 | 1.7 / 2.5 / 4.2 h | about 90 (25 to 45 min) |
| Stage 1: 12 queries x 3 conditions, 4 raters rate all | 36 | 4 | 36 | 1.2 / 1.8 / 3.0 h | about 60 (15 to 30 min) |

Reading: about three hours per rater is plausible only for design C with t <= 3 minutes, before the screen;
design A is not realistic. Assignment is also constrained by judgeability: with raters knowing only some
players, the number of rated items per rater will be lower and the number of assigned items needed higher.
**First-stage sample (proposed):** 12 queries (4 per role) drawn from the **reserve lists**, disjoint from the
36 pilot queries, with the three comparators, rated by 4 evaluators. Purpose: measure time per item, the
screen time, the CJ and judgeability rates, and early agreement; set G4's limit; test the materials. It is
**not** used for model-agreement estimates, is not pooled with the 36-query pilot, and **cannot be reused to
claim independent confirmation**. The full 36-query design stays as written (same rules, strata, comparators
and gates); stage 1 may change only logistics (item count per rater, design A, B or C), recorded before the
full study starts and approved by Diogo.

## 11. Data protection, footage and authorisation boundary (decisions H, I; not legal advice)
- **Evaluator data:** informed consent and the right to withdraw; minimum data (pseudonymous code, declared
  leagues and tiers); no names, e-mail or ratings in Git; the code-to-person key kept separately and offline;
  ratings stored outside the repository with restricted access and a stated retention period; committed
  outputs only aggregates with no rater and no player identifiers; assess GDPR obligations (Diogo and the host
  institution) before collection.
- **Player data:** Wyscout public data (CC BY 4.0) with attribution; no player lists or triplets committed.
- **Footage:** the dataset has **no video**; broadcast footage is copyrighted by broadcasters and leagues.
  The project will **not** copy, embed, upload, redistribute or send clips or clip links as material. Raters
  may use footage only under **their own legitimate access** (tier F), with no project involvement. The project
  **cannot verify or guarantee** it. No workaround (no scraping, no unlicensed clips, no model-derived visuals
  as "evidence", which would not be independent).
- **Boundary.** WP10-1 (a screening inquiry about expertise, availability, consent and legitimate footage
  access; no ratings, no player-comparison material, no model output) needs its own authorisation before
  anyone is contacted. Separate later gates, each needing approval: (a) computing the queries, neighbours and
  comparators (new real computation, local only); (b) building rater materials; (c) stage 1; (d) the full
  pilot; (e) analysis under this protocol. Gates, strata and comparator rules are fixed in the approved
  protocol before (a), so nothing can be tuned after ratings.

## 12. Limitations
Small panel and item counts (wide intervals); expert agreement is not ground truth and a panel can share a
bias; style and ability are hard to separate and reputation is uncontrolled; team and tactical context are not
independently controlled; identity is visible to raters; cross-league judgeability may be low; defenders may
be least judgeable and least stable; one season, one provider, WP9's part-level stability as a stratifier;
rank 1 against ranks 11 to 30 is a weak contrast; exploratory only, with a later independent confirmatory
study (new queries, ideally another season or provider, preregistered thresholds, a larger panel) required
before any claim of validity.
