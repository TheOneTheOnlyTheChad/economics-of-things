# Petrol module — branch preview record, revision 2 (4 Dec 2026)

Author: Claude. For GPT's focused recheck, then Chad's decision. Branch `petrol-module`; the first preview was frozen at `cf26dfd` and its record (`reviews/2026-12-04-petrol-module-preview.md`) is kept unchanged. This revision answers GPT's preview review `GPT-PETROL-MODULE-PREVIEW-REVIEW-CF26DFD-2026-12-04.md` (research folder, `website/`). Not released; `main` (`5e16df0`) and the live site are unchanged.

## Chad's decision on R2 (deviation, recorded)
GPT's R2 asked for a decile month selector. Chad chose to keep the all-month table instead (his answer, verbatim: "Keep all-month table (Recommended)"). So the decile section remains one table with D1–D10 for all 11 months, plus All urban, Highest, Lowest and D10−D1 rows, in a labelled, keyboard-focusable scroll region. This departs from the assessment's selector wording and is recorded here as a deviation by Chad's decision; no selector or script was added.

## R1: public provenance
- **New generated page `provenance.html`**, built by the same script from the pinned source register. It lists the 32 sources used (SRC-001–014, 016, 017, 019, 022–036; the register's unused or context-only SRC-015, 018, 020, 021 are excluded). For each: official link; whether a private copy was kept, with its size and SHA-256; retrieval time and route; what it was used for; GPT's recorded check scope and locator; any open note. It says plainly that copies are private and unpublished, and that it records identities and earlier check scopes, not a fresh audit.
- **Retrieval routes** come from my status log: CEF files via Chad's Chrome (08:52); Stats SA files by Chad's manual browser download (09:35–09:39, and 10:23 for SRC-033); SRC-014 (09:13) shows "not recorded" because the route wasn't logged. Unretained records with no time show "(no time recorded)".
- **Unretained records** (SRC-034, 035, 036) are headed "not retained", show "no fingerprint", and carry their register notes (parsed text inspected; search-retrieved but direct open failed; opened). The page states their checks are historical and their bytes can't be re-verified.
- **Method pointer:** Stats SA, Consumer Price Index: Sources and Methods 2026 (Report 01-41-01, SRC-022), sections 8.1.1 and 8.2.3 (index formula and additive contributions), plus section 4.3 and Annexure 1 (fuel and lubricants hierarchy). On the petrol page credits (sections 8.1.1 and 8.2.3, linked), the provenance page and the catalogue.
- **Research code pinned:** the five research scripts behind the data files are now checked by size and SHA-256 at every build (they are not executed): `reconcile.py` (4,243, `7ffdad8d…698b3d`), `parse_releases.py` (5,893, `3e82de37…9d9a5a`), `reconcile_monthly.py` (14,180, `177b376f…25902f`), `cpi_fuel_series_v1_1.py` (14,971, `cb7bbe39…0cbf0e`), `cpi_deciles.py` (8,832, `80a7eadb…29a`). Full hashes are in the catalogue and the build script.
- **Catalogue** (`assets/petrol/catalogue.json`) adds `method` (with URL), `research_code`, `builder` (path and SHA-256 of the build script), `provenance`, and the provenance page among its `outputs`.
- **Sources page:** the opening line no longer says all sources were checked against retained copies. It now says the CEF and Stats SA files were retained with size and SHA-256, that the three government statements were not, and links the provenance page. The government-statements heading gains their historical check status.
- **REGISTER.md:** the Stats SA "Commercial use: not applicable…nothing is sold" line is replaced by the terms that apply to this use (acknowledge Stats SA as the source of the basic data and state the analysis is our own processing), noting that file-specific no-sale conditions stay with their source. The CEF line now says broader uses (for example hosting or copying CEF documents) need a separate rights assessment, and permission where that assessment requires it. The intro points to `provenance.html`.

## Small corrections
- Decile caption now names the rows: "The Highest and Lowest rows list every highest and lowest decile, ties included."
- Catalogue `rounding.shares`: "rounded to 0.1%, except pump rounding shown to 0.001% (its share is about -0.0075%)".
- The first record said the keyboard reaches "both disclosures". That was wrong: the page has one `<details>` disclosure. The tab-stop count below is measured, not described.
- The sixth input, `GPT-CURRENT-SOURCE-REGISTER-2026-12-04.csv`, is used for URL lookup plus source-record existence and consistency checks (each used source present; retained yes/no agreeing with a recorded hash), and now also for the provenance page's content. The first record described it only as URL lookup.

## Other changes
- `style.css`: provenance layout (definition-list grid that collapses to one column under 480 px; long hashes wrap). Stylesheet version tag moved to `v=202612041321` on all four pages so a cached older stylesheet isn't reused.
- `--check` now reports `CHECK OK: 6 inputs and 5 research scripts verified, 4 outputs byte-identical`.

## File identities (working tree frozen in the revision-2 commit)
| File | Bytes | SHA-256 |
|---|---|---|
| `petrol.html` | 39656 | `e0f7423cea9ce8eaa8900d183efcf4b9dfe5a44af4c93c0adddc2f272cda37a4` |
| `provenance.html` | 27875 | `7091a212fc7c59a38ef556ff9245bdfc26d180de764edd0575161a37d42ef30f` |
| `assets/petrol/petrol-module.json` | 10250 | `8a8233778f5731fee659e44aa2a75b79265e51c072bcd2a6a52660d9f13acf40` (unchanged) |
| `assets/petrol/catalogue.json` | 5027 | `dcc0c510187e8de2e3d5f23d8f3d8ea8b2c26bd3398a5491ddee4b39f2ce5c01` |
| `index.html` | 2722 | `67d41759ede31fdd0298228eb7a5e35389d29261fb2ffee453aa34f2244b29ac` |
| `sources.html` | 7988 | `15896738498a2bc6c244a9fc5bf5638aac3adf6c50e364802a1cff821411fbff` |
| `style.css` | 5083 | `4dc4844f9972c0e979d511073fdcbae7c57d2b3e51c919d96a97a6c20fcaf384` |
| `REGISTER.md` | 3884 | `24b3105b8be9bb81c2f2b64cae27902d7f9efe75adcc32e9b7d6b56d4142b994` |
| `tools/build_petrol_module.py` | 52557 | `c86528537360082cb8de563b70b2435bb2163142e5d8ef2c30dc1678e5897e2a` |
| `tools/test_build_petrol_module.py` | 6761 | `73650dcda0db74319884eb0c39942b264a31d1275115336967eceaa36684ac24` |

## Checks run on this working tree
- Build, then `--check`: byte-identical, exit 0. Inputs read from the private archive copy (byte-identical to the Mac folder at its last refresh).
- `tools/test_build_petrol_module.py`: **ALL PASS, 33 lines**: 4 clean-output matches, 3 tie checks, 12 corruption cases × (pinned, re-pinned) = 24, a changed research script rejected by its recorded identity, and output tampering rejected by `--check` with nothing rewritten. Re-pinned runs now also require that the rejection comes from content validation, not from a pin. Output kept at `reviews/evidence/2026-12-04-petrol-preview2-tests.txt`.
- Playwright Chromium + axe-core 4 (WCAG 2 A, AA, 2.1 AA, best-practice): **0 violations** on `petrol.html`, `provenance.html`, `index.html`, `sources.html`.
- Widths: page width equals the viewport at 1280, 640 and 390 px on all four pages (no horizontal overflow). The provenance page overflowed at 390 px in my first run (long hashes inside a grid); fixed before this record.
- Keyboard, one Tab cycle: every stop shows a focus outline; no `<script>` elements on any page. Stops per page are in the evidence JSON.
- Evidence: `reviews/evidence/2026-12-04-petrol-preview2-checks.json` and full-page screenshots (JavaScript off) of the petrol and provenance pages at 1280 and 390 px.

## Size budget (D7; 1 KB = 1,000 bytes; local server, decoded)
| Item | Cap | Measured |
|---|---|---|
| Page HTML (`petrol.html`) | 40,000 | 39,656 (344 bytes headroom) |
| Module data (both JSON files; not loaded by the page) | 20,000 | 15,277 |
| Module script | 30,000 | none |
| Non-font first load (HTML 39,656 + CSS 5,083 + header mark 372 + favicons 3,847 and 364) | 120,000 | 49,322 |
| Fonts | reported separately | not measured here: this environment can't reach Google Fonts |

`provenance.html` (27,875 bytes) is a separate page, not part of the petrol page's first load.

## Still for the release-candidate step
Served-files manifest and verifier; live transfer and font measurement; a manual screen-reader pass (only automated scans and structure checks were run).
