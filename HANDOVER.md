# The Economics of Things — handover (live state)

**Live:** `main` (latest release merge `2c77bbc`, approved `15eed34`): home page with Petrol and Fuel cards, Sources, the petrol and inflation module (`petrol.html`) and its provenance page (`provenance.html`), fuel slice 1 "Crude to pump, 2026" (`fuel/`), Traced brand. Records-only commits may follow on `main`.
**Gate:** page, code, data or asset changes need Chad's own "Approve: <commit>" line. Records-only commits don't, but are always logged in STATUS.
**Next:**
1. Logo: done (direction C, "Traced"), released 12:17.
2. Petrol module: **live** since 4 Dec 15:18 (approved `c0cff90`, merge `25ee6eb`; 11/11 served files
   verified live). Pages: `petrol.html`, `provenance.html`. Records: `reviews/2026-12-04-petrol-module-*.md`.
   Open: manual screen-reader check (deferred by Chad). Live check any time:
   `python3 tools/verify_served.py --base https://theonetheonlythechad.github.io/economics-of-things/`
   (from a machine that can reach github.io; otherwise compare in a browser).
   Rebuild/check: `python3 tools/build_petrol_module.py --inputs <research root> [--check]`.
3. Fuel slice 1 "Crude to pump, 2026": **live** since 5 Dec 06:16 (approved `a3aca47`, merge `60313c6`;
   178/178 served files verified live 06:19:17 SAST). Pages under `fuel/`. Records: `reviews/2026-12-04-fuel-slice1-preview*.md`,
   `reviews/2026-12-05-fuel-slice1-*.md`. Open: manual screen-reader check (deferred). Historical snapshot, vintage
   FUEL-2026-12-04-A; any refresh needs Chad's instruction and the full review-and-approve loop.
   Rebuild/check: `python3 tools/build_fuel_slice1.py --inputs <research root> [--check]`; tests `tools/test_build_fuel_slice1.py`.
4. Site tidy-up 01: **live** since 6 Dec 14:39 (approved `15eed34`, merge `2c77bbc`; 178/178 verified live 14:41:52 SAST).
   Home Fuel card; nav Home · Petrol · Fuel · Sources on every page; Fuel section in Sources; badges and future tense removed.
   Records: `reviews/2026-12-06-site-tidyup-01-*.md`. Petrol nav lives in `tools/build_petrol_module.py` (catalogue pins it).
**Not started:** Cloudflare Worker, data files, any market feed.
