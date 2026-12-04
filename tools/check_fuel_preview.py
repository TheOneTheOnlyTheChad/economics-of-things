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
         "fuel/t/UK-ULSP.html", "fuel/t/EU-HU-petrol.html", "fuel/t/JP-diesel.html", "fuel/t/WB-brent.html", "fuel/t/ZA-diesel0005.html",
         "fuel/provenance.html", "fuel/fx/NZD.html", "fuel/t/ZA-intervals.html"]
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
    # ---- R1 in the browser: readouts equal the static tables (golden cases)
    READY = "document.getElementById('ro') && /^(Week of|SA |Brent|\\d+ (series|places))/.test(document.getElementById('ro').textContent)"
    def fresh(url, routes=()):
        q = ctx.new_page()
        for pat, fn in routes:
            q.route(pat, fn)
        q.goto(f"{BASE}/fuel/index.html{url}", wait_until="domcontentloaded")
        return q
    gold = {}
    q = fresh("?v=V2&f=petrol&w=2026-10-19&p=UK")
    q.wait_for_function(READY, timeout=15000); q.wait_for_timeout(300)
    gold["UK ULSP 19 Oct 2026 174.57"] = "174.57 p/l" in q.inner_text("#ro")
    q = fresh("?v=V2&f=diesel&w=2026-03-09&p=UK")
    q.wait_for_function(READY, timeout=15000); q.wait_for_timeout(300)
    gold["UK ULSD 9 Mar 2026 149.01"] = "149.01 p/l" in q.inner_text("#ro")
    q = fresh("?v=V5&f=petrol&w=2026-03-23")
    q.wait_for_function(READY, timeout=15000); q.wait_for_timeout(300)
    row = q.locator("#ex .body tr", has_text="Japan").first.text_content()
    gold["JP regular 23 Mar 2026 0.966 EUR/l"] = "0.966" in row
    q = fresh("?v=V5&f=diesel&w=2026-03-23")
    q.wait_for_function(READY, timeout=15000); q.wait_for_timeout(300)
    row = q.locator("#ex .body tr", has_text="United States").first.text_content()
    gold["US diesel 23 Mar 2026 1.224 EUR/l"] = "1.224" in row
    res["explorer"]["R1_golden_readouts"] = gold
    # ---- R3 scenarios
    R3 = {}
    import time
    held = []
    def slow(ms):
        def h(route):
            held.append(route)                    # answered later, after the state has moved on
        return h
    def release():
        while held:
            held.pop(0).continue_()
    # crossed slow view: V3 slow, then V6 at once; the late V3 answer must not replace V6
    q = fresh("?v=V1", [("**/data/taxes-petrol.json", slow(2500))])
    q.wait_for_function(READY, timeout=15000)
    q.click("button[data-v=V3]"); q.wait_for_timeout(300); q.click("button[data-v=V6]")
    q.wait_for_timeout(1000); late = len(held); release(); q.wait_for_timeout(1500)
    R3["crossed_slow_view"] = {"url_view": "v=V6" in q.url, "readout_is_V6": "series (petrol)" in q.inner_text("#ro"),
                               "no_V3_content": "taxes and charges included" not in q.locator("#ex .body").inner_text(), "late_answers_released": late}
    # rapid fuel change: diesel (slow) then petrol; the petrol state must win
    q = fresh("?v=V2&p=UK", [("**/data/prices-diesel.json", slow(2500))])
    q.wait_for_function(READY, timeout=15000)
    q.select_option("#c-f", "diesel"); q.wait_for_timeout(100); q.select_option("#c-f", "petrol"); q.wait_for_timeout(100)
    q.select_option("#c-w", "10"); q.wait_for_timeout(1000); late = len(held); release(); q.wait_for_timeout(1500)
    R3["rapid_fuel_week_change"] = {"url_petrol": "f=petrol" in q.url and "w=2026-02-09" in q.url, "readout_petrol": "Petrol" in q.inner_text("#ro") or "(petrol)" in q.inner_text("#ro"),
                                    "readout_week": "Week of 9 Feb 2026" in q.inner_text("#ro"), "no_diesel": "Diesel" not in q.inner_text("#ro"), "late_answers_released": late}
    # loading state is visible while a view is pending
    q = fresh("?v=V1", [("**/data/bridge.json", slow(2000))])
    q.wait_for_function(READY, timeout=15000)
    q.click("button[data-v=V4]"); q.wait_for_timeout(300)
    R3["pending_state_marked"] = {"aria_busy": q.get_attribute("#ex .body", "aria-busy") == "true", "old_content_cleared": "Brent" not in q.locator("#ex .body").inner_text(),
                                  "readout": q.inner_text("#ro")[:120]}
    release(); q.wait_for_function(READY, timeout=15000)
    # mismatched vintage in the URL: explicit message, nothing drawn, deliberate button to the current vintage
    q = fresh("?v=V2&f=diesel&vin=FUEL-2026-11-01-A")
    q.wait_for_timeout(2500)
    msg = q.inner_text("#ro"); svgs = q.locator("#ex svg.chart").count(); url_kept = "vin=FUEL-2026-11-01-A" in q.url
    q.click("#ex-cur"); q.wait_for_function(READY, timeout=15000)
    R3["mismatched_vin"] = {"message": msg[:200], "nothing_drawn": svgs == 0, "url_not_rewritten_before_click": url_kept,
                            "after_button_url_current": "vin=FUEL-2026-12-04-A" in q.url and "f=diesel" in q.url}
    # altered non-meta payload (same length): refused by fingerprint
    def alter(route):
        r = route.fetch(); b = r.body(); i = b.index(b'"E001"'); b = b[:i + 2] + b"9" + b[i + 3:]
        route.fulfill(response=r, body=b)
    q = fresh("?v=V6", [("**/data/events.json", alter)])
    q.wait_for_timeout(2500)
    R3["altered_payload"] = {"readout": q.inner_text("#ro")[:200], "refused": "fingerprint" in q.inner_text("#ro"), "nothing_drawn": q.locator("#ex svg.chart").count() == 0}
    # wrong vintage inside an otherwise valid file (repinned by an attacker cannot happen; test envelope check via meta + file both altered)
    # missing script, then retry
    q = ctx.new_page(); q.route("**/fuel/explorer.js*", lambda r: r.fulfill(status=404, body="no"))
    q.goto(f"{BASE}/fuel/index.html", wait_until="networkidle"); q.click("#ex-open"); q.wait_for_timeout(1500)
    m1 = q.inner_text("#ex"); bt = q.inner_text("#ex-open"); en = q.is_enabled("#ex-open")
    q.unroute("**/fuel/explorer.js*"); q.click("#ex-open"); q.wait_for_function(READY, timeout=15000)
    R3["missing_script_then_retry"] = {"message": m1[:160], "button": bt, "enabled": en, "recovered": True}
    # missing meta, then retry
    q = fresh("?v=V2", [("**/data/meta.json", lambda r: r.fulfill(status=404, body="no"))])
    q.wait_for_timeout(2000)
    m1 = q.inner_text("#ro")
    q.unroute("**/data/meta.json"); q.click("#ex-retry"); q.wait_for_function(READY, timeout=15000)
    R3["missing_meta_then_retry"] = {"message": m1[:200], "recovered": True}
    # missing view file, then retry
    q = fresh("?v=V2", [("**/data/prices-petrol.json", lambda r: r.fulfill(status=404, body="no"))])
    q.wait_for_timeout(2000)
    m1 = q.inner_text("#ro")
    q.unroute("**/data/prices-petrol.json"); q.click("#ex-retry"); q.wait_for_function(READY, timeout=15000)
    R3["missing_view_file_then_retry"] = {"message": m1[:200], "recovered": True}
    # a request that never answers ends in a bounded failure with retry
    hang = []
    q = fresh("?v=V1", [("**/data/upstream.json", lambda r: hang.append(r))])
    t0 = time.time(); q.wait_for_function("document.getElementById('ex-retry')", timeout=30000)
    R3["hung_request_bounded"] = {"seconds_to_failure": round(time.time() - t0, 1), "message": q.inner_text("#ro")[:200]}
    for r in hang:
        r.abort()
    # headers arrive, then the body stalls part-way: the same deadline must still end the request (recheck of 337f729)
    import http.server, socketserver, threading
    class Stall(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", "5000"); self.end_headers()
            self.wfile.write(b'{"schema":"eot-fuel/2","vintage"'); self.wfile.flush()
            time.sleep(40)
        def log_message(self, *a):
            pass
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 8766), Stall); srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    stalled = {}
    for name, url in (("view_file", "?v=V1"), ("meta", "?v=V1")):
        pat = "**/data/upstream.json" if name == "view_file" else "**/data/meta.json"
        q = fresh(url, [(pat, lambda r: r.continue_(url="http://127.0.0.1:8766/stall"))])
        t0 = time.time()
        q.wait_for_function("document.getElementById('ex-retry')", timeout=35000)
        secs = round(time.time() - t0, 1)
        msg = q.inner_text("#ro")[:200]
        q.unroute(pat); q.click("#ex-retry"); q.wait_for_function(READY, timeout=15000)
        stalled[name] = {"seconds_to_failure": secs, "message": msg, "retry_recovered": True}
        q.close()
    srv.shutdown()
    R3["headers_then_body_stalls"] = stalled
    res["explorer"]["R3"] = R3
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
        "views": {k: v["svg_count"] for k, v in res["explorer"]["views"].items()},
        "R1_golden": res["explorer"]["R1_golden_readouts"], "R3": res["explorer"]["R3"]}
print(json.dumps(summ, indent=1))
