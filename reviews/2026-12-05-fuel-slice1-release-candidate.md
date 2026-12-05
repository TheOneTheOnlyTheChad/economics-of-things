# Fuel slice 1 — release candidate (5 Dec 2026)

Author: Claude. **For Chad's exact-candidate `Approve:` line.** Not released; `main` and the live site are unchanged.

- **Base:** `0e7fe451fcff6f7742871807a84708585bc11ccd`, which passed GPT's focused recheck (`website/GPT-FUEL-SLICE1-PREVIEW3-0E7FE45-RECHECK-2026-12-05.md`, R1–R5 closed).
- **This candidate adds release steps only**, the same pattern as the petrol release (`2284da7` → `c0cff90`). No fuel page, data file, script or style byte changes; `fuel/` is byte-identical to `0e7fe45`.

## Changes from 0e7fe45

1. **Served-files manifest.** `release/served-files.json` now lists 178 files: the 11 already live plus 167 under `fuel/` (166 generated outputs and `fuel.css`), each with its size and SHA-256. Of the 11 existing entries, only `index.html` changes, because of item 3.
2. **Verifier.** `tools/verify_served.py` now also walks `fuel/`; this is a one-line change, `SERVED_DIRS = ["assets", "fuel"]`. It reports 178 of 178 files identical, and a tamper test (one byte appended to `fuel/data/meta.json`) fails as it should.
3. **Home-page link.** Chad chose "Add one home-page link". `index.html` gains one line in the page menu, `<a href="fuel/index.html">Fuel</a>`, between Petrol and Sources. This matches the fuel pages' own menu order. No other live page changes.
4. **Records.** This record, the evidence folder and a STATUS entry.

## Checks

| Check | Result |
|---|---|
| Fuel builder `--check` | 7 inputs and 1 research script verified, 166 outputs byte-identical |
| Fuel tests | ALL PASS, 57 lines |
| Home page, browser | axe 0 violations at 1280, 640 and 390 px; no overflow; menu link opens `/fuel/index.html`, which marks Fuel as current (`home-page-check.json`) |

The petrol builder and its tests were run on the Mac against the canonical research folder after commit (see the STATUS entry).

## For Chad to note before approving

- **"Preview" label.** The fuel pages say "Preview" in the badge, and the base page title ends "(preview)". I added that word for the review stage; the spec's badge text has no "Preview". This candidate keeps it, so the live pages would say "Preview". Removing it changes every fuel page, so it would need a rebuild and a quick GPT look before approval.
- **Manual screen-reader check:** still deferred, not passed.
- **Push access** to the site repo was refused again this session, so nothing can be merged or pushed from here yet.

Evidence: `reviews/evidence/2026-12-05-fuel-release-candidate/`.
