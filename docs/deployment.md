# Deploying the application as a static website (Cloudflare Pages)

The application is one self-contained HTML page plus a `_headers` file. There is no server, build step
on the host, database, cookie, analytics or third-party request, so any static host works. Cloudflare
Pages (free plan) is the simplest option: the bundle is about 1 MB gzipped for the real data and 43 KB for
the demo, far below the plan limits (25 MiB per file).

## Two bundles

| Bundle | Command | Content | Output |
|---|---|---|---|
| **Demo (synthetic)** | `python scripts/build_site.py --demo` | 60 invented players ("Demo Player n"), labelled as a synthetic demonstration in the page | `site_demo/` (ignored by Git) |
| **Real data** | `python scripts/build_site.py --real` | The frozen 2017/18 model for 1,117 players, derived from the CC BY 4.0 Wyscout public dataset | `data/interim/wp10/site_real/` (ignored by Git) |

Both folders contain `index.html`, `_headers`, `DATA_NOTICE.txt` and `LICENSE`. The real-data build needs
the local `data/interim/wp10/app_data.json` (made by `python scripts/wp10_build.py --no-items`) and
**drops the birth year and source identifiers** before writing (data minimisation); names, club, league and
position stay. It contains no WP10 pilot data: no responses, keys, nonces, questionnaire assignments or
evaluator information (checked by scan; the pilot items and key are separate ignored files that the build
never reads).

## What the headers do

`_headers` sets, for every path: a Content-Security-Policy that allows only the page's own inline script
and style by SHA-256 (no `unsafe-inline`, no network: `connect-src 'none'`, `default-src 'none'`,
`frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
`X-Frame-Options: DENY`, a `Permissions-Policy` that disables camera, microphone and geolocation, and
same-origin Cross-Origin policies. The hashes are computed from the exact page written, so rebuild the
bundle whenever the template changes (a test fails if they diverge).

## Option A: direct upload (no Git integration needed)

```bash
python scripts/build_site.py --demo
npx wrangler pages deploy site_demo --project-name football-player-dna
```

For the real-data build, deploy `data/interim/wp10/site_real` instead. Direct upload keeps the real-data
bundle out of Git. Do **not** enable Cloudflare Web Analytics or any other tracking on the project.

## Option B: Git integration (demo only)

Connect the repository in the Pages dashboard with build command `python scripts/build_site.py --demo`
and output directory `site_demo`. The real-data build cannot be produced this way because the raw data and
local model files are not in the repository.

## Before publishing

In short: choose the public repository
strategy, approve which bundle is deployed, check the bundle against the scan in the checklist, deploy,
then confirm the response headers (`curl -I <url>`) and a console with no errors.
