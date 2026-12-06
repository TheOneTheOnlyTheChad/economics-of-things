#!/usr/bin/env python3
"""Site tidy-up 01 browser and link checks (Claude, 6 Dec 2026).

  python3 check_tidyup_01.py <base_url> <axe.min.js> <out.json> <shots_dir>

Needs a local static server on the candidate tree. For each page at 1280 and 390 px:
nav labels/targets/aria-current, horizontal overflow, screenshot of changed pages.
axe-core on every page checked. Internal links (href without scheme) on the changed
pages resolve to an existing file and, for #fragments, to an element id.
"""
import json, os, sys, urllib.parse
from playwright.sync_api import sync_playwright

BASE, AXE, OUT, SHOTS = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3], sys.argv[4]
CHANGED = ["index.html", "sources.html", "petrol.html", "provenance.html"]
UNCHANGED_SAMPLE = ["fuel/index.html", "fuel/provenance.html", "fuel/t/ZA-petrol95.html"]
EXPECT_NAV = ["Home", "Petrol", "Fuel", "Sources"]
CURRENT = {"index.html": "Home", "sources.html": "Sources", "petrol.html": "Petrol", "provenance.html": None,
           "fuel/index.html": "Fuel", "fuel/provenance.html": "Fuel", "fuel/t/ZA-petrol95.html": "Fuel"}
axe_src = open(AXE, encoding="utf-8").read()
os.makedirs(SHOTS, exist_ok=True)
res = {"base": BASE, "pages": {}, "links": {}, "fail": []}

with sync_playwright() as p:
    br = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    for w, h in ((1280, 900), (390, 844)):
        ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        for path in CHANGED + UNCHANGED_SAMPLE:
            pg.goto(f"{BASE}/{path}", wait_until="networkidle")
            nav = pg.eval_on_selector_all("header nav a", "els=>els.map(a=>({t:a.textContent.trim(),h:a.href,c:a.getAttribute('aria-current')}))")
            labels = [n["t"] for n in nav]
            cur = [n["t"] for n in nav if n["c"] == "page"]
            targets = [urllib.parse.urlparse(n["h"]).path.split("/economics-of-things/")[-1].lstrip("/") for n in nav]
            overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            r = {"nav": labels, "nav_targets": targets, "aria_current": cur, "h_overflow_px": overflow}
            if labels != EXPECT_NAV: res["fail"].append(f"{path}@{w}: nav {labels}")
            if targets != ["index.html", "petrol.html", "fuel/index.html", "sources.html"]: res["fail"].append(f"{path}@{w}: targets {targets}")
            want = CURRENT[path]
            if cur != ([want] if want else []): res["fail"].append(f"{path}@{w}: aria-current {cur}")
            if overflow > 0: res["fail"].append(f"{path}@{w}: horizontal overflow {overflow}px")
            if w == 1280:
                pg.add_script_tag(content=axe_src)
                ax = pg.evaluate("async()=>{const r=await axe.run(document,{resultTypes:['violations']});return r.violations.map(v=>({id:v.id,impact:v.impact,n:v.nodes.length}))}")
                r["axe_violations"] = ax
                if ax: res["fail"].append(f"{path}: axe {ax}")
            if path in CHANGED:
                shot = os.path.join(SHOTS, f"{path.replace('/', '_').replace('.html', '')}-{w}.png")
                pg.screenshot(path=shot, full_page=(path in ("index.html", "sources.html")))
                r["screenshot"] = os.path.basename(shot)
            res["pages"].setdefault(path, {})[str(w)] = r
        ctx.close()
    # internal link + anchor resolution on changed pages
    ctx = br.new_context(); pg = ctx.new_page()
    for path in CHANGED:
        pg.goto(f"{BASE}/{path}", wait_until="domcontentloaded")
        hrefs = pg.eval_on_selector_all("a[href]", "els=>els.map(a=>a.getAttribute('href'))")
        internal = sorted(set(hh for hh in hrefs if not urllib.parse.urlparse(hh).scheme))
        out = []
        for hh in internal:
            url = urllib.parse.urljoin(f"{BASE}/{path}", hh)
            u = urllib.parse.urlparse(url)
            q = ctx.new_page(); resp = q.goto(url.split("#")[0], wait_until="domcontentloaded")
            ok = resp is not None and resp.status == 200
            frag_ok = True
            if u.fragment:
                frag_ok = q.evaluate("id=>!!document.getElementById(id)", u.fragment)
            q.close()
            out.append({"href": hh, "status": resp.status if resp else None, "fragment_ok": frag_ok})
            if not (ok and frag_ok): res["fail"].append(f"{path}: link {hh} status={resp.status if resp else None} frag={frag_ok}")
        external = sorted(set(hh for hh in hrefs if urllib.parse.urlparse(hh).scheme))
        res["links"][path] = {"internal": out, "external_count_not_fetched": len(external)}
    br.close()

res["result"] = "PASS" if not res["fail"] else "FAIL"
json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False)
print(res["result"], len(res["fail"]), "failures"); [print(" ", f) for f in res["fail"]]
