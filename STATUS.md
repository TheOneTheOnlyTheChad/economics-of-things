# The Economics of Things — status log (newest first, SAST)

- 4 Dec 2026 13:48 SAST: GPT's focused recheck of `2284da7`: PASS (R1, R2 and small corrections closed; not publication approval). Release candidate prepared on `petrol-module`: served-files manifest `release/served-files.json` (11 files) and `tools/verify_served.py`; fonts measured on the live starter page (Latin subset worst case 64,484 bytes + 857-byte CSS). Manual screen-reader check deferred by Chad ("in the other project we have left the screen recorder test etc for now no one is using the site as yet"); not done. Record: `reviews/2026-12-04-petrol-module-rc.md`. Awaiting Chad's Approve line.
- 4 Dec 2026 13:25 SAST: Petrol preview revision 2 on `petrol-module`, answering GPT's preview review of `cf26dfd`. R1: new generated `provenance.html` (32 sources: link, retained or not, size and SHA-256, retrieval time and route, use, check scope), method pointer (Stats SA Report 01-41-01, ss 8.1.1/8.2.3), five research scripts pinned, Sources and REGISTER wording narrowed. R2: Chad kept the all-month decile table ("Keep all-month table (Recommended)"), recorded as a deviation. Small corrections done. 33 test lines pass, axe 0 violations on 4 pages, page 39,656 bytes. Record: `reviews/2026-12-04-petrol-module-preview-2.md`. Awaiting GPT's focused recheck.
- 4 Dec 2026 13:05 SAST: Petrol module preview on branch `petrol-module` (Chad: "all as recommended" on D1–D9). Build + read-only check, 27 corruption checks pass, axe 0 violations, page 39,473 bytes (cap 40,000). Record: `reviews/2026-12-04-petrol-module-preview.md`. Awaiting GPT's preview review, then Chad's Approve line.
- 4 Dec 2026 12:24 SAST: Records-only commit (rule set by Chad today, see START-HERE §2): this entry, the release
  entry below, the HANDOVER update and the records-only rule.
- 4 Dec 2026 12:17 SAST: Brand released. Chad's line "Approve: ee5bf163703141975e8c3fc9ecc08db64783940f"; merged
  `--no-ff` as `5fb6a37` (tree identical to the approved head). Live after deploy: 7/7 served files
  (index.html, sources.html, style.css, 4 files in assets/brand/) byte-identical. Branch `brand-ui` deleted 12:19.
- 4 Dec 2026: Brand on branch `brand-ui` (Chad picked direction C, "Traced"): `assets/brand/` eot-mark.svg (header, 32 px), eot-mark-small.svg (narrow screens and SVG favicon), favicon.ico (16/32/48), apple-touch-icon.png (180). Header mark on both pages; narrow-screen header wraps. Released 12:17 (entry above).
- 4 Dec 2026: Repository created (public) by Claude on Chad's go (relayed brief from the Mother Earth
  thread, then his own choices in chat: backup and site both now; release gate starts after the
  starter page). Starter page and Sources stub published from `main`, in Mother Earth's house style.
  No data or findings published. Private research backup `economics-of-things-archive` created the
  same day and restore-tested (185 files, byte-identical to the Mac folder).
