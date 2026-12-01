# WP9 exploratory reliability diagnostics: results (run 1)

**Protocol:** `docs/wp9_exploratory_protocol_draft.md` v0.2, blob `4eaacce1a686a2411a7b10dc9438ae8a9798d294`
(unchanged). **Run:** one execution under W9.8b, 2026-11-22, code head `25407ed` (clean tree; authorisation
commit `cf43ff2`; branch `execution/wp9-run1`), `STAGE execute DONE`, Python exit 0, 172 s, peak committed
memory 1.43 GB. Aggregates: `reports/wp9/wp9_results.json`; input hashes: `reports/wp9/wp9_input_hashes.json`.
Player-level files stay in ignored `data/interim/wp9/`.

**Exploratory and hypothesis-generating.** The data and the WP7/WP8 results informed these questions, so
nothing here is confirmatory. **Nothing here changes, rescues or replaces the frozen WP8 verdict (C1
inconclusive, S5 = 0.988).** One season, one provider, style not quality. Intervals are descriptive
team-bootstrap 95% intervals; no p-values; contrasts are separate paired contrasts, never causal estimates and
not a decomposition. |Δ| < 0.10 is called small (protocol s7). The jackknife SE is a conservative marker (about
twice the bootstrap SE here, and about twice the empirical SD in the synthetic noise study); neither is shown
to give correct coverage on real data.

## 0. Run record and design integrity
- Stop conditions: all clear (H ≥ 1,000, each role ≥ 100, pools ≥ 20, E2 home share in [0.4, 0.6]).
- **Harmonised population H = 1,117** single-team profiles (DF 470, MD 433, FW 214; 98 teams); all are in the
  WP8 C1 population (1,375) and the WP8 gap population (1,350). One pool mask for every arm: 100-238
  candidates (median 217); identical random-list benchmark in every arm (mean c5 = 0.136).
- Split integrity: every match in one part under E2; E1\* keeps E2's per-player part sizes; E1, E1\*, E2 use
  exactly E3's rows.

## A. Temporal-separation and arm results (S5, G_rw, k = 5)
| Arm | S5 [95%] | Jackknife SE | DF | MD | FW | Mean c5 | c5 ≥ 1 | c5 ≥ 2 |
|---|---|---|---|---|---|---|---|---|
| E0 odd/even | 1.118 [1.046, 1.188] | 0.073 | 0.801 [0.713, 0.895] | 1.301 [1.201, 1.402] | 1.444 [1.295, 1.601] | 1.254 | 74.3% | 36.4% |
| E1 interleaved, matched to E3 | 0.813 [0.736, 0.894] | 0.068 | 0.556 [0.473, 0.646] | 0.952 [0.843, 1.060] | 1.093 [0.923, 1.262] | 0.949 | 60.3% | 26.4% |
| E1\* within-player permutation | 0.740 [0.670, 0.810] | 0.063 | 0.460 [0.384, 0.544] | 0.929 [0.821, 1.037] | 0.972 [0.838, 1.100] | 0.876 | 57.0% | 23.2% |
| E2 global match labels | 0.736 [0.666, 0.805] | 0.058 | 0.484 [0.408, 0.560] | 0.929 [0.833, 1.019] | 0.897 [0.755, 1.036] | 0.872 | 57.6% | 23.5% |
| E3 early vs late third | 0.589 [0.522, 0.658] | 0.056 | 0.431 [0.364, 0.501] | 0.668 [0.574, 0.765] | 0.775 [0.640, 0.921] | 0.725 | 50.9% | 17.3% |

Every arm is clearly above the random-list benchmark. Harmonised E0 (1.118) is higher than WP8's C1 (0.988)
because H is a different population (1,117 of 1,375) with a 300-minute floor in every arm; it is not a
rerun of C1.

## B. Paired contrasts (estimate [95% paired interval]; jackknife SE)
| Contrast | Overall | DF | MD | FW |
|---|---|---|---|---|
| Δ_exp = E0 − E1 | 0.305 [0.245, 0.365]; 0.072 | 0.245 [0.149, 0.340]; 0.105 | 0.349 [0.255, 0.449]; 0.113 | 0.350 [0.208, 0.493]; 0.199 |
| Δ_time = E1 − E3 | 0.224 [0.167, 0.283]; 0.070 | 0.126 [0.045, 0.204]; 0.112 | 0.284 [0.191, 0.378]; 0.100 | 0.318 [0.159, 0.473]; 0.159 |
| Δ_match = E1\* − E2 (design contrast) | 0.004 [−0.052, 0.061]; 0.063 | −0.023 [−0.103, 0.061]; 0.086 | 0.000 [−0.098, 0.094]; 0.111 | 0.075 [−0.055, 0.208]; 0.172 |
| Total = E0 − E3 | 0.529 [0.471, 0.586]; 0.078 | 0.370 [0.280, 0.453]; 0.109 | 0.633 [0.530, 0.734]; 0.113 | 0.668 [0.526, 0.817]; 0.189 |
| E1 − E1\* (date alternation check) | 0.073 [0.013, 0.136]; 0.067 | 0.096 [0.007, 0.182]; 0.095 | 0.023 [−0.077, 0.121]; 0.109 | 0.121 [−0.014, 0.259]; 0.154 |

Readings (associations, not causes): the harmonised drop from odd/even to the temporally separated gap split
(0.529) goes with both a lower-exposure, middle-removed design (Δ_exp 0.305) and temporal separation at
identical rows (Δ_time 0.224); the two are separate paired contrasts and need not add. **Δ_time stays
confounded** with player change, coach or role change, opposition schedule, season phase, form and injuries, and
with a difference in match-sharing exposure (section C). Δ_match is near 0 with an interval that includes 0 and
the jackknife SE is similar to the interval half-width; it is a design contrast between two assignment
procedures, not an isolated effect of shared-match dependence, and meetings inside both parts are not removed.
The E1 − E1\* difference (0.073) shows that date alternation and random assignment are not interchangeable
even at the same rows.

## C. Exposure and shared-match design (metadata, per arm)
| Arm | Median minutes part 0 / 1 | Smaller-part share (median, minutes) | Home share part 0 / 1 | Pool pairs that met | Match crossing parts | Meeting in both parts |
|---|---|---|---|---|---|---|
| E0 | 1,118 / 1,068 | 0.484 | 0.499 / 0.506 | 15.7% | 8.86% | 1.03% |
| E1 | 739 / 716 | 0.475 | 0.497 / 0.514 | 10.8% | 5.01% | 0.26% |
| E1\* | 765 / 630 | 0.415 | 0.501 / 0.510 | 10.8% | 5.83% | 0.22% |
| E2 | 769 / 630 | 0.417 | 0.507 / 0.501 | 10.8% | 0.00% | 0.90% |
| E3 | 772 / 691 | 0.471 | 0.504 / 0.507 | 10.8% | 0.12% | 1.71% |

E1 and E3 differ in match-sharing exposure (5.0% against 0.12% crossing), so Δ_time is also a contrast in that
exposure. The direction of any effect of either type on reproducibility is not established.

## D. Exposure curve (minutes per part; fixed population n = 1,065: DF 444, MD 417, FW 204; 20 of 1,085 dropped for an infeasible sample by the registered sampler and seeds, decided before any result)
| Minutes per part | S5 mean of 5 repeats | Repeat values | Repeat range | 95% interval (repeat average) | Jackknife SE | DF | MD | FW |
|---|---|---|---|---|---|---|---|---|
| 300 | 0.385 | 0.420, 0.356, 0.356, 0.378, 0.415 | 0.356-0.420 | [0.348, 0.423] | 0.029 | 0.217 (0.183-0.260) | 0.492 (0.449-0.526) | 0.531 (0.481-0.569) |
| 450 | 0.564 | 0.582, 0.552, 0.561, 0.563, 0.562 | 0.552-0.582 | [0.515, 0.614] | 0.036 | 0.335 (0.310-0.375) | 0.685 (0.636-0.718) | 0.817 (0.775-0.868) |
| 600 | 0.706 | 0.734, 0.691, 0.716, 0.725, 0.663 | 0.663-0.734 | [0.652, 0.761] | 0.042 | 0.451 (0.422-0.478) | 0.846 (0.790-0.912) | 0.975 (0.927-1.050) |

**Curve contrast S5(600) − S5(300) = 0.321 [0.288, 0.353]** (jackknife SE 0.031); DF 0.233 [0.196, 0.271], MD
0.354 [0.303, 0.406], FW 0.444 [0.366, 0.526]. Repeats are mean and range only, never pooled. The curve rises
steeply and has not flattened at 600 minutes per part; no extrapolation beyond 600. The curve population
differs from H and the samples are random, not date-ordered. Realised minutes per sample are at or slightly
above the nominal target.

## E. Defender, midfielder and forward diagnostics (descriptive)
- **D1 feature reliability** (Spearman between parts within role, 23 columns, raw values): medians E1 DF 0.80,
  MD 0.80, FW 0.79; E3 DF 0.73, MD 0.74, FW 0.72. Lowest column per role: DF 0.60 (D2, E1) and 0.50 (C1f_2c, E3);
  FW 0.45 (C1f_0c, E3). **Per-feature reliability is not lower for defenders.** Full
  23 × 3 × 2 table in the results file.
- **D2 block ablation** (change in S5 from the full model): E3 overall A −0.090 [−0.132, −0.050], B −0.064
  [−0.109, −0.018], C −0.078 [−0.122, −0.035], D −0.019 [−0.068, 0.029]; DF: A −0.094, B −0.143, C −0.113,
  D −0.026. E1 overall A −0.054, B −0.030 (interval includes 0), C −0.107, D +0.009 (includes 0). Intervals exclude 0 for A and C
  (both arms) and B (E3); they include 0 for D (both arms) and B (E1). No single block carries the structure; role-level
  changes are noisy and some change sign.
- **D3 exposure:** per-role curve above. Median per-part exposure in E3: DF 802/707 min and 561/505 on-ball
  actions; MD 765/682 and 590/533; FW 745/670 and 460/422. At 600 minutes per part DF (0.451) is still far
  below MD (0.846) and FW (0.975); equal exposure does not close the gap.
- **D4 context:** Z_loc alignment AG (E1 / E3) 0.338 / 0.234 (DF 0.262 / 0.180, MD 0.408 / 0.310, FW 0.362 /
  0.198); Z_team AG 0.157 / 0.107 (DF 0.165 / 0.096). Alignment is not causation. Width-class change between
  parts: E1 DF 3%, MD 12%, FW 10%; E3 DF 7%, MD 16%, FW 18%: defenders change deployment class least.
  S5 by role × width (E3): DF central **0.302** [0.222, 0.379], DF wide 0.555 [0.452, 0.668]; MD central 0.519,
  wide 0.821; FW central 0.725, wide 0.823. Central defenders are the least reproducible cell in both E1 (0.423)
  and E3.

## F. Candidate shortlist stability and the usability floor (E3, k = 10, weighted c10)
| Role | Eligible queries in H | c10 ≥ 3 | Share [95% interval] | Random-list reference | Meets 20% floor |
|---|---|---|---|---|---|
| DF | 470 | 89 | **18.9%** [14.9, 23.3] | 0.6% | **No** |
| MD | 433 | 171 | **39.5%** [34.0, 44.9] | 0.8% | Yes |
| FW | 214 | 133 | **62.1%** [54.9, 69.2] | 5.3% | Yes |

**Two of three roles meet the exploratory floor, so the operational trigger is met: a separate expert-
evaluation feasibility pilot may be *considered*.** This is an exploratory practical-usability convention, not
a confirmatory test, not an independent validation, not proof that neighbours play alike and not a condition
of success. The defender share is below the floor and its interval (14.9 to 23.3%) overlaps it.
k table (share with c ≥ 3 overall; E0 / E1 / E3): k = 5 12.3% / 6.6% / 4.0%; k = 10 66.0% / 51.1% / 35.2%;
k = 20 98.3% / 95.6% / 89.4%. Mean c10 under E3: 2.11 (DF 1.52, MD 2.28, FW 3.06); λ10 0.165. Consensus
shortlist (top-10 in both parts) under E3: median 2, 75th percentile 3, 95th percentile 5, maximum 8; share ≥ 3
35.2% (E1: median 3, 51.1%). Stability bands (E3): low 162, moderate 562, stable 393 queries; the share stable
is 32%, 37%, 36% in the low, mid, high exposure bands (no clear gradient). Part-level lists use about a third
to a half of the season, so these shares understate full-season stability.

## G. Limitations, remaining confounding, what cannot be concluded
- Temporal contrasts remain confounded (player change, coaching, deployment, opposition, form, injuries,
  season phase) and with match-sharing exposure; Δ_match is a design contrast of two assignment procedures.
- The team bootstrap ignores candidate-side and shared-match dependence; its coverage is uncalibrated. The
  jackknife SE is about twice the bootstrap SE in every arm; read it as a conservative marker. The synthetic
  noise study shows the bootstrap matched the empirical SD there; that is **not** evidence of correct coverage
  on real data.
- H depends on the seeded E2 assignment; the curve population (1,065) depends on seeds and the sampler's
  feasibility; role, cell and block results are post hoc, unadjusted for multiplicity, with small strata.
- Whether neighbours are recognisably similar to experts is **untested**. Nothing here concerns quality, other
  seasons, providers or prospective use. A human-evaluation pilot would need its own protocol, consent, data
  handling, authorisation and explicit query sampling (not only stable queries).

## H. Pattern against the protocol's guidance (planning input, not a verdict)
The curve is steep (+0.32 from 300 to 600 minutes per part) **and** Δ_time (0.224) is not small, so the
pattern is neither purely exposure-limited nor purely time-local: more minutes per part is associated with much
higher reproducibility, and temporal separation at matched rows is associated with a further drop. Δ_match is
near 0. Defenders are lower at every exposure level and in every arm despite similar per-feature reliability,
which points away from noisy defender features and toward less distinctive defender neighbourhoods or a
representation that separates defenders less well (hypotheses only; no representation change is made in WP9).
