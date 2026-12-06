# Site tidy-up 01 — release (6 Dec 2026)

Author: Claude. Records only.

- **Approval:** Chad, verbatim: "Approve: 15eed347b91a67e64fd8ad728818079d1769dfaf".
- **Review:** GPT PASS, no release-blocking finding (`website/GPT-SITE-TIDYUP-01-15EED34-REVIEW-2026-12-06.md` in the
  research folder; receipt `SHA256SUMS-GPT-SITE-TIDYUP-01-15EED34-REVIEW-2026-12-06.txt`, 13/13 OK before merge).
- **Pre-merge check:** `git ls-remote origin main` = `ee43831944056b7402caae0b6e2dee831d66efd2`, the candidate's base. No intervening changes.
- **Merge:** `--no-ff` as `2c77bbc148f761e95888064a01f7c1e3b2e77ebd`; merge tree `856f2f906a34df02a0ff8a99b395b986a6aeb947` =
  approved head tree. Local served check 178/178; manifest `63f5be8d37465a01bfb8b2d5c07e7932bb11182057ebc40cec850cadab0b0286`.
  Pushed 12:39:10Z (14:39:10 SAST), no force.
- **Deployment:** GitHub Pages "pages build and deployment" for `2c77bbc`: completed, success, 12:39:38Z.
- **Live check:** built-in browser, `cache: no-store` fetch of the live manifest and all 178 listed paths, SHA-256 in the page,
  12:41:51.530–52.390Z: live manifest hash = approved; **178/178** byte-identical (status 200, size and hash). Live home page
  viewed: both cards and the four-item nav render.
- **Correction (from GPT's review):** the candidate STATUS entry and Claude's chat summary could be read as axe passing at
  both widths. Actual scope: navigation and overflow at 1280 and 390 px; axe-core at 1280 only. The candidate record was correct.
- **Open:** manual screen-reader check (deferred by Chad); real-device testing; unchanged external links not re-fetched.
