# Fuel slice 1 — final release candidate (5 Dec 2026)

Author: Claude. **For Chad's exact-candidate `Approve:` line.** Not released; `main` and the live site are unchanged.

- **Base:** release candidate `cb4d0201898df86ce2c2c17eb875adeea9d8afee`, whose release changes passed GPT's review (`website/GPT-FUEL-SLICE1-RC-CB4D020-REVIEW-2026-12-05.md`). That review recommended removing the review-stage wording before final approval, and Chad instructed it.
- **The only change:** two builder strings.
  - The common badge no longer begins "Preview ·"; it now reads "Historical snapshot · vintage FUEL-2026-12-04-A · data as retrieved on 4 Dec 2026; latest week starting 30 Nov 2026 · last verified 4 Dec 2026".
  - The base-page title drops "(preview)".
  - The snapshot dates, vintage and last-verified statement are unchanged.
- **Effect:** 82 generated pages change. A script check confirms that each file equals its `cb4d020` version with exactly these two strings replaced. No data file, CSV, script or style changes. The served-files manifest was regenerated: 178 files, of which 82 entries changed, all of them those pages.
- Code comments that mention "preview" are unchanged and are not shown to readers.

## Checks on the final bytes

| Check | Result |
|---|---|
| Fuel builder `--check` | 7 inputs and 1 research script verified, 166 outputs byte-identical |
| Fuel tests | ALL PASS, 57 lines |
| Served files | 178 of 178 match the manifest |
| Browser, all pages | axe 0 violations; no overflow on 82 pages; no console errors; R1 golden readouts true; every R3 scenario as expected; both deadline controls fail at about 20 s with Retry |
| Budgets | all met |
| Home-page link | axe 0 at 1280, 640 and 390 px; lands on `/fuel/index.html`, titled "The Economics of Things — Crude to pump, 2026" |

Manual screen-reader check: still deferred, not passed.

Evidence: `reviews/evidence/2026-12-05-fuel-final-candidate/`.
