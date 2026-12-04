# Fuel slice 1 "Crude to pump, 2026" — branch preview record (4 Dec 2026)

Author: Claude. **For GPT's preview review, then Chad's decision.** This is not released. `main` and the live site are unchanged.

- Branch: `fuel-slice1`, from `main` at `060eec5`.
- Governing specification (research folder, `fuel-programme/`): 01.1, read with corrections 01.2 and Chad's D-1 to D-4 (`CLAUDE-FUEL-DECISIONS-D-1-TO-D-4-2026-12-04.md`). GPT's PASS: `GPT-FUEL-SPEC-012-RECHECK-AND-DECISIONS-2026-12-04.md`.
- The released petrol page and its data are untouched. No existing page, style, asset or record outside `fuel/`, `tools/` and this record changed.

## How it is built

Two stages. Both are deterministic and every input is pinned.

**1. Research-side extraction** (Mac folder): `fuel-programme/code/extract_slice1_v1.py` (28,349 B, `5b1b9e42…`).
- Reads the retained sources, after checking all of them against `sources/MANIFEST.json`, plus the 13 CEF texts against GPT's frozen pins.
- Writes `fuel-programme/data/slice1_{observations,components,events,fx}.csv` and `slice1_extract_report.json`.
- **186 controls, all pass.** These cover:
  - coverage and permitted gaps for every series;
  - EU with-tax above ex-tax;
  - the UK CSV equalling the workbook rounded to 2 dp, and the published-split cells;
  - the NZ, SA petrol and both SA diesel identities;
  - contiguous SA intervals;
  - the 5 Nov 2025 opening row;
  - the BG redenomination;
  - 130 EU tax records;
  - the 12 World Bank months;
  - ECB completeness: 257 dates × 11 currencies.
- Two runs produce byte-identical outputs.

**2. Site builder:** `tools/build_fuel_slice1.py` (standard library only).
- Pins its 6 inputs: the 4 extraction outputs, the source MANIFEST, and the released `petrol-case/data/monthly_reconciliation_2026.csv` (the same pin as the petrol builder). It also pins the extraction script by identity.
- It does the week matching, the FX reference conversion, the tax splits, the reconciliations, the UK golden test (full-precision cells) and the UK display test. It then writes `fuel/`.
- `--check` rebuilds read-only and compares byte for byte. Result: `CHECK OK: 6 inputs and 1 research script verified, 151 outputs byte-identical`.

## What is in `fuel/` (153 files)

**Base page `fuel/index.html`:**
- Explanation, provenance badge with the vintage, and the three-label legend.
- "What this is, and what it isn't".
- The explorer mount: one button, which loads the script on click.
- The **default summary without a script**: the latest week for every eligible retail series, both fuels, in its own unit plus EUR/l, with SA, UK, US and NZ listed first.
- The EU-27 aggregate (labelled, separate) and the SA diesel wholesale line.
- Brent monthly figures, the V7 schematic, the coverage table, the dated-records table, and sources/licences/changes.

**Static tables (no script):**
- 68 series pages `fuel/t/<series>.html`, each with a CSV:
  - 27 EU members × 2 fuels;
  - the EU-27 aggregate × 2;
  - UK, US, NZ and Japan × 2 each;
  - SA petrol, SA diesel 0.05% S, SA diesel 0.005% S;
  - World Bank Brent.
- Each row is one selected week: Monday; date, period or interval; value; tax split where published or permitted; EUR/l; the ECB fixing used; status; and linked event ids.
- Dated records: `fuel/events.html` (index) plus one page per calendar quarter (`events-2025q4` … `events-2026q4`), all 149 records.

**Script:** `fuel/explorer.js`, hand-written, no dependencies. Explorer views:

| View | What it shows |
|---|---|
| V2 | Small multiples, own scales, up to 8 places. Statutory steps, NZ week bars, gaps not joined, typed event lines. |
| V5 | EUR dot plot of all eligible places. The EU-27 aggregate is a checkbox, default off. |
| V3 | "Taxes and charges included in this price", with unsplit sources hatched and NZ diesel's RUC exclusion stated. |
| V4 | SA CEF attribution between adjustment dates only, and NZ components between any two published weeks. |
| V1 | World Bank monthly Brent, with the external-event marker and the held daily line stated. |
| V6 | Coverage grid and record counts. |
| SA diesel panel | Wholesale, both grades, kept out of the retail views. |

- There is one `aria-live` readout.
- State is in the URL (`v, f, w, p, g, a, b, na, nb, vin`).
- Data files load on request, with their size shown in the readout first.
- Failure states are visible: data file failed to load, incompatible file version, and FX stale.

**Data files:** `fuel/data/*.json`, 8 files. **Stylesheet:** `fuel/fuel.css`, house tokens only.

## Rules implemented (spec 01.1 + 01.2)

- **Week matching:**
  - point series match on the observation dated in the week;
  - Japan matches on the survey dated in the week (5 Tuesday surveys are chipped);
  - NZ matches on the ISO week;
  - SA uses the price in force on the Monday.
- **Permitted gaps, exact:** SA 0.005% S on 1 Dec 2025; Japan on 29 Dec 2025, 4 May and 21 Sep 2026; NZ on 30 Nov 2026. Any other gap fails the build.
- **SA opening week:** the 5 Nov 2025 row of the CEF statistics table. Petrol is 2,112.00 c/l. Diesel is 1,913.35 c/l, assigned to the 0.05% S grade by our 13/13 match. That interval shows no composition. The 2 Dec 2026 interval is never matched to a week.
- **FX:**
  - the fixing on the reference date;
  - the previous fixing, at most 4 days back, **only** on a TARGET closing day;
  - otherwise the build fails (completeness against the 257-date calendar);
  - the NZ period mean uses exactly the expected in-period fixings;
  - statutory prices use the Monday's fixing;
  - non-euro EU members are the Commission's EUR only (D-2).
- **Rounding:** calculations use full source precision, and display follows the 01.2 table. The UK latest week shows 157.47 and 190.02 p/l, matching the CSV.
- **Events:** four types only. The SA April attribution is quoted as an official attribution. BG is a policy record (euro adoption) plus a methodology record (redenomination, not a tax change). The NZ pause covers the importer cost and margin series only.

## Checks run on the working tree

**Build and tests:**
- Build, then `--check`: byte-identical, exit 0.
- `tools/test_build_fuel_slice1.py`: **ALL PASS, 39 lines** (evidence `tests.txt`):
  - the clean `--check`;
  - FX-1 to FX-7, each naming its layer;
  - 6 more value and structure assertions;
  - 12 corruption cases × (pinned, re-pinned) = 24. These include FX-8 (one in-period NZD fixing removed, mean still computable), FX-9 (Monday USD fixing removed) and a value on a TARGET closing day. The pinned variant of FX-8 is the identity-layer FX-10. Re-pinned cases must fail in content validation, not at the pin.
  - a changed research script, rejected by its identity;
  - tampered output, which fails `--check` and is not rewritten.

**Browser** (`tools/check_fuel_preview.py`, Playwright with Chrome; evidence `browser-checks.json`):
- axe-core 4 (WCAG 2 A/AA, 2.1 AA, best practice): **0 violations** on 10 pages and on the open explorer.
- **No horizontal overflow** at 1280, 640 and 390 px on those pages, and at 1280 and 390 px on **all 75** `fuel/` HTML pages with JavaScript off.
- 181 keyboard tab stops on the base page with JavaScript off, all with a visible focus outline.
- No console errors except the Google Fonts request, which this environment blocks.
- All seven explorer views render.
- The URL-state round trip passes: diesel, 6 Apr 2026, DE/JP/UK, with the previous-fixing note for that TARGET Monday and the UK bank-holiday note.
- A 404 data file gives the failure readout. A wrong vintage gives "incompatible file version".

**Not done:**
- Manual screen-reader check: deferred site-wide by Chad, recorded as not done.
- Live-site and font measurements (fonts are unreachable here).

## Budgets (measured; 1 KB = 1,000 bytes; evidence `measurements.json`)

| Item | Cap | Measured |
|---|---|---|
| Base page HTML (`fuel/index.html`) | 40,000 decoded | **34,791** (gzip 8,109; brotli 6,244) |
| Base page total, non-font (HTML + `style.css` + `fuel.css` + mark + favicons) | reported | 47,010 decoded; gzip 15,189; brotli 12,776 |
| Largest static page | 40,000 decoded | **23,203** (74 pages) |
| Script | 30,000 decoded | **28,367** (gzip 9,260) |
| Largest data file (`taxes.json`) | 60,000 decoded | **41,620** |
| First activated view: `explorer.js` + `meta.json` + `prices-petrol.json` + `events.json` (default V2 with SA, UK, US, NZ and the V5 dot plot of all eligible places, as actually requested) | 40,000 compressed, non-font | **25,495 gzip** (brotli 19,620; decoded 106,372) |
| Cold first use (base page + first activated view) | reported | gzip 40,684; brotli 32,396; decoded 153,382 |
| Fonts | none added | The module links the same house font CSS as the released pages. Not measurable here. |

## Deviations and open points for review

1. **Not pushed.** This session's tooling denied push access to the repository, so the candidate is frozen as a local commit. A git bundle and a copy of the tree are in the research folder (`website/fuel-preview/`). Pushing the branch needs that access, or Chad doing it.
2. **No link from the existing home or nav pages to `fuel/`.** Adding one would change released pages, so it is left for the release decision. The fuel pages' own nav includes Home, Petrol, Fuel and Sources.
3. **Event table on the base page.** Listing all 149 records would break the 40,000 B base-page cap. So the base page lists the 19 records outside the EU tax-rate tables in full, gives the EU tax records as counts per member, and links the full quarter pages. This is the 01.2 pagination rule applied to records.
4. **EU-27 aggregate:** two pages (one per fuel), not one, to keep one series per page.
5. **V4 NZ.** Both NZ endpoints are selectable (any two published weeks). The bridge is labelled provisional when an endpoint is provisional. SA endpoints are adjustment dates only.
6. **Japan basis** is labelled "point (survey day)". The diesel transaction tax stays unknown, and no tax split is shown.
7. **EIA binary spreadsheets.** The US values are in `slice1_observations.csv`, so GPT can compare them without `xlrd`.
