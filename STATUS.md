# The Economics of Things — status log (newest first, SAST)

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
