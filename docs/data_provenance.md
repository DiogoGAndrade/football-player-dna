# Data provenance and licensing

## Source

**Soccer match event dataset**, Pappalardo, L. & Massucco, E. (2019), Figshare collection, version 5.
DOI: [10.6084/m9.figshare.c.4415000](https://doi.org/10.6084/m9.figshare.c.4415000).
The data was collected by Wyscout and published by the authors (ISTI-CNR, University of Pisa, Wyscout).

Data paper: Pappalardo, L., Cintia, P., Rossi, A., Massucco, E., Ferragina, P., Pedreschi, D. & Giannotti, F.
A public data set of spatio-temporal match events in soccer competitions. *Scientific Data* 6, 236 (2019).
[10.1038/s41597-019-0247-7](https://doi.org/10.1038/s41597-019-0247-7).
The full text was read through Europe PMC (PMC6817871). The article itself is CC BY 4.0.

## How the facts below were checked

On 2026-11-10, file metadata (licence, size and MD5) was read from the Figshare API
(`https://api.figshare.com/v2/collections/4415000/articles` and `/v2/articles/{id}`).
The same values are pinned in [`src/fpdna/data/sources.py`](../src/fpdna/data/sources.py),
and every download is checked against them.

## Files

| Key | Figshare article (DOI) | File | Bytes | MD5 | Licence | Used |
|---|---|---|---|---|---|---|
| events | 10.6084/m9.figshare.7770599.v1 | events.zip | 77,323,413 | 7c20e8647e7eda58d7838a0c7b1ec6ab | CC BY 4.0 | yes |
| matches | 10.6084/m9.figshare.7770422.v1 | matches.zip | 645,097 | 51d80beb17480919f69a53a0152c2d71 | CC BY 4.0 | yes |
| players | 10.6084/m9.figshare.7765196.v3 | players.json | 1,737,347 | f28ddf6326281efeda6488b2169f5609 | CC BY 4.0 | yes |
| teams | 10.6084/m9.figshare.7765310.v3 | teams.json | 27,404 | 1381ff9449f21105090729cf0e086b5b | CC BY 4.0 | yes |
| competitions | 10.6084/m9.figshare.7765316.v4 | competitions.json | 1,209 | 3dc210a4805dda5337b0ff9f7eaa407a | CC BY 4.0 | yes |
| eventid2name | 10.6084/m9.figshare.11743836.v1 | eventid2name.csv | 1,001 | 46daf16100ece0c743eedc9adcfea162 | CC BY 4.0 | yes |
| tags2name | 10.6084/m9.figshare.11743818.v1 | tags2name.csv | 1,754 | e7acb14918d00e40c80a898b1da8fc39 | CC BY 4.0 | yes |
| playerank | 10.6084/m9.figshare.9361148.v1 | playerank.json | 6,241,757 | dbb3671e04eb37f30ef4006986748812 | CC BY 4.0 | **no** |
| referees | 10.6084/m9.figshare.8082665.v1 | referees.json | 196,709 | 6b5b5612e128238f0f28a355cc13796a | CC BY 4.0 | no |
| coaches | 10.6084/m9.figshare.8082650.v1 | coaches.json | 70,664 | ee8afad14b5be622b1d3560d15248778 | CC BY 4.0 | no |

PlayeRank is excluded on purpose. It scores performance quality, and this project measures
style, not ability.

## Licence obligations (CC BY 4.0)

Anything that uses or redistributes this data, or anything derived from it, must:

1. **Credit the creators.** Cite the data paper and the Figshare collection. The collection page asks
   users to also cite Pappalardo et al. (2019), *PlayeRank*, ACM TIST 10(5):59,
   [10.1145/3343172](https://doi.org/10.1145/3343172).
2. **Link the licence:** https://creativecommons.org/licenses/by/4.0/
3. **Say that changes were made.** Derived outputs such as per-90 rates and similarity scores are
   transformations of the data, not Wyscout's own figures.

Suggested credit line for derived outputs:

> Derived from the Wyscout soccer match event dataset (Pappalardo & Massucco, 2019, Figshare,
> doi:10.6084/m9.figshare.c.4415000; Pappalardo et al., *Scientific Data* 6:236, 2019), licensed
> CC BY 4.0. Data has been transformed; figures are not Wyscout's.

## What this licence does not cover

- **Proprietary Wyscout data.** No commercial or platform data is used, and no credentials are used.
- **Any current-season information.** The data covers 2017/18 club football, the 2018 World Cup and
  Euro 2016. Results must always state the season, and must never be presented as current
  scouting assessments.
- **Player personal data.** Players are identifiable. Only sporting event data is analysed.
  Biographical fields (birth date, height, weight, passport) are not part of the planned features.

## Storage

- Raw files are downloaded to `data/raw/wyscout/` (archives in `downloads/`, then extracted).
- Parsed caches go to `data/interim/` as Parquet.
- Both locations are ignored by Git. `tests/test_repo_hygiene.py` checks this.
- `data/raw/wyscout/provenance.json` records the retrieval time, URL, DOI and checksum of each file
  (local only).

Reproduce with:

```bash
python scripts/download_data.py
```

## Derived application and website (added 2026-12-01)

The Football Player DNA application embeds values **derived** from the CC BY 4.0 dataset: standardised
style vectors, rank lists and per-block distances for 1,117 players, plus player name, club, league and
position. The raw events are not embedded. The Figshare licence was re-read on 2026-12-01 for the events,
matches, players and teams records (CC BY 4.0). Conditions met by the application and the static bundle:

1. credit: the page footer and `DATA_NOTICE.txt` cite the data paper and the Figshare collection;
2. licence link: CC BY 4.0 is named and linked in the footer and the notice;
3. changes indicated: the footer states that the data has been transformed and that the figures are not
   Wyscout's.

The MIT licence of the repository code does **not** extend to the data or to anything derived from it.
The public build drops the birth year and source identifiers (`fpdna.app.site.minimise`). No photographs,
logos or videos are used. "Wyscout" is used only to name the data source.
