# Petrol module — branch preview record (4 Dec 2026)

Author: Claude. For GPT's preview review, then Chad's decision. Branch `petrol-module`, based on `main` `5e16df0`. Not released; `main` and the live site are unchanged. The specification is `website/CLAUDE-SITE-ASSESSMENT-01-PETROL-MODULE-v1.1-2026-12-04.md` in the research folder (GPT PASS). Chad's decision on D1–D9 (verbatim): "all as recommended".

## What the branch changes
- New: `petrol.html` (generated), `assets/petrol/petrol-module.json` and `assets/petrol/catalogue.json` (generated), `tools/build_petrol_module.py`, `tools/test_build_petrol_module.py`, this record.
- Edited: `index.html` (Petrol link; teaser now "how it moved in 2026 and CEF's accounting split"); `sources.html` (Petrol link; source list with terms); `style.css` (module styles); `REGISTER.md`, `STATUS.md`, `HANDOVER.md`.
- No JavaScript anywhere on the site. No CEF or Stats SA files are hosted.

## File identities at the preview commit
| File | Bytes | SHA-256 |
|---|---|---|
| `petrol.html` | 39473 | `c432ca5c85fe276ee35dcde4689b659ce876be7b5f5856fd4635384a1d00dc69` |
| `assets/petrol/petrol-module.json` | 10250 | `8a8233778f5731fee659e44aa2a75b79265e51c072bcd2a6a52660d9f13acf40` |
| `assets/petrol/catalogue.json` | 3416 | `04fdfd60a91a44822a97a3fac59e39456b01e1c932df72be785293f9e68de575` |
| `index.html` | 2722 | `4c2babd1f4dbcac678329f1e9474b5a3741d0d8f139ecfc605758fc611ea1df2` |
| `sources.html` | 7569 | `35f6b1dd4cde9b6a458926affcf2e64668007137a02d1a60666b774e0a909d9d` |
| `style.css` | 4603 | `6de7da8a2665d901e483802e440b3ff405fbcecdd8e5d4d354c6a1a1cf7c2176` |
| `tools/build_petrol_module.py` | 45551 | `7810843d8065daa2d0c0c709057aaee5771c8730f6a3a7ea6d1566184285580d` |
| `tools/test_build_petrol_module.py` | 5960 | `68922d87d3700abdd5f002c5076874e1a76a7edd3ee8cd5d51962ba77cbd859d` |

## Inputs (pinned in the build script)
The five reviewed research files named in the assessment, by size and SHA-256, plus one addition: **`GPT-CURRENT-SOURCE-REGISTER-2026-12-04.csv`** (23,681 bytes, `3849557c…7d`), used only for the official source URLs on each row. This is a deviation from the assessment's input list, recorded here for review. The optional full-precision `cpi_fuel_series_2026-v1.1.json` was not needed: the page shows only fields present in the CSV, at its precision. Inputs were read from the private archive copy, whose 214-file manifest digest matched the Mac folder at 12:56 SAST.

## Build and check
- `python3 tools/build_petrol_module.py --inputs RESEARCH_ROOT` writes the three generated files deterministically. Two consecutive builds were byte-identical.
- `--check` (read-only) rebuilds in a temporary directory and compares: `CHECK OK: 6 inputs verified, 3 outputs byte-identical`.
- Validation (fails with a message, writes nothing): every pin; 12 releases in order plus the baseline; an unbroken price chain; each published change consistent with its prices; the composition summing exactly to the 2 Dec price; CEF's additive list summing exactly to 531.000 and equal to the net change, with grouped rounding 0.680 + 0.22 = 0.900; the April-only bridge diagnostics kept out of the list; 11 CPI months in order; no non-finite numbers; each contribution inside its rounding range; decile ties recomputed from published rates and checked against the export; the decile file's headline matching the CPI file; and the fixed text claims (D10 highest in 10 of 11 months with D8 in February, lowest always D1 or D2, slate zero through April then 122.70 from 6 May, levy components).

## Focused corruption checks (`tools/test_build_petrol_module.py`): ALL PASS
- Clean build equals the committed outputs (3/3).
- Ties: Dec 2025 lowest D1 D2, Apr 2026 lowest D1 D2, Feb 2026 highest D8.
- 12 corruption cases, each run twice (24 runs): with the original pin (the pin check rejects it) and re-pinned (content validation rejects it). The cases: missing period, duplicated period, changed period label, non-finite value, contribution outside its range, tie disagreement, broken price chain, missing release, split not summing to 531, an April diagnostic leaking into a second month, composition not summing, fuel levy changed.
- Tampered output: `--check` exits 1, and nothing is rewritten.

## Accessibility and layout (Playwright/Chromium, JavaScript off for screenshots)
- axe-core 4 (WCAG 2 A, AA, 2.1 AA, best-practice): **0 violations** on `petrol.html`, `index.html` and `sources.html`.
- Contrast against the background: dim text 5.89:1, body text 14.51:1, accent 11.13:1, the D1 line 15.08:1.
- Keyboard: tabbing reaches every link, both disclosures and both table scroll regions, each with a visible focus outline. Nothing is hover-only. The page has no script.
- Widths: no horizontal overflow at 1280, 640 (200% zoom equivalent) and 390 px. The two wide tables scroll sideways inside labelled, focusable regions.
- Every chart has an SVG `<title>` and `<desc>` listing its values, a caption, and a full HTML table. Negative values are drawn as dashed outlines with a minus sign, not by colour alone. Decile lines differ by dash pattern and carry end labels.

## Size budget (D7; 1 KB = 1,000 bytes; measured on a local server, cold load)
| Item | Cap | Measured (decoded) |
|---|---|---|
| Page HTML | 40,000 | 39,473 |
| Module data (`petrol-module.json`; not loaded by the page) | 20,000 | 10,250 |
| Module script | 30,000 | none |
| All non-font first-load requests (HTML, CSS, header mark, two favicons) | 120,000 | 48,659 (gzip estimate ~16 KB) |
| Fonts | reported separately | not measured: this environment can't reach Google Fonts |

Transfer sizes on GitHub Pages and the font request are measured live at the release-candidate stage. The page is within 527 bytes of its HTML cap, so any wording growth at review needs trimming elsewhere.

## Not done at preview
Live served-file manifest and verifier (release-candidate step); live transfer and font measurement; a manual screen-reader pass (only the automated scan and structure checks were run).
