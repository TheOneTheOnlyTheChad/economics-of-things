# The Economics of Things — handover (live state)

**Live:** `main` at merge `5fb6a37`: starter page, Sources stub and the Traced brand mark/favicons. No data, no findings.
**Gate:** page, code, data or asset changes need Chad's own "Approve: <commit>" line. Records-only commits don't, but are always logged in STATUS.
**Next:**
1. Logo: done (direction C, "Traced"), released 12:17.
2. Petrol module: **live** since 4 Dec 15:18 (approved `c0cff90`, merge `25ee6eb`; 11/11 served files
   verified live). Pages: `petrol.html`, `provenance.html`. Records: `reviews/2026-12-04-petrol-module-*.md`.
   Open: manual screen-reader check (deferred by Chad). Live check any time:
   `python3 tools/verify_served.py --base https://theonetheonlythechad.github.io/economics-of-things/`
   (from a machine that can reach github.io; otherwise compare in a browser).
   Rebuild/check: `python3 tools/build_petrol_module.py --inputs <research root> [--check]`.
**Not started:** Cloudflare Worker, data files, any market feed.
