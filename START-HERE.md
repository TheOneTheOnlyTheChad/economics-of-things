# The Economics of Things — START HERE

Cold-start brief for a new thread. Read this, then `HANDOVER.md` (live state and next step),
then `STATUS.md` (newest first), then `REGISTER.md` if the task touches data.

## 1. What this is
The public website of Chad's project to "pull economics apart": investigate how economics actually
operates without predetermining the verdict. It starts from the petrol, inflation and currency case.
Later direction (recorded in the research backlog): historical and live market data (crypto, gold, forex,
equities and more) linked to an events/news timeline for exploring connections.

- Page: https://theonetheonlythechad.github.io/economics-of-things/ (GitHub Pages, `main`, repository root).
  **Pushing `main` publishes it.** Unreleased work lives on a branch until Chad approves.
- No Cloudflare Worker yet. Add one only when a feature needs live data, following Mother Earth's hub pattern.
- Research lives off-site: the shared Mac folder `~/Documents/ChatGPT/The Economics of Things/`
  (canonical) and its private backup repository `economics-of-things-archive`. Raw sources whose
  redistribution terms are unassessed never go in this public repository.

## 2. Standing rules
- **Roles:** Chad decides. Claude researches, builds, deploys and keeps the records. GPT reviews
  independently; GPT's verdicts and suggested wording are never Chad's approval.
- **Release gate (Chad, 4 Dec 2026):** the bare starter page was published without a gate. Every
  publish after that needs Chad's own "Approve: <commit>" line naming the exact commit.
- **Records-only commits (Chad, 4 Dec 2026):** changes to `STATUS.md`, `HANDOVER.md`, `START-HERE.md`,
  `REGISTER.md` and `README.md` alone go to `main` without an Approve line, and every one is logged in STATUS.
  Chad's words: "note the changes always so we dont ever lose track it doesnt need its own approve line".
  Anything that touches served page files, code, data or assets still needs his Approve line.
- **Feature cycle:** assess (docs only, ending in numbered decisions D1, D2 …) → GPT review →
  Chad decides → branch preview measured against agreed caps → release candidate with a
  served-files manifest and verifier → Chad's Approve line → merge `--no-ff`, no force-push,
  check live against the manifest → release record, STATUS, HANDOVER, mirror to the Mac.
- **Data honesty:** every dataset pinned by size and SHA-256, with source, version, licence,
  reporting period and limitations on the page and on Sources. Observations, official accounting
  splits, our calculations and models are labelled as what they are. Historical data is never shown as live.
- **No secrets and no personal contact data** in this repository. Keys live in a KEYS.md on the Mac.
- **Mother Earth is reference only.** Read it; never push to it, branch it or touch its Worker.
- **Times** in SAST from a real clock or a labelled commit time; never estimated.
- **Working with Chad:** "bro", bottom line first, short. Tell him before downloads and when you need
  him at the screen. Do the clicking yourself. Show the source and the reasoning.

## 3. Where things live
| What | Where |
|---|---|
| Site files | this repository, root |
| Research, sources, reviews | Mac `~/Documents/ChatGPT/The Economics of Things/` (canonical); private backup repo `economics-of-things-archive` |
| Research backlog | `GPT-PROJECT-BACKLOG.md` in the Mac folder (GPT maintains) |
| Claude's research handover | `CLAUDE-HANDOVER-2026-12-04.md` in the Mac folder |
