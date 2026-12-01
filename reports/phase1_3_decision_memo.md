# Phase 1.3 decision memo (Gate 1)

**For:** Diogo. **Written:** 2026-11-13. **Status:** **Gate 1 decided by Diogo on 2026-11-13.**
All eight decisions follow the final Gate 1 review, which took into account the
[addendum](phase1_3_addendum.md) and therefore differs from the original recommendations below in
D1 (folded grid, duel definition, block weights), D2 (ablations), D3 (raw D1 primary) and D8
(`prior_work.md`). The "Decision" lines are binding; the recommendation text above each one is kept
as written for the record. Evidence: [`phase1_3_context_evaluation.md`](phase1_3_context_evaluation.md),
[`phase1_3_addendum.md`](phase1_3_addendum.md) and [`phase1_2b_style_features.md`](phase1_2b_style_features.md).

**Decided before any player-similarity or identity-retrieval result was computed or seen.**

Each item gives the evidence, the options and a recommendation. Decisions are recorded in
`docs/research_log.md` once taken.

---

## D1. Primary feature set for Phase 2

**Evidence:** reliability at 900 minutes (Phase 1.2b, and the fixed set in Phase 1.3); redundancy
(Phase 1.3, section 3); set-piece and basis sensitivity (Phase 1.2b).

**Recommendation:**

| Group | Features | Reason |
|---|---|---|
| **Keep** | A1, A2, A3, A5, A6, B1, B2, B3, B4, B6, B7, B8, C3, C4, C5, D1, D2 | Reliable or adequate at 900 minutes |
| **Location grid** | C1 3 × 3 (primary), 6 × 4 as sensitivity | 3 × 3 more reliable (median 0.94) |
| **Drop as duplicates** (keep for sensitivity) | D3, D5, D6 | ρ 0.93–0.95 with A6, A2, B4. The share is kept because it does not depend on exposure or possession. |
| **Exclude** | A4, D4 (shots), B5 (smart passes) | Reliability < 0.7 at 900; shots also sensitive to set pieces and basis; B5 is an analyst-intent label |
| **Flag** | B6, B7 (0.72, 0.70); B2 ~ B3 (ρ 0.83) | Borderline; keep both and report |
| **Pending** | C2 box share | Its open-play-only revision needs an event-level rebuild; leave it out until that exists |

**Options:** as recommended / keep the per-90 duplicates instead of the shares / keep all and let
Phase 2 ablations decide.

**Decision (Diogo, 2026-11-13):** fixed now.
- **Primary features:** A1, A2, A3, A5, A6; B1, B2, B3, B4, B6, B7, B8; C3, C4, C5 plus the
  **folded location grid** (three depth bands × {central, wide}, six cells); D1, D2.
- **Duels:** A5 and D2 in their **duel-inclusive** definitions.
- **Excluded:** A4, D4, B5. **Sensitivity only:** D3, D5, D6. **Not included:** C2.
- **Weighting:** **equal block weights** (action mix, passing, location, volume at 25% each), columns
  equal within each block. This is a design choice that uses no data.
- **Registered sensitivity analyses:** 3 × 3 grid; location from C3–C5 only; block weights
  proportional to effective dimension, **refitted inside the reference half of each split**; equal
  column weights; duel-free A5 and D2; per-90 duplicates in place of the shares.

## D2. Team context

**Evidence:** team effects are large for A1, A5, B8, D1 (ICC 0.32–0.44). 76% to 86% of what
team-centring removes is explained by team possession. Team-centring costs reliability (A5 falls to
0.67), removes 27% to 40% of the variance, and **also removes all league differences**. Movers
hint that part of the effect is real team influence on how a player plays.

**Recommendation:**
- **Keep raw values as the primary representation** for A1, A5 and B8. How a player plays inside
  their team is part of their style in this data; removing it costs reliability and erases league
  differences.
- **Pre-register a secondary "team-relative" view** (V2, leave-one-out team-centred) for A1, A5, B8,
  reported side by side with the raw view in Phase 2 and 3, never replacing it.
- **D1:** see D3 (possession scaling handles it better than team-centring).
- No adjustment for B1 or B3: their raw team effect is small (0.11, 0.20).

**Options:** raw only / raw primary plus team-relative secondary (recommended) / team-relative
primary.

**Decision (Diogo, 2026-11-13):** raw values primary; the V2 team-relative view is a pre-registered
secondary view, reported alongside and never replacing the raw view. **Mandatory ablations:**
(a) drop A1, A5, B8 and D1; (b) a teammates-only gallery (retrieve the player among their own
teammates); (c) a baseline using team means only; (d) the location block against the other blocks.
The memo's earlier "teammates excluded" control is **not** used for identity retrieval: it removes
the hardest candidates and would inflate the scores.

## D3. Possession estimate and scaling

**Evidence:** on-ball share at k = 1 meets the proposed criteria for every family-D feature; pass
share at k = 1 fails for five of seven, because its spread is about twice as large (team-season SD
0.073 against 0.043). For D1, on-ball scaling lowers the team ICC from 0.43 to 0.07 while keeping
reliability (0.85 → 0.83) and 90% of the ranking.

**Recommendation:**
- **Estimate: on-ball share** (exposure-weighted over the player's own matches).
- **Scale D1 only**, at k = 1 (the proposed T23), as the primary volume feature; raw D1 kept as a
  sensitivity check.
- **Leave D2 raw**: its team effect is already small (0.07), and scaling changes it little.
- Approve the two proposed criteria (team ICC must not rise; reliability drop ≤ 0.02) for any
  future scaling decision.

**Options:** no scaling / on-ball for D1 only (recommended) / on-ball for all family D.

**Decision (Diogo, 2026-11-13), revised after the addendum:** **raw D1 primary.** On-ball-scaled D1
(k = 1) is a registered alternative; if used, possession is computed per half from that half's own
matches only. The pass-share estimate is rejected. The two criteria (team ICC must not rise;
reliability drop ≤ 0.02) are registered as screening rules for any future scaling. The decision rule
proposed at the review (scaled D1 primary only if no worse within-team and better for movers) is
**not** adopted, because it was proposed after part of the evidence was seen.

## D4. Positional uncertainty

**Evidence:** 26% of eligible profiles sit nearer another coarse role's typical depth (164
defenders nearer midfield, 161 midfielders nearer the forwards). The five-zone hypothesis was weak
in Phase 1.2b.

**Recommendation:** no positional taxonomy. Use coarse role only for standardisation and
stratified summaries, never as a hard boundary; keep C3 and C4 as continuous features; in Phase 2,
report every result both within coarse role and with location-residual standardisation.

**Decision (Diogo, 2026-11-13):** no positional taxonomy. Primary standardisation: **rank z-score
within coarse role (DF/MD/FW), fitted on the reference half only.** Role is never a hard boundary on
candidate pools. A role-matched random baseline is included. **Sensitivity:** location-residual
standardisation and global (no-role) standardisation.

## D5. Primary time basis

**Evidence:** only A4 and D4 are (marginally) basis-sensitive under T05–T07, and both are
recommended for exclusion (D1). Reliability gain of the actual basis ≤ 0.009; league shift ≤ 0.019
SD. Phase 1.3 ICCs differ by ≤ 0.008 between bases.

**Recommendation:** **regulation basis as primary**, actual basis as a reported sensitivity check.

**Decision (Diogo, 2026-11-13):** regulation basis primary; actual basis as a sensitivity check.

## D6. Eligibility threshold

**Evidence:** on a fixed set of players, median reliability is 0.79 at 900 and 0.82 at 1,200; 1,200
adds no feature to the ≥ 0.7 group, 600 loses five. Survivorship did not drive the Phase 1.2b curve.

**Recommendation:** **approve 900 regulation minutes (T01)**, conservative scenario primary,
permissive as a sensitivity check, 600 reported as a lower-threshold sensitivity.

**Decision (Diogo, 2026-11-13):** **T01 = 900 regulation minutes approved.** Conservative scenario
primary (1,492 profiles); permissive (1,517) and 600 minutes as sensitivity checks. The per-half
minimum is set in the WP6 protocol. Halves of about 450 minutes (median reliability about 0.66)
limit what retrieval can achieve; this is stated as a limitation.

## D7. Identity-retrieval protocol (WP6)

Not written yet: it depends on D1–D6. Once those are decided, the protocol
(`docs/phase2_identity_retrieval_protocol.md`) will fix, before any distance is computed:
- the population and minimum minutes per half;
- the splits (odd/even, 20 random, first/second half of season);
- the frozen feature set and standardisation;
- one primary distance and one alternative;
- metrics (top-1, top-5, mean reciprocal rank, median rank, bootstrap intervals);
- baselines (random, role-matched random);
- **team controls** (teammates excluded; team-means-only baseline), which matter more now that
  team effects are confirmed to be large;
- success criteria and leakage rules.

That protocol needs its own approval (Gate 2) before Phase 2 starts.

**Decision (Diogo, 2026-11-13):** writing `docs/phase2_identity_retrieval_protocol.md` is
authorised, **as a document only**: no code, no distances, no retrieval run. Gate 2 approval is
required before any computation. The protocol must state that (i) every fitted step
(standardisation, any fitted weights, possession for scaled D1) is fitted on the reference half only,
and (ii) features were selected by split-half reliability on the same players, so retrieval results
will be optimistic and cannot be checked on another season.

## D8. The Phase 1 methodology plan (PR #2)

**Evidence:** PR #2's zone scheme, its within-zone reliability and team-ICC framing, and several
thresholds have been superseded by Phase 1.2b and 1.3 (coarse role plus continuous location; the
measured reliability curve; the possession evidence).

**Recommendation:** close PR #2 unmerged as superseded, keeping its branch for the record, and
move its threshold table (T01–T23) into a short threshold register on `main` that marks each
value approved, rejected or still proposed. This keeps one current source of truth.

**Options:** close and replace with a register (recommended) / revise PR #2 in place / leave it
open.

**Decision (Diogo, 2026-11-13):** close PR #2 unmerged as superseded, keeping its branch, and move
T01–T23 into a threshold register on `main` marking each value approved, rejected or proposed.
**Before closing, bring `docs/prior_work.md` to `main`**, since the novelty limitation cites it. Each
step of carrying this out (the register, the commit, closing the PR) needs separate approval.
