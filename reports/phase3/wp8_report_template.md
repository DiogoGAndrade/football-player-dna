# Phase 3 Tier 1: neighbourhood reproducibility, results report (TEMPLATE; no results yet)

**Status:** template only. It is filled from `reports/phase3/wp8_results.json` after the separately
authorised execution, without changing the method. Every number below comes from that file; none exists yet.
**Protocol:** `docs/phase3_similarity_protocol.md` v1.0 (blob `7acff6b`). **Provisional and not externally
validated.** One season (Wyscout 2017/18), one provider, style not quality.

Allowed headline wording (protocol K): **"reproducible neighbourhood structure (provisional, not externally
validated)"** only if C1 is supported; otherwise "unvalidated". Never "validated similarity", "plays like"
without qualification, "scouting-ready", or "explained by / dominated by" for context alignment.

## 0. Run record
Git head, branch, file blobs, seeds, command, runtime and memory (from the results file); the shuffle-control
result; the pool sizes after dedup (G-rw, G-ctx, G-role).

## A. Reproducible neighbourhood geometry (CONFIRMATORY: C1 only)
| Item | Value |
|---|---|
| S_5 (n = 1,375, G-rw, odd/even) | estimate [90% interval] [95% interval] |
| One-sided 95% lower bound L (5th percentile); 97.5th percentile U | |
| **Verdict** | **supported / below the practical threshold / inconclusive** (G.3) |
| Chance check (if not supported) | "above the random-list benchmark but below the practical threshold" or "not distinguishable from the random-list benchmark" |
| Reporting ladder | negligible / weak / moderate / strong (wording only) |
| Tail proportions #{S* <= 1.0}/B and #{S* <= 0}/B | descriptive bootstrap tail proportions, **not** calibrated p-values |
| Mean overlap, random-list mean, lambda_5, share of queries with c_5 >= 1 and >= 2 against hypergeometric values | |

*Registered sensitivities and ablation (same statistic and rule, beside C1, none replaces it):* G-ctx, G-role,
gap split, X3 non-location ablation, each with estimate, intervals and verdict. *Descriptive:* k = 10
(no verdict), 20 random splits (S_5 spread only; per-repeat and fixed populations; never pooled).

## B. Alignment with team and deployment context (DESCRIPTIVE)
For Z_loc, Z_team, Z_exp: AG_Z and S_5^Z with 95% intervals; rho_Z only if the 5th percentile of S_5 is above
0. Language: **alignment**, no threshold, no verdict, no causal claim. Composition: same-league share and
minutes-tertile concordance against pool base rates, S_5 by role and league.

## C. Candidate hubness and concentration (DESCRIPTIVE)
k-occurrence quantiles and maximum, skewness, rate against uniform value, share of list slots held by the top
5% (flag at 25%), never-listed count, Spearman of the two halves, share of overlap from the top 5% hubs,
hub-removed S_5 with its own k^2/m. Hub-removed result is descriptive (hubs are defined from the lists).

## D. Feature-block explanations (DESCRIPTIVE)
Share of squared distance by block and by E.3 group for list neighbours against the average random pool pair.
Case-file explanations, rank ranges and random-split stability exist only in ignored local files
(`data/interim/phase3`); the display rule is never a single similarity score, always rank range, stability,
exposure and the scope line.

## E. Limitations of inference and the transductive context
- Season-level pool classes (role, width from both halves, minutes tertile) are a **transductive
  evaluation context**, not a prospective deployment scenario; 7.5% change width class between halves.
- The team-cluster bootstrap ignores candidate-side dependence (each candidate enters up to about 290 lists),
  shared-match dependence (97.0% of matches have rows in both global halves; 8.05% of G-rw pool pairs met
  across halves), split variability and season/league/provider variability: the interval is **probably too
  narrow**, to an unknown degree, and its coverage is uncalibrated.
- Leave-one-team-out: the 98 values, range, largest change (pseudonymous team), jackknife standard error and
  its ratio to the bootstrap standard error; the "probably too narrow" sentence if the ratio exceeds 1.25.
  It never changes the decision.
- No popularity-preserving null; k^2/m is a random-list benchmark, not a model of candidate popularity.
- Features were selected on these players; coarse role and model-derived width; no ground truth.

## F. Independent validation of playing-style similarity: UNTESTED
Rungs A-C are internal reproducibility and context description. **Whether neighbours play alike as experts
mean it is not tested** (Tier 2, conditional and not authorised). Nothing here concerns quality, other
seasons, other providers or prospective use.

## Reporting rules
- Confirmatory, sensitivity and descriptive results stay in separate sections and tables.
- Every result is reported, including "below threshold" and "inconclusive"; no analysis is added after seeing
  results.
- Committed outputs are aggregates with pseudonymous team labels, role and league only. No player ids, names,
  neighbour lists or rankings are committed.
