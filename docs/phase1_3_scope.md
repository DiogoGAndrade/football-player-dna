# Phase 1.3 scope: context evaluation and pre-registration

**Status:** **Scope approved by Diogo on 2026-11-13** (P1), with work to start only after PR #6 is
merged (P2) and the proposed defaults for P3 and P4. **WP1–WP5 done** (report
`reports/phase1_3_context_evaluation.md`, memo `reports/phase1_3_decision_memo.md`); waiting at
Gate 1. WP6 not started. Every numeric cut-off below remains a proposal; approving the scope does
not approve them.
**Written:** 2026-11-13. **Builds on:** Phase 1.2b (PR #6, not yet merged).
**Evidence base:** `reports/phase1_2b_style_features.md`, `reports/phase1_2b/report.json`.

---

## 1. Purpose

Phase 1.2b built and validated descriptive style features but left eight methodological decisions
open (handoff, section 12). Phase 1.3 gathers the **specific evidence** needed to decide them, and
**pre-registers** the Phase 2 identity-retrieval test before any player-to-player similarity exists.

Phase 1.3 produces evidence and recommendations. **It decides nothing by itself.** Every adoption
needs Diogo's approval, recorded in `docs/research_log.md`.

## 2. Boundaries

**In scope:** descriptive statistics on the existing Phase 1.2b player-level tables; feature-to-feature
correlations; variance decompositions; a written protocol for Phase 2.

**Out of scope (unchanged from Phase 1.2b):**
- player-to-player distances, similarity, nearest neighbours, clustering, embeddings, NMF;
- rankings, recommendations, dashboards, visualisation work for the portfolio;
- applying any team, possession or league adjustment to the feature table;
- a positional taxonomy;
- running the identity-retrieval test (only its protocol is written).

The feature table `data/processed/profile_features.parquet` is **not modified**. Adjusted variants
are computed in memory for evaluation and only aggregates are saved.

## 3. Preconditions and decisions requested before starting

| # | Decision | Proposed default |
|---|---|---|
| P1 | Approve this scope | — |
| P2 | Branch base: wait for PR #6 to merge, or stack on the PR #6 branch | Wait for the merge; branch `feat/phase1.3-context` from `main` |
| P3 | Primary eligibility scenario for Phase 1.3 analyses | Conservative (1,492), with permissive (1,517) as a sensitivity check |
| P4 | Basis for Phase 1.3 analyses | Regulation, actual as a check (as in Phase 1.2b) |

## 4. Work packages

### WP1. Team context: what an adjustment removes

**Question:** for the team-affected features, how much of the team effect is distortion (team
possession, tagging) and how much is real role or tactical information?

**Features:** A1, A5, B8, D1 (within-role ICC ≥ 0.25); B1, B3 (ICC ≥ 0.25 in the location-residual
view only). D2 is included as a control because possession scaling raised its ICC in Phase 1.2b.

**Variants evaluated (none adopted):**

| Variant | Definition |
|---|---|
| V0 raw | As in Phase 1.2b |
| V1 possession-scaled | Rate × 0.5 / p for own-possession features; × 0.5 / (1 − p) for defensive ones (the existing Phase 1.2b diagnostic, proposed T23). Computed for **both** possession estimates. Applies to family D only. |
| V2 team-centred | Value minus the **leave-one-out** mean of eligible teammates in the same coarse role (so a player's own value does not enter their team mean) |
| V3 team-centred, location-adjusted | V2, after the continuous depth/width (C3, C4) regression used in Phase 1.2b |

**Reported for every feature × variant:**
1. Within-role team ICC (single-team profiles; 1,436).
2. Within-role split-half reliability (Spearman–Brown) and the disjoint 900-minute reliability.
3. **Information retained:** within-role Spearman with V0.
4. **Information removed:** variance of (V0 − variant) explained by coarse role, C3 and C4, and by
   team-level descriptors (possession estimate, team pass share).
5. League mean shift in within-role SD units.
6. Number of eligible teammates per team × role behind each leave-one-out mean (V2/V3 are only
   reported where this is ≥ 5; proposed, not approved).

**Team movers (exploratory only).** 56 conservative profiles played for more than one team in the same
league, but only **14** have ≥ 600 regulation minutes at each of two teams (20 at ≥ 450, 30 at ≥ 300).
For these, describe the within-player change between teams against the change in team means. This
is a case description, **not** a causal estimate: the sample is too small and moves are not random.

**Known limitation stated in advance:** one season cannot separate "the team makes players play this
way" from "the team signs players who play this way". WP1 can show what an adjustment removes; it
cannot show which explanation is true.

### WP2. Possession estimate

**Question:** if any possession scaling is used, which estimate, and is it acceptable at all?

Phase 1.2b established: the two estimates rank teams almost identically (Spearman 0.998), but
pass-share scaling **raises** D2's team ICC from 0.07 to 0.22, while on-ball scaling lowers it to 0.03.
Defensive features were already scaled by the opponent's possession, so the over-correction is a
scale (spread) effect of the pass-share estimate, not a wrong-direction error.

**Reported:**
- Team-level distribution of each estimate (range, SD), and of the implied scaling factors.
- For every family-D feature: ICC under V0 and both V1 variants; reliability; Spearman with V0.
- Sensitivity to a dampened form (rate × (0.5 / p)^k for k = 0.5, 1) to show whether the
  over-correction is a scale artefact.

**Proposed acceptance criteria (for approval, not applied automatically):** an estimate is
unacceptable for a feature if scaling **increases** that feature's within-role team ICC, or lowers its
reliability by more than 0.02. Recommending **no** possession scaling is an allowed outcome.

### WP3. Feature redundancy (feature-to-feature only)

- Within-role Spearman correlation matrix of the candidate style features, conservative sample,
  both bases. **Features against features, never players against players.**
- Flag pairs with |ρ| ≥ 0.8 (proposed) and mechanically linked pairs (shares and their per-90
  counterparts: A2/D5, B4/D6, A6/D3, A4/D4).
- Duel-inclusive against duel-free versions (A5, D2) reported alongside.
- Output is a list of candidate merges or exclusions for decision. Nothing is dropped.

### WP4. Time basis, minutes threshold and positional uncertainty

These close open items with little or no new computation.

1. **Time basis.** Write up the Phase 1.2b T05–T07 evidence as a recommendation. On current
   evidence only A4 and D4 are marginally basis-sensitive; if they leave the primary set (decided at
   WP5), the choice of basis has no measurable effect. Recommendation to be made, not
   applied.
2. **900-minute threshold without survivorship.** Recompute the disjoint-sample reliability curve
   (300 to 1,200 minutes) on a **fixed set of players** who qualify for every level (389 profiles have
   ≥ 2,400 minutes), so the curve is not driven by which players survive to each level. Add bootstrap
   intervals for the median.
3. **Positional uncertainty (descriptive).** Within each coarse role, the share of profiles whose C3/C4
   location lies outside the role's central 90%, by league. Record how many profiles would be
   affected by any role-based stratification. No taxonomy is proposed.

### WP5. Decision memo

`reports/phase1_3_decision_memo.md`: one section per open decision (handoff section 12 plus the
items above), each with the evidence, the options, a recommendation and an explicit
"Diogo's decision: ___" line. Includes the proposed **frozen primary feature set** for Phase 2.

### WP6. Identity-retrieval protocol (pre-registration)

`docs/phase2_identity_retrieval_protocol.md`, written and approved **before** any distance is computed.

**What the test measures:** whether two independent samples of the same player's matches are closer
to each other than to other players. This tests **stability and distinctiveness**, not whether the
features capture "style" in a football sense, and not quality.

**Protocol contents (to be fixed in the document):**

| Element | Proposal |
|---|---|
| Population | Conservative eligible at 900 regulation minutes; permissive as sensitivity. Each half must have ≥ 450 minutes (lower exposure bound). |
| Splits | (a) odd/even matches by date; (b) 20 random match splits (seed declared); (c) first against second half of the season, reported separately as the harder, drift-affected case |
| Features | The frozen set from WP5, on the approved basis. Standardisation fitted on one half only, within coarse role. |
| Distance | One primary metric declared in advance, one alternative as sensitivity |
| Metrics | Top-1 and top-5 accuracy, mean reciprocal rank, median rank, each with bootstrap 95% intervals over players |
| Baselines | Random (1/N); role-matched random |
| **Team controls** | (1) retrieval with teammates removed from the candidate pool; (2) a **team-only** baseline that retrieves from team means alone. If (2) approaches the full result, retrieval is mostly team identification. |
| Ablations | Location features only; non-location features only; WP1 variants against raw |
| Success criteria | Declared in advance (values for approval). Any later change recorded as a deviation. |
| Leakage rules | No result inspection before the protocol is committed; no feature or threshold change after results without a documented deviation |

## 5. Deliverables

| File | Contents | In Git |
|---|---|---|
| `scripts/analyze_phase1_3.py` | Reads `data/processed/` and `data/interim/phase1_2b/` only; never loads events. Same `STAGE … DONE`, Python exit code and memory-ceiling conventions as Phase 1.2b. | Yes |
| `src/fpdna/features/context.py` (or similar) | Leave-one-out team centring, variance-removed decomposition | Yes |
| `tests/` | Unit tests for leave-one-out centring (hand-built example), ICC, dampened scaling; a hygiene test that no player-level output is written to `reports/` | Yes |
| `reports/phase1_3_context_evaluation.md` and `reports/phase1_3/report.json` | Aggregates only | Yes |
| `reports/phase1_3_decision_memo.md` | WP5 | Yes |
| `docs/phase2_identity_retrieval_protocol.md` | WP6 | Yes |
| Documentation fixes | README reports list; `research_plan.md` phase table; a list of PR #2 revisions (zone framing superseded by coarse role plus continuous location) | Yes; PR #2 itself only with approval |

## 6. Sequencing and gates

1. Gate 0: approval of this scope (P1–P4).
2. WP1–WP4 (analysis), then the Phase 1.3 report.
3. WP5 decision memo → **Gate 1:** Diogo's decisions on features, team context, possession, basis,
   threshold.
4. WP6 protocol, using the Gate 1 feature set → **Gate 2:** protocol approval.
5. Only after Gate 2: Phase 2 identity retrieval may be proposed.

## 7. Risks

- **Small groups.** Team × role groups of eligible players are small; leave-one-out means are noisy.
  Mitigated by the ≥ 5 teammates rule and by reporting group sizes.
- **Over-reading movers.** 14 usable cases; reported descriptively only.
- **Circularity.** The location-residual view and C3/C4 come from the same events as the features.
- **Thresholds creep.** Every numeric cut in this document is a proposal; implementing it does not
  approve it.
- **Memory.** Analysis reads player-level tables only (Phase 1.2b `analyze` peaked at 1.2 GB); one
  full-data job at a time.
