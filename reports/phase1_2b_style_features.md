# Phase 1.2b: Descriptive playing-style features and empirical validation

**Scope:** descriptive feature construction and validation only. **No** similarity, distances,
clustering, embeddings, rankings, recommendations, positional taxonomy, or team or league
corrections.

**Specification:** [`docs/feature_spec.md`](../docs/feature_spec.md), revision 2.

**Run:**

```bash
python -u scripts/build_phase1_2b.py --stage all
```

```bash
python -u scripts/timing_sensitivity.py
```

Outputs:
- [`phase1_2b/report.json`](phase1_2b/report.json)
- [`phase1_2b/reconciliation.json`](phase1_2b/reconciliation.json)
- [`phase1_2b/timing_sensitivity.json`](phase1_2b/timing_sensitivity.json)

All are aggregates. Player-level tables stay in `data/processed/` and `data/interim/`, both ignored
by Git. Seed 20261111.

## 1. Pre-implementation review of the specification

Revision 1 was checked against the data before any code was written. Changes, all recorded in
the spec:

| Issue found | Evidence | Resolution |
|---|---|---|
| Inaccurate crosses often have no end position | 30.8% of inaccurate crosses, against ≤ 1.1% for every other outfield pass subtype | B1, B2, B6 and B7 (destination-dependent) use **non-cross passes only**, stated as "among non-cross passes". Crosses stay in every feature that can use them: A1, B3–B5, B8, C, D1, and a new **D6, crosses per 90**. |
| Accuracy filtering would import performance | Inaccurate passes are longer: 30.5% are ≥ 30 m, against 13.7% of accurate passes | Every style feature counts **attempted** actions. Accuracy is used only in family E. |
| Action-mix shares overlap | The interception tag sits on 64,317 passes | Documented. No feature is a remainder of the others. |
| Untested proposed constants (T19, T22, T03) | — | Evaluated empirically (section 6) |

## 2. The build: memory problem and how it was resolved

| Attempt | What happened | Cause |
|---|---|---|
| 1 | `MemoryError`: tried to allocate 1.43 GiB | A grouped sum over a 2.9 M × 66 indicator matrix, upcast to 64-bit integers. A test suite was also running at the same time. |
| 2 | Ran for **14.5 hours** with only about 11 minutes of CPU, then `KeyError: 'match_id'`. **The shell reported exit 0. The Python exit was 1.** | (a) Memory paging: the full events plus three complete indicator tables. (b) A bug in the `bincount` rewrite: `factorize` drops MultiIndex level names. |
| **3 (final)** | **Succeeded.** Stage `prepare`: 3.0 min, peak 3.06 GB committed, 2.3 GB working set. Stage `analyze`: 2.5 min, peak 1.17 GB committed. | — |

**How it was fixed:**
- Aggregation is column by column with `numpy.bincount`, and the keys are rebuilt explicitly.
- Tag flags are computed once.
- The build runs in **two stages**. `prepare` works league by league with explicit reconciliation
  and writes intermediate files. `analyze` never loads events.
- The script stops itself above a committed-memory ceiling (`FPDNA_MAX_COMMIT_MB`, default
  7,000) instead of paging.
- An explicit `STAGE … DONE` marker and the Python exit code are logged. Success is never read from
  a shell exit code alone.
- Memory was monitored externally throughout. No two full-data jobs were run at once.

## 3. Reconciliation and table dimensions

| Check | Result |
|---|---|
| Every indicator × league × set-piece window (0, 5, 10 s): sum of player-match counts = count in the source events, on both bases | **All reconciled.** 0 columns mismatched, 0 duplicate keys, regulation count ≤ actual count everywhere. |
| Open-play actions, summed over player-matches, against the events | 2,597,206 = 2,597,206 |
| Attributed (match, player) pairs missing from the player-match table | 0 |
| Unattributed rows carrying player actions | 0 |
| Season totals = sum of player-match totals (act, pass, cross, non-cross passes with coordinates, shot; both bases) | All equal |
| `bincount` against a pandas groupby, by key, on a hand-built multi-match example | Identical (unit test) |

**Dimensions:**
- 52,348 player-match count rows have events. 50,557 of them enter rates (the
  `in_primary_rates` player-matches with exposure).
- 2,620 profiles, with 214 feature columns: both bases, per-90 intervals, two location grids and
  the duel-free variants.
- Eligible outfield profiles at the provisional 900 regulation minutes: **conservative 1,492,
  permissive 1,517**.

**Coverage at 900 (conservative):**
- Every style feature is defined for every eligible profile (0% missing).
- The smallest denominators are large: 1st percentile 521 open-play actions, 189 passes and 173
  coordinate-complete non-cross passes.
- **Coordinate exclusion among non-cross passes is 0.07%–0.09% in every league.**
- Crosses make up 3.4%–3.9% of passes.

## 4. Stability

Three views, so that positional differences cannot inflate the results:
- **pooled**, shown only for contrast;
- **within coarse role** (DF, MD or FW; every profile kept, mixed and uncertain players included);
- **location-residual** (no positional classification: values regressed on continuous depth and
  width).

Column definitions:
- **SB role:** Spearman–Brown-corrected odd/even split-half reliability within role, projecting a
  full season.
- **900-min samples:** the *direct* within-role reliability of two **disjoint 900-minute samples**
  of the same player. Mean of 5 repeats; 825 profiles qualify, since they need ≥ 1,800 minutes.
- **95% interval:** bootstrap over profiles (200 resamples) of the *uncorrected* within-role
  split-half correlation.

| Feature | Pooled SB | **SB role** | SB location-residual | 95% interval (uncorrected) | 300 min | 600 min | **900 min** |
|---|---|---|---|---|---|---|---|
| A1 pass share | 0.96 | 0.94 | 0.93 | 0.86–0.89 | 0.74 | 0.83 | **0.87** |
| A2 take-on share | 0.98 | 0.95 | 0.89 | 0.90–0.92 | 0.79 | 0.88 | **0.91** |
| A3 carry share | 0.89 | 0.87 | 0.77 | 0.75–0.80 | 0.54 | 0.69 | **0.75** |
| A4 shot share | 0.93 | **0.78** | 0.74 | 0.60–0.66 | 0.39 | 0.53 | **0.59** |
| A5 defensive share | 0.92 | 0.90 | 0.89 | 0.79–0.83 | 0.61 | 0.74 | **0.80** |
| A6 aerial share | 0.94 | 0.92 | 0.94 | 0.83–0.87 | 0.68 | 0.79 | **0.84** |
| B1 forward share (non-cross) | 0.96 | 0.88 | 0.85 | 0.76–0.81 | 0.57 | 0.72 | **0.78** |
| B2 long share (non-cross) | 0.94 | 0.88 | 0.85 | 0.75–0.80 | 0.57 | 0.72 | **0.79** |
| B3 high-pass share | 0.95 | 0.90 | 0.90 | 0.79–0.84 | 0.60 | 0.75 | **0.80** |
| B4 cross share | 0.96 | 0.93 | 0.82 | 0.86–0.89 | 0.77 | 0.85 | **0.88** |
| B5 smart-pass share | 0.90 | **0.77** | 0.66 | 0.59–0.67 | 0.41 | 0.56 | **0.64** |
| B6 progressive share (non-cross) | 0.86 | 0.84 | 0.77 | 0.69–0.75 | 0.49 | 0.65 | **0.73** |
| B7 final-third entry (non-cross) | 0.88 | 0.83 | 0.81 | 0.68–0.73 | 0.46 | 0.64 | **0.70** |
| B8 head-pass share | 0.90 | 0.89 | 0.89 | 0.78–0.82 | 0.59 | 0.73 | **0.79** |
| C2 box share | 0.95 | 0.88 | 0.85 | 0.77–0.81 | 0.60 | 0.71 | **0.76** |
| C5 left-side share | 0.98 | 0.96 | 0.98 | 0.92–0.94 | 0.82 | 0.90 | **0.92** |
| C3 team-relative depth | 0.98 | 0.93 | — | | | | |
| C4 lateral offset | 0.98 | 0.96 | — | | | | |
| D1 actions per 90 | 0.93 | 0.92 | 0.92 | 0.84–0.87 | 0.70 | 0.81 | **0.85** |
| D2 defensive actions per 90 | 0.92 | 0.87 | 0.85 | 0.74–0.79 | 0.55 | 0.68 | **0.75** |
| D3 aerial duels per 90 | 0.93 | 0.91 | 0.92 | 0.81–0.85 | 0.64 | 0.77 | **0.83** |
| D4 shots per 90 | 0.92 | **0.76** | 0.72 | 0.58–0.64 | 0.37 | 0.50 | **0.56** |
| D5 take-ons per 90 | 0.98 | 0.95 | 0.91 | 0.90–0.92 | 0.79 | 0.88 | **0.91** |
| D6 crosses per 90 | 0.95 | 0.93 | 0.81 | 0.86–0.89 | 0.77 | 0.84 | **0.88** |

**Summary across the 22 style features** (disjoint samples, within role):

| Sample | Median | ≥ 0.7 | ≥ 0.8 | Profiles available |
|---|---|---|---|---|
| 300 min | 0.60 | 6 | 1 | 1,690 |
| 450 min | 0.68 | 9 | 5 | 1,477 |
| 600 min | 0.735 | 15 | 7 | 1,245 |
| **900 min** | **0.80** | **19** | **11** | 825 |
| 1,200 min | 0.83 | 19 | 16 | 389 |

**What this shows:**
- **Pooled correlations overstate reliability.** Example: shot share 0.93 pooled against 0.78
  within role.
- **900 minutes is a reasonable provisional reference.** Going from 900 to 1,200 minutes adds no
  feature to the ≥ 0.7 group.
- **Caveat: survivorship.** The longer samples can only use high-minute players.
- **Location grid (C1):** within-role SB for the 6 × 4 grid has median 0.90 (minimum 0.80); the
  3 × 3 grid has median 0.94 (minimum 0.88). No cell is below 0.7 in either.
- **Location qualification variants (T03):** 20 min/10 actions and 45 min/20 actions agree with
  the default at Spearman ρ ≥ 0.998.
- **Minimum denominators (T22):** **not binding at 900 minutes.** Reliability and coverage are
  identical for D_min = 0 to 50, because the smallest eligible denominators are far larger.
  T22 only matters for rare-event descriptors such as E4, or at lower minute thresholds.

## 5. Team context

Measured on the 1,436 single-team conservative profiles. ICC means share of variance explained by
the team.

| Feature | ICC within role | ICC location-residual | Spearman with team pass share (within role) | ICC after possession scaling: pass share / on-ball share |
|---|---|---|---|---|
| A1 pass share | **0.32** | **0.33** | +0.53 | — |
| A5 defensive share | **0.44** | **0.50** | −0.62 | — |
| B3 high-pass share | 0.20 | **0.29** | | — |
| B1 forward share | 0.11 | **0.26** | | — |
| B8 head-pass share | **0.34** | **0.33** | −0.52 | — |
| D1 actions per 90 | **0.43** | **0.40** | +0.60 | **0.03 / 0.06** |
| D2 defensive actions per 90 | 0.07 | 0.16 | −0.24 | **0.22** / 0.03 |
| D3, D4, D5, D6 | ≤ 0.08 | ≤ 0.18 | | ≤ 0.03 |
| All other style features | ≤ 0.14 | ≤ 0.22 | | — |

- **Team-sensitive features** (ICC ≥ 0.25 in either view, provisional T17 tier): A1, A5, B8, D1,
  and in the location view B1 and B3.
- **Possession explains most of D1's team effect:** scaling reduces its ICC from 0.43 to
  0.03–0.06.
- **The estimate matters.** Pass-share scaling *raises* D2's team ICC from 0.07 to 0.22, an
  over-correction caused by the scale of that estimate. On-ball scaling lowers it to 0.03.
- At team level the two possession estimates rank teams almost identically (Spearman 0.998).
- **No adjustment is applied.** Removing team effects would also remove genuine role and tactical
  information, and that has to be evaluated first.

## 6. Sensitivity

**Duel attribution:**
- The team's unattributed-duel share explains **R² ≤ 0.004** of every duel-dependent feature within
  role. The opponents' share explains **≤ 0.003**. Both are far below the proposed T09 of 0.05.
- But the **duel-free** defensive count correlates only **0.65** with D2 (A5 against its duel-free
  variant: 0.86). Defensive features depend strongly on whether duels count as defensive actions.
  That is a definitional choice, not an attribution bias.

**Open play right after set pieces (R14):** within-role Spearman ρ between the default and
windows of 5 s and 10 s.
- **Stable** (ρ ≥ 0.97): most features.
- **Sensitive:** **A4 shot share** (0.88 / 0.84), **D4 shots per 90** (0.89 / 0.84) and
  **C2 box share** (0.78 / 0.71).
- A substantial part of shots and box activity is second-phase play after set pieces.

**Time basis** (provisional criteria T05 to T07):
- Lowest Spearman ρ between regulation and actual within league × role: ≥ 0.98 for every feature
  **except A4 (0.978) and D4 (0.977)**, which narrowly trip T05.
- Reliability gain of the actual basis: ≤ 0.009, below T06's 0.02.
- League mean shift: ≤ 0.019 SD, below T07's 0.1.
- **No basis is selected here.** On these criteria only the two shot features are
  basis-sensitive, and only marginally.

**Exposure bounds and timing assumptions:**
- Per-90 rates at the lower and upper exposure bounds have within-role Spearman ≥ 0.998. The 90th
  percentile relative width is 3.4%.
- **Substitution half-width:**

  | Half-width | Certainly eligible | Uncertain | Unresolved | Record/event conflicts | Eligible open-play rate change vs ±2: median / max |
  |---|---|---|---|---|---|
  | ±1 | 1,496 | 12 | 7 | 210 | 0.04% / 7.1% |
  | **±2** | **1,492** | **23** | **2** | **60** | — |
  | ±3 | 1,491 | 29 | 1 | 48 | 0.03% / 1.8% |
  | ±5 | 1,490 | 31 | 1 | 40 | 0.06% / 1.9% |

- **Red-card half-width** (±1, ±2, ±3): eligibility is unchanged. Conflicts involving red cards are
  12, 4 and 2. The largest rate change is 1.6%.
- **Red-card timing evidence:** the card-tagged foul precedes the recorded minute by a median of
  0.53 minutes, consistent with minutes being rounded up. 87.3% are within 1 minute, 94.6% within
  2 and 97.9% within 3.
- **Invariants in every variant:** the 11-player constraint holds and off-pitch players have
  exactly 0 minutes.
- The ±2 assumption stays provisional. Every downstream quantity measured here is robust to ±1 to
  ±5.

**Eligibility scenarios:**
- Within-role reliability differs by ≤ 0.004 between conservative and permissive for every
  feature.
- Composition: conservative DF 598, MD 581, FW 313; permissive DF 603, MD 590, FW 324.
- League shares differ by ≤ 0.3 percentage points.
- As Phase 1.2a found, the uncertain profiles cluster near the threshold and are uneven by league,
  so **the scenario must still be declared** in every analysis.

## 7. Style against performance

**Within-role Spearman correlations with E1 (pass accuracy):**
- **A1 +0.67, B4 −0.65, B6 −0.55, D6 −0.51**, A2 −0.47, D1 +0.46, B5 −0.42.
- Every other feature is |ρ| ≤ 0.37 with E1. Every feature is ≤ 0.31 with E2 (duel win share).

These are associations between attempted behaviour and success rates. **They do not mean the style
features contain performance information.** Some are mechanical: crosses and progressive passes are
inherently less accurate. They are reported so that later interpretation does not mistake a
crossing style for poor passing, or the reverse.

**Performance descriptors** (supplementary, never style), within-role SB reliability:

| Descriptor | SB |
|---|---|
| E1 pass accuracy | 0.91 |
| E2 duel win share | 0.74 |
| E3 key passes per 100 passes | 0.65 |
| E4 shot on-target share | **0.19** (unusable; some denominators are 1 to 3 shots) |

**Separate profiles:**
- Set pieces: F1 to F3 have SB ≥ 0.87. **F4 penalties 0.48**, too rare to be reliable.
- Discipline: G1 fouls per 90, 0.73.

## 8. Feature classification

The criteria below are the **provisional** T16 and T17 values plus the stated sensitivity checks.
They are not approved thresholds, and the numbers above allow re-classification under any other
values.

| Class | Criterion | Features |
|---|---|---|
| **Reliable** | 900-min sample reliability ≥ 0.80 and no flag below | A2, A6, B4, C5, D3, D5, D6, C3, C4, C1 grids |
| **Adequate** | 0.70–0.80 | A3, B1, B2, B3, B6, B7, B8, C2, D2 |
| **Insufficient sampling stability** | < 0.70 at 900 minutes | **A4, D4, B5** |
| **Strongly team-affected** | ICC ≥ 0.25 (either view) | **A1, A5, D1, B8**; B1, B3 (location view only) |
| **Sensitive to the playing-time definition** | Basis ρ < 0.98, or R14 ρ < 0.95 | **A4, D4** (both); **C2** (R14) |
| **Compromised by data quality** | Duel R² > 0.05, or coordinate exclusion > 1% | None. D2 and A5 depend on the duel definition (section 6). |
| **Entangled with performance (diagnostic)** | \|ρ\| with E1 or E2 > 0.5 | A1, B4, B6, D6 (partly mechanical) |

## 9. Recommendations (for decision; nothing has been removed)

- **Retain as core style candidates:** A2, A3, A6, B1, B2, B3, B4, B8, C1 (3 × 3 is more reliable;
  6 × 4 is finer and acceptable), C3, C4, C5, D3, D5 and D6.
- **Retain, but only with explicit team-context treatment before use:** A1, A5, D1 (and B8).
  - Possession scaling removes most of D1's team effect.
  - Which estimate to use, and what information any adjustment removes, still has to be evaluated.
- **Revise:**
  - C2 box share: also define an open-play-only version that excludes set-piece second phases.
  - A4 and D4 (shots): low stability, and sensitive to set pieces and the time basis. Leave them out
    of the primary representation, or keep them only as a long-window descriptor.
  - D2 defensive actions: document the duel-inclusive definition, and keep the duel-free variant
    as a sensitivity check.
  - B6 and B7: borderline (0.70–0.73), so keep them flagged.
- **Exclude from the primary representation:** B5 smart passes. It has insufficient stability, an
  analyst-intent definition and a performance correlation of −0.42.
- **Performance descriptors:**
  - E1 and E2 are usable as supplementary descriptors.
  - E3 is weak.
  - E4 is unusable.
- **Set-piece profile:** drop F4 (penalties), or report it as a raw count.

## 10. Limitations

1. **Coarse role** (`players.json` DF, MD, FW) is the only categorical stratification. It is static
   and coarse. The location-residual view guards against it but is itself built from the same
   events. No positional taxonomy is used.
2. **Survivorship in the minutes curve.** The longer samples use only high-minute players, who are
   probably more stable.
3. **Team ICC** uses single-team profiles only (1,436 of 1,492). Players who moved team are left
   out of that view.
4. **The C3 and C4 split-half reliability** is computed on qualifying player-matches only (T03).
5. **One season, one provider.** League differences in tagging, refereeing and style cannot be
   separated.
6. **±2-minute timing intervals** are a provisional modelling assumption, not measured error.
7. **No feature here has been tested for whether it identifies a player.** That is the Phase 2
   identity-retrieval validation, which is not started and not authorised.
