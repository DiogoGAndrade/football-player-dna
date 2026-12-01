# WP10 pilot: operating guide (for the study coordinator)

Written before any response existed; current status: `docs/wp10_closure_report.md`.
Contacting evaluators and distributing packages needs Diogo's own decision.

## 1. What exists (all local, in the ignored `data/interim/wp10/`)
| Item | Path |
|---|---|
| Questionnaire for P01 / P02 / P03 | `packages/P0x/FPDNA_questionario_P0x.html` + `LEIA-ME_P0x.txt` |
| Private decoding key (never send) | `pilot_key_LOCAL_ONLY.json` |
| Items with names, ranks, strata (never send) | `pilot_items_LOCAL_ONLY.json` |
| Package hashes | `packages/manifest_LOCAL_ONLY.json` |

Regenerate everything deterministically: `scripts/wp10_build.py`, then `scripts/wp10_make_packages.py`.

## 2. Distribute
Send each evaluator **only their own folder** (`packages/P01`, `P02`, `P03`: one HTML and one LEIA-ME) by a
private channel of your choice. Do not send the key, the items file, other evaluators' files or this
repository. Tell each evaluator: open the HTML in a browser (works offline), answer the 54 comparisons over one
or more sessions in the same browser (or use "Guardar ficheiro de progresso"), then export. Do not tell them
which player is the model's choice, and ask them not to discuss answers with each other.

## 3. Return
The evaluator clicks "Terminar e exportar", then "Descarregar ficheiro de respostas", producing
`FPDNA_P0x_respostas.json`, and returns it privately. Store returned files **outside Git** (the ignored
`data/interim/wp10/responses/` is fine). A partial export is valid (stopped early); the instrument records
which items were answered. Time per item is recorded only to calibrate the burden.

## 4. Burden check (calibration)
The 1-3 hour planning range is an assumption. After the first returned file, run the analysis on it alone
and read the active time per item; if the median is above about 4 minutes, tell later evaluators they may
stop early (the random order makes any prefix a random item sample). Never edit or drop items.

## 5. Analyse
```powershell
.venv\Scripts\python scripts\wp10_analyse.py --responses data\interim\wp10\responses\FPDNA_P01_respostas.json data\interim\wp10\responses\FPDNA_P02_respostas.json data\interim\wp10\responses\FPDNA_P03_respostas.json
```
Output (ignored): `data/interim/wp10/analysis/results_LOCAL.json` and `report_LOCAL.md`. The loader refuses a
file with a bad checksum, wrong design, wrong item order, no consent, or displayed players that differ from
the key. `--public` writes reduced aggregates (no rater, player or item identifiers) to `reports/wp10/`
**only after Diogo approves**; synthetic files are refused with `--public`.

Results are marked provisional unless `--provenance confirmed` is passed: use it only when you can
attest that each file was filled by a different real person, independently. `--public` also needs
that attestation and no integrity flag.

## 6. Rules for reading the results
Exploratory. A comparator condition is interpreted only if its own alpha is at least 0.40 (a provisional
feasibility criterion). No p-values, no pooling of conditions, no subset chosen after seeing ratings. Check
the repeat-exposure diagnostic and the debrief answers before reading the B-versus-C shares. Agreement is not
ground truth; nothing here confirms the model.

## 7. Privacy
Evaluators are P01-P03 only; the repository never holds names or contact details. Keep any code-to-person
link offline. Delete returned files and browser-stored answers when no longer needed and honour any deletion
request.
