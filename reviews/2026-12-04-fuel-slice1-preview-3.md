# Fuel slice 1 — revision 3: focused corrections after GPT's recheck of 337f729 (4 Dec 2026)

Author: Claude. **For GPT's focused recheck, then Chad's decision.** Not released; `main` and the live site are unchanged.

- GPT's recheck of `337f729`: 56/56 supplied tests pass, GPT's research verifier passes all 109 pins, and R1, R2, R4 and R5 are closed. Two corrections were asked for. Nothing else changed: no decision, research input, pin or data value.
- The previous candidate is preserved: tag `fuel-preview-2-337f729`, plus its bundle and tree in `website/fuel-preview-2/`. Its record (`reviews/2026-12-04-fuel-slice1-preview-2.md`) is unchanged.

## 1. Timeout through the whole response (R3 follow-up)

- **The defect:** at `337f729`, `timed()` cleared its 20 s timer as soon as the response headers arrived, so a body that stalled part-way stayed pending for ever.
- **Reproduced:** the same probe was run against both scripts (`stall-reproduction.txt`). The `337f729` script was still pending after 32 s; the revised script failed at 20.1 s with Retry.
- **The fix:** one deadline now covers the whole request, headers and body (`arrayBuffer()`). `fetch` races a deadline promise. On expiry the request is aborted (AbortController where available) and the same message and Retry path are used.
- **New browser control** (`browser-checks.json` → `explorer.R3.headers_then_body_stalls`): a local server sends 200 with Content-Length 5000 and a few bytes, then stalls.
  - Tested for a view file (`upstream.json`) and for `meta.json`.
  - Both fail at 20.1 s with "no response within 20 s" and a Retry button. Retry recovers both.
  - The existing no-headers control (`hung_request_bounded`) still fails at 20.1 s.
- **Asset version** bumped to `202612042058` so a cached copy of the old script can't be reused.

## 2. SA diesel to 3 dp

- **Agreed format:** the corrections 01.2 display table says "SA diesel | c/l, 3 dp (as printed)". The builder had applied 2 dp to every ZAc/l series. SA petrol stays at 2 dp.
- **The fix:** `unit_disp()` sets 3 dp for `ZA-diesel*`. It applies to the weekly tables, the interval table and CSV display, the base-page summary and `sa-diesel.json`; for example, 3,037.480 and 3,065.880 from 2 Dec 2026, and 1,913.350 on 1 Dec 2025. Amounts are unchanged.
- **New test line:** every SA diesel display in the chart data, both weekly tables and the interval table has exactly 3 decimals.

## Results (on the frozen bytes)

| Check | Result |
|---|---|
| `--check` | 7 inputs and 1 research script verified, 166 outputs byte-identical |
| Tests | ALL PASS, 57 lines (56 + the 3 dp line) |
| Browser | axe 0 violations; no overflow on 82 pages; no console errors (excluding blocked fonts); R1 golden readouts true; every R3 scenario as expected |
| Budgets | all met; script 27,428 B; first activated view 27,600 B gzip |
| Released files | 11 of 11 byte-identical |

Manual screen-reader check: still not done (deferred).

Evidence: `reviews/evidence/2026-12-04-fuel-preview-3/`.
