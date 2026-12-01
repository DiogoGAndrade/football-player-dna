# WP10 exploratory pilot: results report (TEMPLATE)

The numbers are produced by `fpdna.pilot.analysis.render_report` (run `scripts/wp10_analyse.py`). The
narrative fields in [brackets] are written by the analyst after reading the numbers, never before.

**Evidence status:** exploratory pilot; not confirmation; the frozen WP6-WP9 results are unchanged.
**Design:** `docs/wp10_pilot_final_design.md` (v1.0, registered before item generation); responses from
[n] evaluators; deviations from the registered design: [none / list].

## Required sections (all present in the generated report)
1. Completion and burden: items answered per rater, measured time per item and in total.
2. Judgeability and missingness: cannot-judge treated as missing, by condition, role, stability tertile,
   league pattern (same / cross / mixed) and rater; items with at least 1, 2 and 3 judgeable ratings.
3. Familiarity and confidence distributions.
4. Agreement: Krippendorff alpha (nominal, missing allowed) overall, per condition and per role; raw
   pairwise agreement; query-clustered bootstrap interval; alpha with cannot-judge as a category;
   leave-one-rater-out alpha.
5. Share choosing the model neighbour B per comparator condition (query-clustered 95% interval), by role and
   stability tertile; a condition is read only if its own alpha is at least 0.40.
6. Repeat-exposure diagnostic and debrief answers (leakage of B's identity).
7. Feasibility reading (descriptive; no success threshold on model agreement).
8. Limitations (fixed list in the code).

## Analyst's narrative (after the numbers)
- Was the task feasible (completion, judgeability)? [ ]
- Did raters agree, overall and per condition? [ ]
- Where agreement was adequate, what do the B shares show, with their uncertainty? [ ]
- C_far as a negative control (descriptive only): [ ]
- Defenders and cross-league items: [ ]
- What this pilot cannot say: [validation, ground truth, generalisation beyond the harmonised population]
- Proposed next step, if any, which needs its own approval: [ ]
