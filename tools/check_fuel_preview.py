#!/usr/bin/env python3
"""Browser checks for the fuel slice-1 preview (Claude). Not part of the build.

python3 tools/check_fuel_preview.py BASE_URL AXE_JS OUT_JSON [SCREENSHOT_DIR]

With Playwright + Chromium: for the base page, the event index, one event
quarter and four table pages, with JavaScript off and on: axe-core (WCAG 2 A/AA,
2.1 AA, best practice), horizontal overflow at 1280/640/390 px, console errors,
script count with JS off. Then the explorer: every view and the URL-state round
trip, console errors, the readout text, and the requests made on first activation.
"""
import json, sys
from playwright.sync_api import sync_playwright

BASE, AXE, OUT = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
SHOTS = sys.argv[4] if len(sys.argv) > 4 else None
PAGES = ["fuel/index.html", "fuel/events.html", "fuel/events-2026q2.html", "fuel/t/ZA-petrol95.html", "fuel/t/NZ-diesel.html",
         "fuel/t/UK-ULSP.html", "fuel/t/EU-HU-petrol.html", "fuel/t/JP-diesel.html", "fuel/t/WB-brent.html", "fuel/t/ZA-diesel0005.html"]
axe_src = open(AXE).read()
res = {"pages": {}, "explorer": {}}


def axe(page):
    page.add_script_tag(content=axe_src)
    r = page.evaluate("""async () => { const r = await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21aa','best-practice']}});
        return r.violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, target: v.nodes.slice(0,3).map(n => n.target.join(' '))})); }""")
    return r


with sync_playwright() as p:
    br = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    for js in (False, True):
        ctx = br.new_context(java_script_enabled=js)
        for path in PAGES:
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            entry = {}
            for w in (1280, 640, 390):
                pg.set_viewport_size({"width": w, "height": 900})
                pg.goto(f"{BASE}/{path}", wait_until="networkidle")
                sw = pg.evaluate("document.documentElement.scrollWidth")
                entry[f"overflow_{w}"] = sw > w
                if SHOTS and not js and path in ("fuel/index.html", "fuel/t/ZA-petrol95.html") and w in (1280, 390):
                    pg.screenshot(path=f"{SHOTS}/{path.replace('/', '_')}-{w}-nojs.png", full_page=True)
            if js:
                pg.set_viewport_size({"width": 1280, "height": 900})
                pg.goto(f"{BASE}/{path}", wait_until="networkidle")
                entry["axe"] = axe(pg)
            else:
                entry["scripts_executed"] = "disabled"
            entry["console_errors"] = errs
            res["pages"].setdefault(path, {})["js" if js else "nojs"] = entry
            pg.close()
        ctx.close()
    # explorer
    ctx = br.new_context()
    pg = ctx.new_page()
    errs, reqs = [], []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("requestfinished", lambda r: reqs.append(r.url))
    pg.set_viewport_size({"width": 1280, "height": 900})
    pg.goto(f"{BASE}/fuel/index.html", wait_until="networkidle")
    before = list(reqs)
    pg.click("#ex-open")
    pg.wait_for_function("document.getElementById('ro') && document.getElementById('ro').textContent.indexOf('Week of') === 0", timeout=15000)
    pg.wait_for_load_state("networkidle")
    res["explorer"]["first_activation_requests"] = [u.replace(BASE, "") for u in reqs[len(before):]]
    res["explorer"]["default_readout"] = pg.inner_text("#ro")[:1500]
    res["explorer"]["default_url"] = pg.url.replace(BASE, "")
    if SHOTS:
        pg.screenshot(path=f"{SHOTS}/explorer-V2-default-1280.png", full_page=True)
    views = {}
    for v in ("V5", "V3", "V4", "V1", "V6", "SD", "V2"):
        pg.click(f"button[data-v={v}]")
        pg.wait_for_timeout(600)
        pg.wait_for_load_state("networkidle")
        views[v] = {"readout": pg.inner_text("#ro")[:600], "svg_count": pg.locator("#ex svg.chart").count(), "url": pg.url.replace(BASE, "")}
        if SHOTS:
            pg.screenshot(path=f"{SHOTS}/explorer-{v}-1280.png", full_page=True)
    res["explorer"]["views"] = views
    res["explorer"]["axe_with_explorer_open"] = axe(pg)
    # URL state round trip: diesel, week 6 Apr 2026, places DE,JP,ZA
    pg2 = ctx.new_page()
    pg2.goto(f"{BASE}/fuel/index.html?v=V2&f=diesel&w=2026-04-06&p=DE,JP,UK&vin=FUEL-2026-12-04-A#explorer", wait_until="networkidle")
    pg2.wait_for_function("document.getElementById('ro') && document.getElementById('ro').textContent.indexOf('Week of') === 0", timeout=15000)
    res["explorer"]["url_state_readout"] = pg2.inner_text("#ro")[:1200]
    # failure: missing data file
    pg3 = ctx.new_page()
    pg3.route("**/data/prices-petrol.json", lambda r: r.fulfill(status=404, body="no"))
    pg3.goto(f"{BASE}/fuel/index.html?v=V2", wait_until="networkidle")
    pg3.wait_for_timeout(1500)
    res["explorer"]["missing_file_readout"] = pg3.inner_text("#ro")[:400]
    # failure: incompatible vintage
    pg4 = ctx.new_page()
    pg4.route("**/data/meta.json", lambda r: r.fulfill(status=200, content_type="application/json", body='{"vintage":"OTHER"}'))
    pg4.goto(f"{BASE}/fuel/index.html?v=V2", wait_until="networkidle")
    pg4.wait_for_timeout(1500)
    res["explorer"]["incompatible_version_readout"] = pg4.inner_text("#ro")[:400]
    res["explorer"]["console_errors"] = [e for e in errs]
    # keyboard: tab stops on the base page with JS off
    ctx2 = br.new_context(java_script_enabled=False)
    pk = ctx2.new_page()
    pk.goto(f"{BASE}/fuel/index.html")
    stops, seen = 0, set()
    for _ in range(400):
        pk.keyboard.press("Tab")
        info = pk.evaluate("(() => {const e=document.activeElement; if(!e||e===document.body) return null; const s=getComputedStyle(e); if(!e.dataset.k){window.__k=(window.__k||0)+1;e.dataset.k=window.__k;} return [e.tagName+'#'+e.dataset.k+'|'+(e.getAttribute('href')||e.id||''), s.outlineStyle!=='none' && s.outlineWidth!=='0px'];})()")
        if not info or info[0] in seen:
            break
        seen.add(info[0])
        stops += 1
        if not info[1]:
            res.setdefault("focus_without_outline", []).append(info[0])
    res["keyboard_tab_stops_base_page_nojs"] = stops
    # overflow on every static page, JS off
    import glob, os
    ov = []
    for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fuel", "**", "*.html"), recursive=True)):
        rel = f.split("/site/")[-1] if "/site/" in f else os.path.relpath(f)
        for w in (1280, 390):
            pk.set_viewport_size({"width": w, "height": 900})
            pk.goto(f"{BASE}/{rel}")
            if pk.evaluate("document.documentElement.scrollWidth") > w:
                ov.append(f"{rel}@{w}")
    res["all_static_pages_overflow"] = ov
    res["all_static_pages_checked"] = len(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fuel", "**", "*.html"), recursive=True))
    br.close()
json.dump(res, open(OUT, "w"), indent=1)
summ = {"axe_violations": sum(len(v["js"]["axe"]) for v in res["pages"].values()) + len(res["explorer"]["axe_with_explorer_open"]),
        "overflow": [k for k, v in res["pages"].items() for m in ("js", "nojs") for w in (1280, 640, 390) if v[m][f"overflow_{w}"]],
        "console_errors_excluding_blocked_fonts": [e for e in [e for v in res["pages"].values() for m in ("js", "nojs") for e in v[m]["console_errors"]] + res["explorer"]["console_errors"] if "fonts.googleapis" not in e and "ERR_FAILED" not in e],
        "static_overflow": res.get("all_static_pages_overflow"), "static_pages_checked": res.get("all_static_pages_checked"), "tab_stops": res.get("keyboard_tab_stops_base_page_nojs"), "focus_without_outline": res.get("focus_without_outline"),
        "views": {k: v["svg_count"] for k, v in res["explorer"]["views"].items()}}
print(json.dumps(summ, indent=1))
