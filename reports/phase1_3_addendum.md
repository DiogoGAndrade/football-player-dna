# Phase 1.3 addendum: location block, individual signal, D1 scaling

**Requested:** at the Gate 1 review, 2026-11-13, before any memo decision is filled in.
**Nature:** descriptive, feature-level and minutes-level only. No player-to-player distances,
similarity, nearest neighbours, clustering or rankings. **Nothing is adopted**; the feature table is
unchanged.

**Run:**

```bash
python -u scripts/analyze_phase1_3_addendum.py
```

- Output: [`phase1_3/addendum.json`](phase1_3/addendum.json) (aggregates only). Seed 20261114.
- Inputs: Phase 1.2b tables only; events never loaded. Runtime 25 s, peak committed memory 0.95 GB.
  `STAGE addendum DONE`, logged Python exit code 0.
- Population: conservative eligibility at 900 regulation minutes (1,492; 1,436 single-team),
  regulation basis, coarse role DF/MD/FW.

**Three questions:**
1. **AD1.** Does the location grid dominate the representation through its number of columns, and
   what does a left/right-folded grid add?
2. **AD2.** How reliable is each feature *after removing the teammates' mean*, i.e. the part of a
   player's value that is not shared with their team?
3. **AD3.** Does on-ball possession scaling of D1 improve the measurement of the *player*, rather
   than only reducing between-team variation?

## AD1. Location block

The 3 × 3 grid is indexed (depth third, side): depth 0 is the own third, side 0 the left. The
**folded grid** merges left and right: three depth bands × {central, wide}, six cells. Shares have one
denominator, so cells can be summed.

**How much of each cell is depth, width and side** (within-role R² on C3, C4, C5 and their squares):

| Grid | Cells with R² ≥ 0.65 | Cells with R² < 0.5 |
|---|---|---|
| 3 × 3 (9 cells) | 8 (0.65–0.92) | 1: central attacking third, 0.32 |
| Folded (6 cells) | 3: own-third central 0.65, middle central 0.81, attacking wide 0.76 | 3: own-third wide 0.32, middle wide 0.28, attacking central 0.32 |

Folding removes the side information (every folded cell has |ρ| ≤ 0.05 with C5) and leaves three
cells that depth, width and side do **not** already describe.

**Effective dimension** (participation ratio of the within-role correlation matrix):

| Block | Columns | Effective dimension |
|---|---|---|
| A action mix (A1, A2, A3, A5, A6) | 5 | 2.86 |
| B passing (B1, B2, B3, B4, B6, B7, B8) | 7 | 3.31 |
| D volume (D1, D2) | 2 | 1.95 |
| Location: 3 × 3 grid + C3, C4, C5 | 12 | 3.30 |
| Location: folded grid + C3, C4, C5 | **9** | **3.51** |
| Location: C3, C4, C5 only | 3 | 2.56 |

**Share of total variance taken by the location block** (squared Euclidean geometry):

| Location variant | Total columns | Effective dimension of the whole set | Equal weight per column | Block weight ∝ effective dimension |
|---|---|---|---|---|
| 3 × 3 grid + C3–C5 | 26 | 6.48 | **46%** | 29% |
| Folded grid + C3–C5 | 23 | 6.01 | 39% | 30% |
| C3–C5 only | 17 | 5.80 | 18% | 24% |

Under block weighting the other blocks take: action mix 25–27%, passing 28–31%, volume 17–18%.

**What this shows:**
- **Yes, the unweighted grid would dominate:** 46% of the variance for about 3.3 effective dimensions,
  in a set whose 26 columns carry about 6.5 effective dimensions.
- **The folded grid has 3 fewer columns but slightly more effective dimension (3.51 against 3.30)**,
  because it drops the side duplication and keeps the wide/central detail.
- Weighting each block by its effective dimension caps location at about 30% whichever variant is
  used.
- The whole candidate set is highly redundant: 23–26 columns carry about 6–6.5 effective dimensions.

## AD2. Individual signal: reliability after removing the teammates' mean

**Within-team** value = role-centred value minus the leave-one-out mean of the teammates' **season**
values (other players only, all roles; 11–18 teammates). A player's own matches never enter their
team mean. Single-team conservative profiles; disjoint 900-minute samples, mean of 5 repeats.

| Feature | Raw | Within-team | Change |
|---|---|---|---|
| A1 pass share | 0.88 | 0.82 | −0.06 |
| **A5 defensive share** | 0.81 | **0.68** | **−0.13** |
| A5nd (duel-free) | 0.76 | 0.65 | −0.11 |
| **B8 head-pass share** | 0.80 | **0.70** | **−0.10** |
| **D1 actions per 90** | 0.84 | **0.76** | **−0.08** |
| D1 on-ball scaled | 0.83 | **0.83** | −0.01 |
| D2 defensive actions per 90 | 0.76 | 0.75 | −0.01 |
| Every other candidate (A2, A3, A6, B1–B4, B6, B7, C3–C5, folded cells, D3, D5, D6) | 0.70–0.93 | 0.70–0.94 | −0.04 to +0.06 |

**What this shows:**
- **Team signal is concentrated in four features: A1, A5, B8, D1.** For every other candidate,
  removing the team mean changes reliability by at most a few hundredths.
- Even for those four, most of the reliable signal survives inside the team: within-team reliability
  stays at 0.68–0.82.
- A few features become slightly *more* reliable after team-centring (A4, B5, C2: +0.05 to +0.08).
  Their team-level component apparently differs between the two samples. This is noted, not
  interpreted further.

## AD3. D1: raw against on-ball possession-scaled

**Check 1: within-team reliability.** Raw D1 0.76; scaled D1 **0.83** (**+0.07**). Scaling uses
each sample's own possession, so it also corrects for which matches a player happened to play.
Raw reliability falls only slightly (0.84 → 0.83).

**Check 2: movers.** Conservative profiles with two teams in the same league, at least T minutes at
each. The values at the two teams are compared. ICC is across the two teams, on role-centred
values in population SD units. Moves are not random; the samples are small; about 30 features ×
3 thresholds were examined, so isolated intervals that exclude 0 are expected by chance.

| Minutes at each team | Players | D1 raw | D1 scaled | D1 team-centred | D1 scaled − raw |
|---|---|---|---|---|---|
| ≥ 300 | 30 | 0.68 | 0.64 | 0.51 | −0.05 |
| ≥ 450 | 21 | 0.75 | 0.70 | 0.48 (team-centred − raw: 95% interval −0.57 to −0.06) | −0.05 |
| ≥ 600 | 14 | 0.86 | 0.81 | 0.61 | −0.05 |

**What this shows:**
- **Check 1 favours scaling** (+0.07 within-team reliability).
- **Check 2 does not:** players' raw D1 carries across a move at least as well as scaled D1
  (−0.05 at every threshold; underpowered), and much better than team-centred D1.
- **The evidence is mixed**, so under the decision rule proposed at the review (scaled D1 becomes
  primary only if it is no worse on check 1 and better on check 2; **not yet approved**), raw D1
  stays primary and scaled D1 is a registered alternative.

**Other mover results** (exploratory, same caveats):
- **Defensive features are more portable after team-centring:** D2 0.05–0.40 raw against
  0.35–0.52 team-centred; the duel-free version D2nd's interval excludes 0 at every threshold.
  A5 moves the same way (0.48–0.58 → 0.55–0.70), but its intervals include 0.
- **Duel-free versions are much less portable than the duel-inclusive ones:** A5nd 0.03–0.16 against
  A5 0.48–0.58; D2nd 0.06–0.26 against D2 0.05–0.40. This is consistent with counting duels.
  *Correction (2026-11-13, see the research log): this holds for A5 only. For D2 the comparison goes
  both ways (at ≥ 600 minutes, D2 0.05 against D2nd 0.26).*
- **B1 is less portable after team-centring** (interval excludes 0 at 300 minutes).
- **Location is partly assigned by the team:** several folded cells carry over poorly (middle wide
  −0.09 to 0.22; own-third central 0.18–0.25), while C5 side (0.41–0.83) and attacking wide
  (0.79–0.86) carry over well.

## Limitations

1. Movers: 14–30 non-random moves, many comparisons; a hint only.
2. The within-team view uses teammates of all roles; team composition by role differs between teams.
3. Effective dimension depends on the correlation structure of this season's eligible players.
4. The decision rule for D1 was proposed at the review and is **not approved**; the result is
   reported against it only for transparency.

**Decisions are not made here.** See [`phase1_3_decision_memo.md`](phase1_3_decision_memo.md).
