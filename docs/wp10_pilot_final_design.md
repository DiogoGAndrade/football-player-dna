# WP10 final exploratory pilot design (v1.0, registered before any item was generated)

**Status.** Registered 2026-11-23 on branch `feature/wp10-app-and-pilot`, **before** the pilot items were
generated or inspected. Machine-readable parameters: `configs/wp10_config.json` (its SHA-256 is stored in the
private item file). This is a **new exploratory human-validation pilot**, not the original Tier 2 and not a
confirmation of anything. It cannot change the WP8 verdict or reinterpret WP9. No rating exists yet; none is
fabricated; no evaluator has been contacted.

## 1. Question and estimand
Do three independent football evaluators judge the model's nearest neighbour **B** to be more similar in
playing **style** to query player **A** than a comparator **C**, in each of three comparator conditions?
Descriptive estimand per condition: the share of judgeable ratings choosing B over C, with its uncertainty,
read only where that condition's agreement is adequate. No success threshold on model agreement.

## 2. Design (as the user specified)
- **Evaluators:** 3 (P01-P03); every evaluator rates **the same 54 items**, independently.
- **Queries:** 18 = 6 per broad role (DF, MD, FW) x 2 per within-role **stability tertile** (tertile of the WP9
  E3 weighted c10, ties by seeded hash). Selection is by seeded hash of **profile codes only**; names are
  looked up after the draw. No famous or intuitive player is chosen.
- **Items:** per query, three comparators -> 18 x 3 = **54 items per evaluator**.
- **Representation:** the frozen primary representation on the **full season** (all matches as one part),
  G_rw pool (same role and width class, one profile per person, not the query's person, not a teammate),
  population H (1,117 profiles). Nothing in the model is changed.
- **B:** rank 1 in that pool (exact ties by seeded hash).
- **C_near:** seeded pick from pool ranks 11-30. **C_ctx:** nearest pool member by the **location-only**
  representation (X2), outside the model's top 10. **C_far:** seeded pick from the outer half of the ranking.
  All comparators are **exposure-matched to B** (season minutes within +/-25% of B) and are distinct from A, B
  and each other, and different people. **No substitution:** if a condition cannot be built for a query, it is
  reported and the item is absent.
- **What each comparator can and cannot show:** unchanged from the WP10-0 protocol: C_far is an easy control
  (task usability, not style validity); C_ctx is location-only (no control of team or tactical context);
  C_near is a weak, graded contrast. No team-strength or reputation matching (not verified).
- **Presentation:** item order and the left/right position of B and C randomised **independently per
  evaluator**. Raters see only name, birth year, 2017/18 club, league and position of each player. They never
  see scores, ranks, distances, features, stability labels or the condition. Player identity is not blinded
  (needed for knowledge-based judgement).
- **Response:** left / right / **cannot judge** (always available); optional confidence (1-3); per-player
  familiarity (none / some / well); a final leakage and comments screen. Multiple sessions allowed.
- **Evidence:** own knowledge or own legitimate footage access; the project supplies **no footage**.

## 3. How this differs from the earlier draft (WP10-0 v0.2)
| Topic | Earlier draft | Final design |
|---|---|---|
| Evaluators | 4-6, screened first (WP10-1) | **3**, arranged by Diogo; no separate screening wave |
| Queries / items | 36 queries; 108 items; designs A/B/C | **18 queries; 54 items per evaluator**; all rate all |
| Queries per cell | 4 per role x tertile | **2** per role x tertile |
| Stage 1 | separate 12-query stage | none; time per item is **measured inside the instrument** and the item order is random, so any completed prefix is a random subset |
| Familiarity | tier per player before items | per-player familiarity field **on each item**; "cannot judge" always allowed |
| Judgeable-rating minimum for model agreement | >= 3 raters | **>= 2** judgeable ratings (only 3 raters exist); items with 3 are reported separately |
| Leakage check | tick per item | final screen question (no hint of a model during items) |
| Gates | G1-G5 with 4+ raters | feasibility reading below; still **no model success threshold** |
The frozen similarity representation, the pool rules and the comparator definitions are unchanged.

## 4. Burden (measured, not assumed)
54 items. Time per item is **unknown**; the instrument stores active time per item (durations only) and the
number of sessions. Planning range for Diogo's message to evaluators: **about 1 to 3 hours in total**
(roughly 1-3 minutes per item, faster when "cannot judge"); this is an expectation to be replaced by the
measured median. If a first evaluator's measured median exceeds about 4 minutes per item (> 3.6 h), the
**smallest transparent adjustment** is to let evaluators stop after any number of items (order is random, so
the completed prefix is a random sample of items, analysed as such) rather than to change items afterwards.
No item is dropped or replaced after ratings exist.

## 5. Analysis plan (code: `fpdna.pilot.analysis`, `scripts/wp10_analyse.py`)
Completion; judgeability and missingness (by role, stability tertile, condition, league pair, evaluator);
familiarity and confidence distributions; Krippendorff alpha (nominal, missing allowed) overall, per
condition, per role, with an item-clustered bootstrap interval; mean pairwise raw agreement; share choosing B
per condition and per role and tertile with a query-clustered bootstrap (a condition is read only if its own
alpha >= 0.40, a **provisional** feasibility criterion); leave-one-rater-out alpha and share; sensitivity with
"cannot judge" as a category. Descriptive only: no p-values, no pooling of conditions, no confirmatory claim.
**Feasibility reading (descriptive, no model threshold):** all three raters complete >= 80% of items;
>= 70% of items have >= 2 judgeable ratings; per-condition alpha reported; C_far share reported as a
negative-control diagnostic (not a pass/fail).

## 6. Limits (stated, not hidden)
Three raters and 18 queries give very wide intervals; alpha with three raters is unstable. Raters are a
convenience panel, not screened for 2017/18 knowledge; agreement is not ground truth and a panel can share a
bias; cross-league items may often be "cannot judge"; the reputation of players is not controlled; style
versus quality can be confused; one season, one provider; WP9 shows neighbour lists shift between parts, so
rank 1 is a fragile target; results are **exploratory and cannot validate or confirm** the model.

## 6b. Known design weakness: B repeats
The nearest neighbour B of a query is the same player in the three items of that query (only the comparator
changes), so a rater can learn to recognise B. Independent random order per evaluator makes this less
visible but does not remove it. It is **not** removable without changing the requested design. Mitigations:
a repeat-exposure diagnostic in the analysis (share B by the 1st/2nd/3rd time a rater meets a query), the final
debrief question on guessing, and an explicit limitation in the report.

## 7. Data protection
Evaluator data: pseudonymous codes, no names or e-mail in the instrument or the repository; response files
are returned privately and stored outside Git. The packages and the answer key live in the ignored
`data/interim/wp10/`. Contacting evaluators, distributing packages and collecting responses need Diogo's own
explicit instruction. Wyscout public data (CC BY 4.0) carry no video; no footage is supplied.
