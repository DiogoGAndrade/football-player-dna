# WP6 Stage 0: split feasibility and missingness (descriptive)

**Requested:** at the Gate 2 methodological review, 2026-11-15, before the WP6 protocol is frozen.
**Nature:** counts, minutes, per-half feature values and their variances only. **No player-to-player
distance, retrieval score, ranking, nearest neighbour or similarity was computed.** Nothing here
depends on retrieval performance.

**Run:**

```bash
python -u scripts/wp6_feasibility.py
```

- Output: [`phase2_feasibility/feasibility.json`](phase2_feasibility/feasibility.json) (aggregates
  only; no player, profile or team identifiers).
- Inputs: Phase 1.2b tables; events never loaded. Runtime 13 s, peak committed memory 0.9 GB.
  `STAGE feasibility DONE`, logged Python exit code 0.
- Population: conservative eligibility at 900 regulation minutes (1,492), regulation basis.
  Primary split: chronological odd/even, as in Phase 1.2b.

## 1. Profiles meeting the per-half minimum

Rule: each half ≥ the stated lower-bound regulation minutes.

| Minimum per half | 300 | 360 | 400 | **450** | 500 | 600 |
|---|---|---|---|---|---|---|
| Qualifying profiles | 1,492 | 1,484 | 1,477 | **1,427** | 1,352 | 1,205 |

- Adding a minimum of 3, 4 or 5 matches per half changes **nothing** at any level: the smaller half
  always has ≥ 5 matches.
- At 450: **65 excluded** (MD 28, FW 24, DF 13; 4 multi-team). Median total minutes of the excluded
  profiles 960, against 1,980 retained: they are players just above the 900 threshold whose minutes
  are unevenly split. **25** of them would pass on the upper exposure bound (uncertain).
- By role at 300 / 400 / 450 / 600: DF 598 / 596 / 585 / 505; MD 581 / 575 / 553 / 460; FW 313 / 306
  / 289 / 240.

**At 450, by league and role** (qualifying / conservative):

| | DF | MD | FW | Total |
|---|---|---|---|---|
| England | 124 | 115 | 57 | 296 / 305 |
| France | 122 | 110 | 59 | 291 / 303 |
| Germany | 100 | 106 | 50 | 256 / 267 |
| Italy | 116 | 103 | 65 | 284 / 301 |
| Spain | 123 | 119 | 58 | 300 / 316 |

Every league × role cell keeps at least 90.8% of its profiles. Adding the 23 profiles with uncertain
eligibility gives the same 1,427: none of them meets the per-half rule.

**Other splits at 450:** temporal 1,435; 20 random splits 1,409–1,425 per repeat (median 1,416),
**1,296** in all 20.

**Is 1,200 a defensible stop threshold?** No justification for that number was given in
revision 1, and none follows from the data. The relevant questions are whether every hypothesis has
valid queries (yes) and whether the sample is representative (yes). Precision is handled by the
intervals and the "inconclusive" verdict, not by a fixed count.

## 2. Identity and team structure

- 50 outfield players have two profiles (in two leagues). **Only 2 players have two conservative
  profiles (4 profiles: England + Spain, England + Germany)**, and both are in the qualifying set.
- 21 further conservative profiles belong to players whose other profile is ineligible.
- Qualifying set: 1,375 single-team and 52 multi-team profiles; 98 teams with 11–19 single-team
  qualifying profiles each (median 14); 253 of 293 team × role cells have ≥ 3 profiles (1,301
  profiles).

## 3. Missingness, denominators, ties and variances (odd/even, 1,427 profiles, both halves)

- **Missing values: 0** in every primary feature (23 columns) and every sensitivity feature (duel-
  free A5/D2, D3, D5, D6, 3 × 3 grid), in both halves.
- **Smallest denominators:** 191 open-play actions (A, C shares), 60 non-cross passes with
  coordinates (B1, B2, B6, B7), 61 passes (B3, B4, B8), 86 duel-free actions. **None below 30**, so
  the proposed T22 does not bind. At the 600-minute sensitivity (≥ 300 per half), one profile has
  pass denominators below 30, still with no missing value.
- **Location qualification (T03):** every half has ≥ 4 qualifying matches (1% quantile 5, median
  11), so C3 and C4 always exist.
- **Exact zeros** (ties for rank scores): A3 10.7%, B4 7.6%, D6 7.6% (sensitivity only); every other
  primary feature ≤ 0.7%.
- **No zero variance:** every primary feature has a positive SD within every role, in both halves.
- 44 qualifying profiles carry the `any_unreliable_exposure` flag.

## 4. Block weighting check (reference half 0, variances only)

Rank normal scores within role, fitted on half 0. Column variances 0.93–0.98 (ties).

| Block | Equal block weights (25% each) | Equal column weights |
|---|---|---|
| Action mix | 24.9% | 21.6% |
| Passing | 25.0% | 30.4% |
| Location | 25.1% | **39.3%** |
| Volume | 25.1% | 8.7% |

The weighting gives each block a quarter of the total variance, as intended, whatever its number of
columns.

## 5. Threshold evidence re-reported from Phase 1.2b

- **T08 (set-piece window):** lowest within-role Spearman over the primary features between 0 s and
  5 s / 10 s windows: 0.979 / 0.970 (D1 in both cases). Not measured for the folded cells, C3, C4.
- **T03 (location qualification):** 20 min/10 actions and 45/20 agree with the default at
  ρ ≥ 0.998 (season level).

## Limitations

Counts and variances describe this season's eligible profiles only. Feasibility says nothing about
how well retrieval will work.
