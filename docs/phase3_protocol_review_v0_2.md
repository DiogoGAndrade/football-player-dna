# WP8-1: independent methodological review of the Phase 3 protocol, draft v0.2

**Written:** 2026-11-19, in a new session (Claude Opus 5.5) acting as an independent reviewer of the v0.2
draft written by an earlier session. **Status: review for Diogo's decision. Nothing approved, frozen or
run.** No player-to-player distance, neighbour list, ranking or similarity score was computed. The only
numbers used are the existing metadata audit (`reports/phase3_gallery_audit/gallery_audit.json`), the
frozen WP6/WP7 reports, and pure arithmetic (hypergeometric chance values, section 4).

**Repository state checked:** branch `docs/wp7-closure-next-stage` at `8011edf`, working tree clean,
`main` = `12547b2`, five local commits not pushed. Files read: the session handoff, protocol v0.2, WP8-0
memo, next-stage plan, research log, gallery audit JSON and script, WP6 and WP7 reports, and
`src/fpdna/retrieval/{inference,wp7}.py`, `scripts/run_wp7.py` (pool and width code).

The resulting proposal is **protocol draft v0.3** (then at `docs/phase3_similarity_protocol_draft.md`; the frozen
version 1.0 is [`phase3_similarity_protocol.md`](phase3_similarity_protocol.md)). This memo
gives the reasons.

> **Superseded in part by draft v0.4 (2026-11-19, after Diogo's review):** the jackknife is no longer a
> second interval (it is an influence diagnostic); ρ_Z ≥ 0.5 is no longer a verdict (context *alignment* is
> descriptive); the hub-adjusted baseline is withdrawn (hubness is descriptive). See the v0.4 change log.
> **Final:** protocol v1.0, Tier 1 frozen and Gate 4 G4.1-G4.10 approved on 2026-11-19.

---

## 1. Overall assessment

v0.2 is a careful document. Its two most important corrections over v0.1 are right and should be kept:
identical season-level candidate pools in both lists (so the chance baseline is exact) and an effect
criterion in shared-neighbour units instead of the copied δ_min = 0.10. The identity exclusions are
correctly implemented in the audit (self, same person, teammates), and the language ladder separating
reproducibility from validated similarity is sound.

The remaining problems are not in the bookkeeping but in **what the experiment can tell us**:

1. **The chance null tests almost nothing new.** If each player's feature vector is reliable across halves
   (WP6/WP7 and the 0.80 median feature reliability already show this), then pairwise distances are
   reliable, and neighbour lists overlap above chance. "S_5 > 0 against random lists" is close to a
   consequence of individual-feature stability (B), not evidence of meaningful relationships (A or C).
   The threshold S_5 ≥ 1 rescues part of this: whether *top-5 lists* are stable enough to be worth
   showing is a genuine, non-trivial measurement question, because neighbour order is sensitive to noise
   even when features are reliable. But it must be framed as a **usability/reliability gate**, not a
   finding about style.
2. **The confounding logic in G.6 is invalid.** v0.2 says that if the location-only comparator
   *reproduces as well as* the full representation, style blocks add nothing. Reproducibility depends on
   reliability and dimensionality, not on what a representation means: a 6-column location vector can be
   more reproducible than the full vector while carrying none of the style information, and the reverse.
   Comparing two representations' reproducibility answers neither "is the full neighbourhood mostly a
   location neighbourhood?" nor "do style blocks add structure?". The correct quantity is the **agreement
   between the full representation's neighbours and the comparator's neighbours** (section 5).
3. **The confound that matters most for "style, not quality" is uncontrolled.** Team strength and team
   playing system (possession, volume) are not in any gallery stratum or comparator. Minutes are
   controlled twice (eligibility and a tertile stratum), while team context, which WP6 (B3, B5) and WP7
   (R3, team top-1 93.7%) show is strong, is controlled only by excluding teammates.
4. **The cross-half list design is weaker than a within-half (test-retest) design.** v0.2 builds list A from
   query-half-0 against candidate-half-1 and list B the reverse. This mirrors WP6 identity retrieval, where
   it was necessary; for neighbour reproducibility it is not. Lists built entirely within each half use
   **completely disjoint data**, fit preprocessing on that half only, match how a user would compute
   neighbours (everyone from the same data window), and avoid mixing early and late data inside one list in
   the gap split. Every match in v0.2 enters both lists; in the within-half design no match does.
5. **Inference ignores candidate-side dependence, and the multiplicity is aimed at the wrong
   hypothesis.** The query-team bootstrap keeps every gallery fixed, so a candidate whose half-specific
   noise affects hundreds of lists is treated as fixed. Holm is applied to S_5 > 0, but the verdict is
   driven by an unadjusted lower bound at S_5 = 1.0.
6. **G-ctx over-stratifies.** It controls minutes by tertile (a status/quality proxy, not style or
   deployment) at the cost of a threefold smaller pool, and in doing so hides the very exposure confound it
   should expose. A role × width gallery with minutes measured as a confound is more informative.

None of these needs a sophisticated new method. The corrections in v0.3 are: within-half lists, a role ×
width primary gallery, one confirmatory hypothesis tested directly against the meaningful threshold, a
hub-adjusted baseline, cross-representation agreement for three context comparators (location, team
style, exposure), and a delete-one-team jackknife as the second, conservative interval.

## 2. The most serious methodological weaknesses (ranked)

| Rank | Weakness | Why it matters | Correction in v0.3 |
|---|---|---|---|
| 1 | G.6 compares *reproducibility* across representations to infer *content* | The rule can declare "location explains it" or "style adds structure" for reasons unrelated to either | Replace with cross-representation agreement ρ_Z (section 5) |
| 2 | No team-context comparator | "Plays like" could mean "plays in a team like"; the main style-vs-quality confound is untested | Comparator Z_team: team-mean profile (the WP7 R3 `team_only_vectors`) |
| 3 | Random-list null alone, with candidate popularity ignored | Central "generic" candidates appear in many lists in both halves and inflate overlap without carrying query-specific information | Hub-adjusted baseline (leave-one-out candidate inclusion rates) reported beside the exact null, with a pre-declared qualifier |
| 4 | Candidate-side dependence not in any interval | Intervals too narrow; each candidate's half-specific noise propagates to many queries | Delete-one-team jackknife (removes the team from queries *and* pools, recomputes lists); verdict uses the more conservative bound |
| 5 | Holm on S_5 > 0 but verdict at S_5 ≥ 1 | Multiplicity controls the wrong null; the deciding bound is unadjusted | One confirmatory hypothesis, H0: S_5 ≤ 1.0, tested directly; C2 becomes a registered ablation |
| 6 | Cross-half lists | Shares every match between lists; mixes periods in the gap split; diverges from real use | Within-half lists (list 0 from half 0 only; list 1 from half 1 only) |
| 7 | G-ctx primary | Minutes stratum removes a confound from view; pools three times smaller; arbitrary tertile cut points | Primary G-rw (role × season width, 129-287 candidates); G-ctx a registered sensitivity; exposure as comparator and composition diagnostic |
| 8 | Season width class is a function of a representation column (C4) using both halves | Selection on a feature that enters the distance; transductive, though symmetric and coarse | Stated; G-role (no feature-based selection) is the registered leakage check |
| 9 | Tier 2 majority vote, Wilson interval, cross-league triplets | Ties with three raters and "cannot judge"; Wilson assumes independent Bernoulli triplets and ignores the shared rater panel; cross-league triplets demand knowledge few raters have | Proportion score per triplet, bootstrap over triplets, estimand conditional on the panel; same-league triplets in the leagues the panel knows |

Smaller points: v0.2 G4.2 states the G-ctx range as 39-104 (the audit maximum is 105); F.2 quotes 0.057
for m = 87 while the table quotes the *mean of k/m_i* (0.067); both are correct but should not be read as
the same quantity. Duplicate-person candidates (two persons) can occupy two slots in a list; v0.3 keeps one
profile per person as a candidate (the one with more minutes), which removes the issue at no cost.

## 3. Gallery design (task section 4)

**Does G-ctx remove genuine stylistic variation?** Role and width: partly, and acceptably. Width
(central against wide) is a real style dimension, but comparisons across it are rarely what a "plays
like" question means, and WP6 showed location alone identifies players at MRR 0.845 within team: without
a width stratum, neighbour lists would be dominated by lateral position. Minutes tertile: it removes little
style but removes a **status and quality** gradient from view. Matching on it is the wrong tool: if
neighbourhoods are exposure-driven, the stratum hides it; a comparator and a composition diagnostic reveal
it and the G-ctx sensitivity then shows what remains when it is controlled.

**Transductive information and leakage.** Season-level classes use both halves of C4 (a representation
column) and of minutes. They decide who may be compared, not distances. This is not outcome leakage (no
information about agreement between lists enters), it is identical for both lists, and it touches one
binary class on one of 23 columns (7.5% of players change width class between halves). Its likely effect
is small; its direction is not obviously favourable. It is **stated, not corrected**, and the G-role
sensitivity (role only: no selection on any feature) is the check. The half-level pool design is no longer
needed for this purpose and becomes optional.

**Interpreting a width class derived from player features.** It is "coarse lateral deployment as measured
by the model's own C4", not an external positional label. All results are conditional on it. Within a
pool C4 still varies continuously and still contributes to distance.

**Query and candidate identity across directions.** With season-level pools, every query has the same pool
in both lists (audit: `pool_symmetry_season_level: true`; all 1,375 profiles have at least 450 lower-bound
minutes in each half, so every candidate is available in both). With within-half lists this holds
trivially. For the gap split the population changes (WP7 R2 ∩ single-team), so pools are rebuilt on that
population with the same season-level classes; this must be written into the protocol (v0.3 does).

**Self, same-person and teammate exclusion.** Implemented correctly in the audit script (`base_ok`). The
team-disjoint and jackknife analyses must reapply the same exclusions after removing teams; v0.3 adds a
unit test.

**Primary gallery recommendation.** **G-rw: coarse role × season width class** (min 129, median 265,
max 287; mean exact chance overlap 0.022 at k = 5, about 0.11 shared neighbours). Reasons: closest to the
intended use (similar players in the same broad deployment), every pool large enough that "top 5" is the
nearest 2% rather than 6%, fewer arbitrary cut points, and exposure is measured rather than hidden.
Larger pools make reproduction *harder* at fixed k (near neighbours are denser), so the primary is the
more demanding test, not the easier one.

**Registered sensitivities (minimal set):** G-ctx (exposure controlled), G-role (no feature-based
selection: leakage check), and the gap split. League-restricted pools, half-level pools, multi-team
inclusion and the team-disjoint design become optional.

**Can composition or candidate overlap inflate reproducibility?** Yes, through hubs (section 5) and
through league or team-level clustering that is stable across halves (players from similar teams appear
together in both lists). Both are measured by the hub-adjusted baseline and Z_team agreement.

## 4. Overlap metric and null models (task section 5)

**Is overlap@5 the right primary?** Yes. It is directly what a user would see, has an exact null, and
k = 5 keeps chance low. Rank-weighted measures (RBO, Kendall on top-k) add tuning parameters without
changing the question. Keep k = 10 as secondary.

**Write it as a count.** S_k is simply the mean excess count: S_k = mean_i(|N_0(i) ∩ N_1(i)| − k²/m_i).
This is identical to the v0.2 formula and easier to read.

**Is the chance baseline correct?** For identical pools and two independent uniform k-subsets, the
overlap count is hypergeometric with mean k²/m. Correct for season-level pools, including within-half
lists. Ties (relevant for comparators with tied values, especially team-mean vectors) need a rule: v0.3
gives tied candidates at the k-th boundary fractional membership, which keeps the expected count exact.

**Pure arithmetic** (hypergeometric, k = 5): pool 265: chance count 0.094, P(≥ 1 shared) 0.092,
P(≥ 2) 0.003; pool 87: 0.287, 0.262, 0.025; pool 39: 0.641, 0.517, 0.114. S_5 = 1.0 corresponds to a mean
overlap of 0.219 at m = 265 and 0.257 at m = 87.

**Is the random-list null too weak?** Yes, as a scientific contrast (section 1, point 1). It stays as the
reference for the reliability gate. A stronger null that is still simple is the **hub-adjusted baseline**:
lists drawn independently but with each candidate included at its observed rate in that half. For query i,
with π_h(j) the leave-one-out share of other queries whose half-h list contains j (among queries whose pool
contains j), renormalised over P(i) to sum to k, the expected count is Σ_{j∈P(i)} p_0(j) p_1(j). Under
uniform rates it reduces exactly to k²/m. Excess above it is reproducibility **specific to the query**,
not to globally central candidates.

**A context-preserving permutation?** Not needed. Permutation nulls that keep league, team or deployment
structure are harder to explain and answer the same question less directly than comparing neighbour lists
with context-only neighbour lists. v0.3 uses comparators, not permutations.

**Persistent candidate effects and hubness.** Handled by the hub-adjusted baseline (inference) and the
k-occurrence distribution (description), with the v0.2 25% hub-share flag kept.

**Players appearing in many galleries.** Every candidate appears in roughly 130-290 pools. Its
half-specific measurement noise is shared by all those queries, so query-level overlaps are positively
correlated across teams. The query-team bootstrap cannot see this. The delete-one-team jackknife
(section 6) removes a team from both sides and therefore can.

## 5. Hypotheses, comparators and effect criterion (task section 6)

**Do C1 and C2 answer different questions?** Only partly. C2 (non-location representation) tests a
different representation, not the frozen one. If C1 passes and C2 fails, nothing follows for the frozen
representation; if both pass, the question "is the full neighbourhood mostly a location neighbourhood?" is
still unanswered. **C2 should be a registered ablation**, reported with the same criterion, not
confirmatory. The question it was meant to answer is answered by agreement with the location comparator.

**Revised structure (v0.3):**
- **Confirmatory (one hypothesis), A:** C1, frozen representation, G-rw, k = 5, within-half odd/even
  lists. H0: S_5 ≤ 1.0 against H1: S_5 > 1.0, one-sided α = 0.05. No Holm (family of one).
- **Pre-declared qualifiers, C (contextual confounding):** for comparator Z, the cross-half agreement
  excess AG_Z = mean_i over both pairings of (|N_0^full(i) ∩ N_1^Z(i)| − k²/m_i), and the share
  ρ_Z = AG_Z / S_5. ρ_Z is the share of the full representation's reproducible neighbourhood that is also
  the comparator's neighbourhood. Pairings use opposite halves so no noise is shared. Comparators:
  Z_loc (location block only, WP6 X2), Z_team (team-mean profile, WP7 R3 vectors), Z_exp (season minutes
  and matches). Rule: **"Z-dominated"** if the one-sided 95% lower bound of ρ_Z ≥ 0.5; **"not
  Z-dominated"** if the upper bound < 0.5; otherwise unresolved. Interpreted only when C1 passes.
- **Hub qualifier:** S_5^hub (excess over the hub-adjusted baseline). If its lower bound < 1.0 while C1
  passes, the label is "reproducible, partly hub-driven".
- **Registered ablation:** non-location representation (X3): its S_5 and its agreement with the full lists.

**The threshold S_5 ≥ 1.0.** Defensible and interpretable: on average at least one more of the five
neighbours recurs in independent data than chance gives. It is a judgement, not derived, and that is
acceptable if it is fixed now. A clearer reporting ladder (point estimate with interval, fixed now):
< 0.5 negligible; 0.5-1.0 weak; 1.0-2.0 moderate; ≥ 2.0 strong. Report alongside it the share of queries
with at least 1 and at least 2 shared neighbours against their hypergeometric chance values (the most
intuitive practical numbers).

**Interpretation rules for comparators.** The v0.2 rules are replaced (section 2, rank 1). The
"playing-time-only" comparator was nearly vacuous inside G-ctx (minutes already stratified); in G-rw it is
meaningful.

**Are the verdict categories consistent?** v0.2's categories are mutually exclusive and exhaustive
(lower bound at the 5th percentile, failure bound at the 97.5th, as in WP6 notes 2.1), so they are
consistent. Two defects: the failure label "not reproducible" is wrong when the interval is, say, 0.4 to
0.8 (reproducible above chance, below the meaningful level), and Holm targets S_5 > 0. v0.3 labels:
**meets the threshold** (conservative lower bound ≥ 1.0), **below the threshold** (conservative upper bound
< 1.0; separately stated whether above chance), **inconclusive** otherwise.

**What passing would and would not show.** Passing shows that the frozen representation's top-5
neighbourhoods among same-role, same-width players are reproducible across disjoint halves of one season at
a level users could rely on, and (through the qualifiers) whether they are mainly location, team-style,
exposure or hub neighbourhoods. It would **not** show that neighbours play alike in the sense experts
mean, that the result holds in another season or provider, or anything about quality. That is rung D,
which only Tier 2 (or later external data) can address.

## 6. Statistical inference (task section 7)

**Unit of inference:** the query profile. **Primary estimand:** S_5 = the mean, over the 1,375 single-team
qualifying profiles, of the excess shared-neighbour count between the two halves' top-5 lists in G-rw, for
the odd/even split. The superpopulation is team-seasons like these (teams are the sampling unit, as in
WP6/WP7).

**Intervals.** (a) The existing query-team cluster bootstrap (98 teams, B = 2,000, seed 20261121) with
fixed galleries; (b) a **delete-one-team jackknife** that removes team t from the queries *and* from every
pool, recomputes all lists and S_5, and gives SE_jk; bound Ŝ ∓ z·SE_jk. The verdict uses the **more
conservative** of the two bounds. Cost: 98 recomputations of top-5 lists from two precomputed distance
matrices; seconds. The jackknife is not exact for a non-smooth statistic, but S_5 averages over more than
a thousand queries, each barely changed by one team's removal, and it is a robustness check against
anti-conservative intervals, not a replacement.

**Shared candidate galleries and repeated neighbours:** captured by (b), and described by the
k-occurrence distribution and the hub-adjusted baseline. **Multiple players from the same team:** captured
by both (a) and (b). **Repeated random splits:** the intervals condition on the odd/even split; the 20
random splits measure split-to-split variability, reported as their spread and the position of the
odd/even value within it, never pooled. **Shared league and role structure:** five leagues are too few to
cluster; pools cross leagues; same-league share of neighbours against the pool base rate is reported per
league (if well above the base rate, the neighbourhood reflects league style or provider coding, which
cannot be separated here).

**Preserving galleries during resampling:** the bootstrap reweights queries only (galleries fixed, as in
`ClusterBootstrap`); the jackknife changes galleries by deletion only and never duplicates candidates
(duplicated candidates would create artificial ties).

## 7. Tier 2 pilot (task section 8)

**Sample.** 90 triplets with 3 raters is adequate for a pilot only if the primary analysis is not diluted.
Near foils (ranks 11-20) are close neighbours by the model too; expected preference for X is near 0.5,
which halves the effective sample of the pooled primary. **Primary: 60 median-foil triplets; secondary:
30 near-foil triplets.** Power (v0.2 table, binary approximation): n = 60 gives 0.78 for a true share of
0.75 and 0.45 for 0.70; a proportion score over three raters has lower variance, so this is slightly
pessimistic.

**Burden.** Per rater: 60 + 30 real, 16 decoy, 6 catch, 6 repeat = **118 judgements**, two sessions of
about 45 minutes. The binding constraint is not count but **knowledge**: few experts know all five
2017/18 leagues. v0.3 makes triplets **same-league** (query, X and foil from one league; X from the
role × width × league pool of the frozen representation) and restricts the pilot to the one or two leagues
the recruited panel knows, declared after recruitment and before any item is generated.

**Style rather than quality, reputation or position.** Foils matched to X on league, team-strength tertile,
minutes tertile, role and width; instruction text explicitly says to ignore ability; decoys measure status
preference; sub-position recorded; familiarity recorded. Names make reputation unavoidable (stated). Each X
and each foil used at most once, so hubs cannot dominate.

**Dependence and the Wilson interval.** Triplets share the same three raters, so a Wilson interval on
majority votes treats a panel-level property as 90 independent Bernoulli trials and ignores ties. v0.3
uses a **per-triplet proportion score** y_t = share of judging raters choosing X (a 1-1 split gives 0.5),
the mean of y_t as the estimand, and a percentile bootstrap over triplets. The estimand is explicitly
conditional on this panel; per-rater shares are reported. A mixed model is unnecessary at this size.

**α = 0.40.** A convention, and below Krippendorff's own guidance (0.667 as the lowest level for tentative
conclusions). It is a defensible *pilot* floor only. α is also depressed when most choices go one way
(prevalence), so it is reported with raw pairwise agreement and interpreted with that in mind: α ≥ 0.667
coherent; 0.40-0.667 moderate (pilot only); < 0.40 the target is not shared by the panel and the result is
at most "weak positive".

**"Cannot judge".** Excluded from y_t; a triplet needs at least 2 judging raters; sensitivity counting
"cannot judge" as 0.5. The judgeable share is reported; because judgeable triplets will skew towards
better-known players, results are reported by familiarity.

**Disagreement between experts.** Systematic disagreement means "plays like" is not a shared construct for
this panel; it makes Tier 2 uninformative about the model, not negative evidence against it.

**Evidence categories (fixed in advance, mean y over primary triplets):** encouraging: lower bound > 0.60
and α ≥ 0.40; weak positive: lower bound > 0.50 but not encouraging; negative: upper bound (97.5th
percentile) < 0.55; inconclusive otherwise. Tier 2 remains conditional; nothing is recruited or prepared.

## 8. Data and licensing (task section 9)

The WP8-0 memo's position is correct and v0.3 keeps it: StatsBomb 2015/16 would support at most a
conceptual replication with a redesigned common-subset representation (15 of 23 columns direct, 8
approximate) in a different season; it **cannot validate the frozen Wyscout representation**; licence and
coverage (about 1,551 of 1,826 matches indexed, unverified) remain open; nothing is downloaded. It is not
a prerequisite for Tier 1 or Tier 2.

## 9. Gate 4 review

"Before execution" = must be fixed in the frozen protocol before WP8-2 runs. "Exploratory" = can stay
descriptive or be decided later without endangering the confirmatory result.

| # | Decision | v0.2 proposal | Evidence | Principal risk | Recommended final choice | When |
|---|---|---|---|---|---|---|
| G4.1 | Population | 1,375 single-team profiles | Audit; WP6 rule | Multi-team players excluded (52) | Keep; one candidate profile per person | Before execution |
| G4.2 | Primary gallery | G-ctx (role × width × minutes tertile) | Audit: G-ctx 39-105, G-rw 129-287 | Over-stratification hides exposure confound; smaller pools | **G-rw primary**; G-ctx and G-role registered sensitivities | Before execution |
| G4.3 | Metric, k, lists | O_5, k/m null, cross-half lists | Hypergeometric arithmetic | Cross-half lists share every match; ties unhandled | O_5 as excess count; exact k²/m null; **within-half lists**; fractional ties; k = 10 secondary | Before execution |
| G4.4 | Effect criterion | S_5 ≥ 1.0; sens. 0.5, 2.0 | Judgement | Arbitrary but interpretable | Keep 1.0, tested directly as H0: S_5 ≤ 1.0; add reporting ladder | Before execution |
| G4.5 | Confirmatory family | {C1, C2}, Holm on S > 0 | — | Holm aimed at wrong null; C2 is another representation | **C1 only**; C2 registered ablation; qualifiers ρ_Z and hub | Before execution |
| G4.6 | Dependence | Team bootstrap; team-disjoint; hubness | `ClusterBootstrap` fixes galleries | Candidate-side dependence ignored | Bootstrap + **delete-one-team jackknife**, conservative bound; team-disjoint optional | Before execution |
| G4.6b | Comparators | Location-only, playing-time-only; reproducibility comparison | WP6 X2, B3; WP7 R3 | Invalid inference rule; team confound absent | **Z_loc, Z_team, Z_exp** with agreement share ρ_Z | Before execution |
| G4.7 | Case files and names | Seeded 60 + extremes; names undecided | — | Named "plays like" claims before validation | Seeded 60 (20 per role) + extremes; block decompositions; **names only in local, uncommitted case files** until Diogo decides after seeing Tier 1 status | Names: Diogo; rest before execution |
| G4.8 | Tier 2 | 90 pooled, Wilson, majority vote, α 0.40 | Power table | Panel dependence, ties, league knowledge | Approve **in principle** as v0.3 section I; recruitment separate | Needs evidence (panel availability) |
| G4.9 | Noise-ceiling simulation | Reported | — | Gaussian assumptions; adds work | **Optional**, not in the minimum milestone | Exploratory |
| G4.10 | Authorise WP8-2 | After G4.1-G4.9 | — | — | Only after v0.3 is approved and frozen (blob hash recorded) | Diogo |
| G4.11 | Provisional label; duplicate persons | Approve | — | — | Keep label; one candidate profile per person | Before execution |
| G4.12 | StatsBomb | Diogo's action | WP8-0 memo | Licence | Unchanged; separate protocol | Separate |
| G4.13 | Mover pilot, R5 | Optional | — | — | Keep optional, not authorised | Unchanged |

**Can be decided now:** G4.1-G4.7 (except names), G4.9, G4.11, G4.13. **Need more evidence:** G4.8
(whether 3+ raters with league knowledge exist), G4.12 (licence answer), names (G4.7, after Tier 1).

## 10. Minimum implementation milestone (WP8-2)

One script (`scripts/run_wp8.py`) and one module (`src/fpdna/retrieval/similarity.py`), reusing
`build_halves`, `odd_even`, `Population`, `embed`, `C.distances`, `Ctx`, `season_width`, `gap_labels`,
`team_only_vectors`, `ClusterBootstrap`, `summarise`, the protocol-hash guard and the memory logger.

Minimum analyses: (1) C1 in G-rw with both intervals and the verdict; (2) hub-adjusted S_5; (3) ρ_Z for
Z_loc, Z_team, Z_exp; (4) X3 ablation; (5) G-ctx and G-role sensitivities; (6) gap split; (7) 20 random
splits (C1 only); (8) k = 10; (9) diagnostics: k-occurrence, same-league share, minutes-tertile
concordance, share of queries with ≥ 1 and ≥ 2 shared; (10) block decompositions and rank stability for
the 60 seeded case queries. Tests (synthetic only): planted neighbourhoods recovered; uniform random lists
give S_5 ≈ 0; hub-adjusted baseline equals k²/m under uniform rates; fractional ties keep the expected count;
self, same-person and teammate exclusion after team deletion; jackknife on a toy example; block shares sum to
the distance; label-shuffle control; seed reproducibility. Then a shuffled-label dry run, then one
authorised execution.

## 11. Local file changes prepared (not committed)

- `docs/phase3_protocol_review_v0_2.md` (this memo, new).
- `docs/phase3_similarity_protocol_draft.md` revised to **v0.3** (v0.2 remains in Git at `8011edf`).
- `docs/research_log.md`: one entry.
- `docs/SESSION_HANDOFF.md`: section 6 updated to point to v0.3 and this memo.

No code, configuration, frozen protocol, WP6/WP7 result, or the portfolio site was changed.
