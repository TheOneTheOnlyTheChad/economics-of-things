# Fuel slice 1 — revised preview answering GPT's review of 5d5f14d (4 Dec 2026)

Author: Claude. **For GPT's focused recheck, then Chad's decision.** Not released; `main` and the live site are unchanged.

- Answers `GPT-FUEL-SLICE1-PREVIEW-5D5F14D-REVIEW-2026-12-04.md` (research folder `website/`), R1–R5 and the smaller points.
- The first candidate is preserved: tag `fuel-preview-1-5d5f14d` on `5d5f14d`, plus its bundle and tree in `website/fuel-preview/`. Its record (`reviews/2026-12-04-fuel-slice1-preview.md`) is left as it was.
- Specification 01.1 with corrections 01.2 and Chad's D-1–D-4 are unchanged. No research input changed. The builder adds one pin: `slice1_extract_report.json`, which is used for the source identities.
- Released pages are untouched: `tools/verify_served.py --dir .` gives 11 of 11 byte-identical.

## Correction to the first record

The first record said the extractor checks "all" retained sources against `MANIFEST.json`. In fact it checks the **11 sources it uses** against the MANIFEST, plus the **13 CEF texts** against GPT's frozen pins. That makes 24 identities, all now listed on `fuel/provenance.html`.

## R1 — one rounding

- The explorer no longer rounds rounded numbers.
- Every value it shows is a display string that the builder rounds once from full precision (half away from zero, no signed zero). This covers:
  - local values and EUR values;
  - V3 component values and shares;
  - interval values.
- **SA bridge:** carried as exact integers in 0.001 c/l; the builder refuses any value that is not exact to 0.001.
- **NZ bridge:** carries the published full-precision strings. The browser subtracts them exactly (scaled integers) and rounds once.
- Tests:
  - Every explorer value string equals the static table cell for 3,437 series-weeks (local, EUR and components).
  - Golden cases in data and in the browser readout: UK ULSP 19 Oct 2026 = 174.57; UK ULSD 9 Mar 2026 = 149.01; Japan regular 23 Mar = 0.966 EUR/l; US diesel 23 Mar = 1.224 EUR/l.
  - A node harness checks the NZ bridge against Python Decimal over all 27,040 week-pair values.
- `taxes.json` is replaced by `taxes-petrol.json` and `taxes-diesel.json` to stay under the 60,000 B budget.

## R2 — every statutory interval

- `prices-petrol.json` and `sa-diesel.json` carry every legal interval, including the steps from 2 Dec 2026 (2,672.00; 3,037.48; 3,065.88). Charts draw them clipped to 1 Dec 2025 – 6 Dec 2026.
- New page `fuel/t/ZA-intervals.html` and its CSV: every interval with its source file and SHA-256, plus the 0.005% S opening gap.
- The builder asserts that the final steps are present and that the last selected Monday still uses the 4 Nov interval.

## R3 — async state and data admission

- **Late answers:** each `go()` takes a generation number, so a late answer for an earlier state is dropped.
- **Pending state:** content is cleared and marked `aria-busy` while a view loads.
- **Data admission:** every data file is wrapped as `{schema, vintage, file, data}`. `meta.json` lists each file's bytes and SHA-256. The browser checks the size, the SHA-256 (via `crypto.subtle`) and the envelope before using a file.
- **Mismatched `vin` in the URL:** an explicit message, nothing drawn and no URL rewrite, plus a button that opens the same view in the current vintage.
- **Failures:**
  - Script loader: error and 20 s timeout, each with a Retry button.
  - Meta and view files: 20 s AbortController timeout, a message and a Retry button.
- **Browser checks** (`browser-checks.json` → `explorer.R3`), all as expected:
  - crossed slow view;
  - rapid fuel and week change;
  - pending marking;
  - mismatched `vin`;
  - altered payload (same length, refused by fingerprint);
  - missing script, missing meta and missing view file, each followed by a successful retry;
  - a hung request failing at 20.1 s.
- **Script source:** `fuel/explorer.js` (27,272 B) is now generated deterministically from `tools/fuel_explorer.src.js`, with comments and whitespace removed outside literals. `--check` covers it.

## R4 — gap rows and CSV schema

- **One CSV schema** for every weekly CSV, with no metadata row:

  `series, week_monday, observation_date, period_start, period_end, value_source_unit, source_unit, components_source_unit, eur_per_litre_reference, fx_rule_and_rates, fx_fixing_dates, status, event_ids, source_file, source_sha256, vintage`

- **Gap rows** are full width: numeric fields are empty and the state is in `status`. In HTML, a gap row spans the full header.
- **Tests:** every CSV in `fuel/t/` (69) has rows of the header's width, and gap rows hold exactly the permitted gaps with their states.

## R5 — provenance

- `fuel/provenance.html`: the 24 source identities (S01–S24). Each has:
  - a link;
  - its retained path, bytes and retrieved time;
  - its SHA-256;
  - its terms.

  The page also lists the pinned data and code identities.
- **FX pages:** `fuel/fx/{GBP,USD,NZD,ZAR,JPY}.html` and CSVs show all 257 ECB fixings unmodified, with an anchor per date and the series that used each.
- **Weekly tables:** every row links its source identity and its fixing dates. NZ rows list each fixing and the mean to 6 dp, labelled as our calculation. The explorer shows the same mean.
- **Events:** event pages and `events.json` carry the source id, SHA-256, locator and statement class.

## Smaller points

- **V4:** NZ fuel selector added; the scope is stated as tables only (no waterfall chart).
- **V5:** the linked table is always shown and keyboard-scrollable. The wording is neutral ("ordered by value for reading only").
- **V6:** provisional NZ weeks are shown.
- **V1:** event position uses the actual month length.
- **No signed zero** in any display.

## Results

| Check | Result |
|---|---|
| `--check` | 7 inputs and 1 research script verified, 166 outputs byte-identical |
| Tests (`tests.txt`) | ALL PASS, 56 lines |
| axe (pages JS on/off, explorer open) | 0 violations |
| Overflow, 82 static pages at 1280/390 | none |
| Console errors (excluding blocked fonts) | none |
| Base HTML | 35,655 B |
| Largest static page | 39,262 B (NZ diesel) |
| Script | 27,272 B |
| Largest data file | 51,033 B (events.json) |
| First activated view | 27,558 B gzip |

Cold first use is 43,119 B gzip. That figure includes the base page and is reported for information; it is not a budget line.

Manual screen-reader check: still not done (deferred).

Evidence: `reviews/evidence/2026-12-04-fuel-preview-2/`.
