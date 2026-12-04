# The Economics of Things — handover (live state)

**Live:** `main` at merge `5fb6a37`: starter page, Sources stub and the Traced brand mark/favicons. No data, no findings.
**Gate:** page, code, data or asset changes need Chad's own "Approve: <commit>" line. Records-only commits don't, but are always logged in STATUS.
**Next:**
1. Logo: done (direction C, "Traced"), released 12:17.
2. Petrol module: assessment v1.1 PASS (GPT); Chad chose all D1–D9 as recommended; preview on branch
   `petrol-module`. GPT's review of `cf26dfd` asked for R1 (public provenance) and R2 (decile selector);
   revision 2 does R1 and records Chad's choice to keep the all-month decile table (record
   `reviews/2026-12-04-petrol-module-preview-2.md`). GPT recheck PASS. Release candidate record
   `reviews/2026-12-04-petrol-module-rc.md`; awaiting Chad's Approve line. Manual screen-reader check
   deferred by Chad (open). Live check after release: `python3 tools/verify_served.py --base <site URL>`.
   Rebuild/check: `python3 tools/build_petrol_module.py --inputs <research root> [--check]`.
**Not started:** Cloudflare Worker, data files, any market feed.
