#!/usr/bin/env python3
"""Browser acceptance for the rand explorer (spec 02 s3, s6-s8, s10; GPT review of a81de79, C1-C2).

  python3 tools/test_rand_browser.py --site <served site root, e.g. a git archive of the candidate head>

Serves the given directory on 127.0.0.1, drives headless Chromium with Playwright, and asserts behaviour on the page itself:
point inspector (pointer, touch and keyboard), playback, real-mode CPI strip, D1 durations as rendered, flag roles (window, base-month
input, crossed break), gaps, 95-before-2006 handling, network, layout and reduced motion. Expected values are computed here in Python
from the served data/*.json, independently of explorer.js. Exits non-zero on any FAIL. Needs: pip install playwright; playwright
install chromium. Google Fonts requests are blocked and counted, not loaded.
"""
import argparse, asyncio, functools, http.server, json, os, re, sys, threading

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok)))
    print('%s  %s%s' % ('PASS' if ok else 'FAIL', name, ('  [' + str(detail)[:160] + ']') if detail else ''))


def mlabel(m):
    return ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][int(m[5:]) - 1] + ' ' + m[:4]


def d1(pts):
    """Independent D1: running peak (earliest), deepest decline (earliest), recovery strictly after the trough; durations in months."""
    best, pk = None, 0
    for i, (_, x) in enumerate(pts):
        if x > pts[pk][1]:
            pk = i
        d = x / pts[pk][1] - 1
        if best is None or d < best[0]:
            best = (d, i, pk)
    if best[0] == 0:
        return None
    rec = next((r for r in range(best[1] + 1, len(pts)) if pts[r][1] >= pts[best[2]][1]), None)
    return {'pct': best[0] * 100, 'peak': pts[best[2]][0], 'trough': pts[best[1]][0], 'rec': pts[rec][0] if rec is not None else None,
            'pt': best[1] - best[2], 'tr': None if rec is None else rec - best[1], 'pr': None if rec is None else rec - best[2]}


def serve(root):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(Quiet, directory=root)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


async def run(site):
    from playwright.async_api import async_playwright
    S = {r['month']: r for r in json.load(open(os.path.join(site, 'rand/data/series.json')))['months']}
    srv = serve(site)
    B = 'http://127.0.0.1:%d/rand/' % srv.server_address[1]
    async with async_playwright() as p:
        br = await p.chromium.launch()
        ctx = await br.new_context(viewport={'width': 1100, 'height': 900}, has_touch=True)
        pg = await ctx.new_page()
        errs, ext, fonts = [], [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'fonts.g' not in m.text and 'ERR_FAILED' not in m.text else None)

        def req(r):
            if r.url.startswith('http://127.0.0.1'):
                return
            (fonts if 'fonts.googleapis.com' in r.url or 'fonts.gstatic.com' in r.url else ext).append(r.url)
        pg.on('request', req)
        await pg.route(re.compile(r'https://fonts\.(googleapis|gstatic)\.com/.*'), lambda r: r.abort())

        async def opened(q=''):
            await pg.goto(B + 'index.html' + q)
            if not q:
                await pg.click('#ex-open')
            await pg.wait_for_selector('#ex-svg', timeout=15000)

        # 1. load, no-JS fallback present, explorer opens on click; requests
        await pg.goto(B + 'index.html')
        check('no-JS summary and tables present before the script loads', await pg.locator('#summary table').count() == 1 and await pg.locator('a[href="t/p93.csv"]').count() == 1)
        await pg.click('#ex-open'); await pg.wait_for_selector('#ex-svg', timeout=15000)
        check('explorer opens on click and draws the chart', await pg.locator('#ex-svg path.ln').count() >= 1)

        # 2. point inspector by pointer click: default view, click near the right end
        await pg.locator('#ex-svg').scroll_into_view_if_needed(); box = await pg.locator('#ex-svg').bounding_box()
        await pg.mouse.click(box['x'] + box['width'] - 12, box['y'] + box['height'] / 2)
        await pg.wait_for_selector('#ex-insp:not([hidden])')
        cur = await pg.evaluate('EOT_RAND.cursor()')
        txt = await pg.inner_text('#ex-insp')
        check('pointer click opens the inspector for the clicked month', ('sources for ' + mlabel(cur)).lower() in txt.lower(), cur)
        st = S[cur]
        need = [st['p93']['locator'], st['cpi']['locator'], st['usdzar']['locator'], st['gold']['locator'], 'dmpr-', 'statssa-cpihistory', 'ecb-hist', 'wb-cmo-2026-12']
        check('inspector resolves every input of every line: locators and source ids for petrol, CPI, FX and gold', all(n in txt for n in need), [n for n in need if n not in txt])
        shas = await pg.eval_on_selector_all('#ex-insp code', 'es => es.map(e => e.textContent)')
        src = {x['id']: x for x in json.load(open(os.path.join(site, 'rand/data/sources.json')))['sources']}
        check('inspector shows the SHA-256 of each source it cites', {src['ecb-hist']['sha256'], src['wb-cmo-2026-12']['sha256'], src['statssa-cpihistory']['sha256']} <= set(shas))
        hrefs = await pg.eval_on_selector_all('#ex-insp a', 'es => es.map(e => e.getAttribute("href"))')
        check('inspector links to provenance anchors and publisher copies', 'provenance.html#ecb-hist' in hrefs and src['ecb-hist']['url'] in hrefs)
        check('indexed value resolves its index-start inputs too', '(index start)' in txt and mlabel('1999-01') in txt)
        check('inspector states published / correction / used and the evidence category', 'no correction; used = published' in txt and 'Evidence: published' in txt and 'Evidence: our calculation' in txt)

        # 3. 2013-05 correction and real mode: inspector lists deflator inputs and the correction
        await opened('?view=single&mode=real&grade=p93&start=2010-01&base=2026-10&show=petrol&at=2013-05')
        await pg.focus('#ex-svg'); await pg.keyboard.press('Enter')
        await pg.wait_for_selector('#ex-insp:not([hidden])')
        txt = await pg.inner_text('#ex-insp')
        focused = await pg.evaluate('document.activeElement && document.activeElement.id')
        check('keyboard Enter on the chart opens the inspector and moves focus to it', focused == 'ex-insp' and 'sources for may 2013' in txt.lower(), focused)
        check('inspector shows the confirmed correction (1124 published, 1224 used, F4)', 'Published 1124.00 c/l' in txt and 'confirmed correction 1224.00 (F4); used 1224.00' in txt and 'F4' in txt)
        check('real value resolves both deflator inputs (CPI this month and CPI base month)', '(deflator, this month)' in txt and '(deflator, base month)' in txt and 'Oct 2026' in txt)
        exp = 1224.0 * float(S['2026-10']['cpi']['published']) / float(S['2013-05']['cpi']['published'])
        check('inspector value equals 1224 x CPI(Oct 2026)/CPI(May 2013), 2 dp', ('Value %s c/l' % '{:,.2f}'.format(exp)) in txt, '%.2f' % exp)
        # Escape from inside the panel (focus is on #ex-insp, not the chart): panel closes and focus returns to the chart
        await pg.keyboard.press('Escape')
        check('Escape inside the inspector closes it and returns focus to the chart', await pg.evaluate('document.getElementById("ex-insp").hidden') and await pg.evaluate('document.activeElement && document.activeElement.id') == 'ex-svg')

        # 3b. correction evidence: the inspector cites the source that establishes each corrected amount (F4, F5, F6)
        src_all = {x['id']: x for x in json.load(open(os.path.join(site, 'rand/data/sources.json')))['sources']}
        flg = {f['id']: f for f in json.load(open(os.path.join(site, 'rand/data/flags.json')))['flags']}

        async def corr_case(label, q, fid):
            await opened(q)
            await pg.click('#ex-insp-open'); await pg.wait_for_selector('#ex-insp:not([hidden])')
            t = await pg.inner_text('#ex-insp')
            hs = await pg.eval_on_selector_all('#ex-insp .corr-ev[data-flag="%s"] a' % fid, 'es => es.map(e => e.getAttribute("href"))')
            cs = await pg.eval_on_selector_all('#ex-insp .corr-ev[data-flag="%s"] code' % fid, 'es => es.map(e => e.textContent)')
            ev = [x for x in flg[fid]['evidence'] if x in flg[fid].get('evidence_locators', {})]
            ok = bool(ev) and all(('provenance.html#' + x) in hs and src_all[x]['url'] in hs and src_all[x]['sha256'] in cs and flg[fid]['evidence_locators'][x] in t for x in ev)
            check('%s: inspector cites the correcting source %s (provenance link, publisher link, SHA-256, locator)' % (label, ','.join(ev)), ok and ('Correction evidence (%s)' % fid) in t, (hs, cs[:1]))
            await pg.keyboard.press('Escape')
        await corr_case('F4 May 2013 p93', '?view=single&mode=nominal&grade=p93&start=2010-01&show=petrol&at=2013-05', 'F4')
        await corr_case('F5 Jan 2011 p95', '?view=single&mode=nominal&grade=p95&start=2010-01&show=petrol&at=2011-01', 'F5')
        await corr_case('F6 Apr 2007 p95', '?view=single&mode=nominal&grade=p95&start=2006-01&show=petrol&at=2007-04', 'F6')
        await corr_case('corrected index-start input (start May 2013)', '?view=compare&mode=nominal&grade=p93&start=2013-05&show=petrol&at=2015-01', 'F4')
        await opened('?view=compare&mode=nominal&grade=p93&start=2013-05&show=petrol&at=2015-01')
        await pg.click('#ex-insp-open'); await pg.wait_for_selector('#ex-insp:not([hidden])')
        lis = await pg.eval_on_selector_all('#ex-insp li', 'es => es.map(e => e.textContent)')
        check('index-start row (May 2013) carries the F4 correction evidence; the Jan 2015 row carries none', any('May 2013 (index start)' in x and 'Correction evidence (F4)' in x for x in lis) and not any('Jan 2015 (this month)' in x and 'Correction evidence' in x for x in lis))
        await pg.keyboard.press('Escape')
        # Escape after a pointer click (focus moved into the panel by the click)
        await opened('?view=compare&mode=nominal&start=2005-01&show=goldzar')
        await pg.locator('#ex-svg').scroll_into_view_if_needed(); bx = await pg.locator('#ex-svg').bounding_box()
        await pg.mouse.click(bx['x'] + bx['width'] / 3, bx['y'] + bx['height'] / 2); await pg.wait_for_selector('#ex-insp:not([hidden])')
        await pg.keyboard.press('Escape')
        check('Escape after a pointer-opened inspector closes it and returns focus to the chart', await pg.evaluate('document.getElementById("ex-insp").hidden') and await pg.evaluate('document.activeElement.id') == 'ex-svg')
        await corr_case('ratio using a corrected month (litres of 93, May 2013)', '?view=litres&grade=p93&start=2010-01&at=2013-05', 'F4')

        # 4. keyboard cursor movement
        await opened('?view=single&mode=real&grade=p93&start=2010-01&base=2026-10&show=petrol&at=2013-05')
        await pg.focus('#ex-svg')
        for _ in range(3):
            await pg.keyboard.press('ArrowLeft')
        c2 = await pg.evaluate('EOT_RAND.cursor()')
        check('arrow keys move the cursor one month each (May 2013 -> Feb 2013)', c2 == '2013-02', c2)
        await pg.keyboard.press('End')
        check('End moves the cursor to the window end and focus stays on the chart', await pg.evaluate('EOT_RAND.cursor()') == '2026-10' and await pg.evaluate('document.activeElement.id') == 'ex-svg')

        # 5. touch tap opens the inspector
        await opened('?view=compare&mode=nominal&start=2005-01&show=goldzar')
        await pg.locator('#ex-svg').scroll_into_view_if_needed(); box = await pg.locator('#ex-svg').bounding_box()
        await pg.touchscreen.tap(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
        await pg.wait_for_selector('#ex-insp:not([hidden])', timeout=5000)
        check('touch tap opens the inspector', 'sources for' in (await pg.inner_text('#ex-insp')).lower())

        # 6. playback: play advances the cursor, pause stops it, step buttons move one month
        await opened('?view=compare&start=2020-01&show=goldzar&at=2020-01')
        await pg.click('#ex-play'); await pg.wait_for_timeout(1300)
        a = await pg.evaluate('EOT_RAND.cursor()')
        await pg.click('#ex-play'); await pg.wait_for_timeout(600)
        b = await pg.evaluate('EOT_RAND.cursor()'); await pg.wait_for_timeout(600)
        c = await pg.evaluate('EOT_RAND.cursor()')
        check('Play advances the cursor; Pause stops it', a > '2020-02' and b == c and await pg.get_attribute('#ex-play', 'aria-pressed') == 'false', (a, b, c))
        await pg.click('#ex-back'); c3 = await pg.evaluate('EOT_RAND.cursor()')
        await pg.click('#ex-fwd'); c4 = await pg.evaluate('EOT_RAND.cursor()')
        check('step buttons move one month back and forward', c3 < c and c4 == c, (c3, c4, c))
        await pg.select_option('#ex-cur', '2022-03')
        check('cursor month select moves the cursor', await pg.evaluate('EOT_RAND.cursor()') == '2022-03')

        # 7. D1 durations as rendered: gold in rand, nominal, single series, 1999-01 to 2026-10
        await opened('?view=single&mode=nominal&start=1999-01&show=goldzar&at=2026-10')
        months = [m for m in sorted(S) if '1999-01' <= m <= '2026-10']
        pts = [(m, float(S[m]['gold']['usd']) * float(S[m]['usdzar']['mean'])) for m in months]
        dd = d1(pts)
        row = await pg.inner_text('#ex-stats tbody tr:first-child')
        want = 'peak %s, trough %s). Peak to trough %d months; ' % (mlabel(dd['peak']), mlabel(dd['trough']), dd['pt'])
        want2 = ('trough to recovery %d months (%s); peak to recovery %d months.' % (dd['tr'], mlabel(dd['rec']), dd['pr'])) if dd['rec'] else 'not recovered'
        check('D1 rendered with all three durations, equal to an independent calculation', want in row and want2 in row, row[-200:])
        # unrecovered case rendered distinctly: cursor before the recovery month
        if dd['rec']:
            prev = months[months.index(dd['rec']) - 1]
            await pg.select_option('#ex-cur', prev)
            row = await pg.inner_text('#ex-stats tbody tr:first-child')
            check('unrecovered fall shows "not recovered as of <cursor>" for both recovery durations', ('trough to recovery: not recovered as of %s' % mlabel(prev)) in row and 'peak to recovery: not recovered' in row, row[-160:])
        # no-decline case: CPI single, nominal, a rising window
        await opened('?view=single&mode=nominal&start=2019-01&show=cpi&at=2019-06')
        row = await pg.inner_text('#ex-stats tbody tr:first-child')
        cp = [float(S[m]['cpi']['published']) for m in sorted(S) if '2019-01' <= m <= '2019-06']
        nodecl = all(cp[i] >= max(cp[:i + 1]) for i in range(len(cp)))
        check('"No decline from a running peak" shown when there is none (CPI Jan-Jun 2019)' if nodecl else 'decline case rendered (CPI Jan-Jun 2019)', ('No decline from a running peak' in row) == nodecl, row[-120:])

        # 8. flag roles: GPT's case real gold, start 2010-01, base 2009-01 carries F2 as a base-month input
        await opened('?view=single&mode=real&start=2010-01&base=2009-01&show=goldzar&at=2026-10')
        ft = await pg.inner_text('#ex-flags')
        check('real window 2010-> with base Jan 2009 carries F2 as a base-month input (C2)', re.search(r'F2 \(2009-01, definition break; base-month input \(Jan 2009\)\)', ft) is not None, ft[:200])
        await opened('?view=single&mode=real&start=2010-01&base=2008-06&show=goldzar&at=2026-10')
        ft = await pg.inner_text('#ex-flags')
        check('base before the break and window after it: F2 shown as crossed between base and window', 'F2 (2009-01, definition break; crossed between base Jun 2008 and the window)' in ft, ft[:200])
        await opened('?view=single&mode=nominal&start=2010-01&show=goldzar&at=2026-10')
        ft = await pg.inner_text('#ex-flags')
        check('nominal window 2010-> has no F2', 'F2' not in ft and 'F3' in ft, ft[:160])
        await opened('?view=litres&grade=p93&start=1999-01&at=2026-10')
        ft = await pg.inner_text('#ex-flags')
        check('litres ratio inherits F3 (gold) and F4 (petrol correction) and F1', all(('%s (' % f) in ft for f in ('F1', 'F3', 'F4')), ft[:200])
        await opened('?view=compare&mode=real&start=2005-01&show=petrol,goldzar&at=2012-01')
        ft = await pg.inner_text('#ex-flags')
        check('real comparison spanning Jan 2009 carries F2 (in window)', 'F2 (2009-01, definition break; in window)' in ft, ft[:200])

        # 9. gaps: a copy of series.json with June 2010 CPI unavailable (regression case; the retained data has no such gap)
        mod = json.load(open(os.path.join(site, 'rand/data/series.json')))
        for r in mod['months']:
            if r['month'] == '2010-06':
                r['cpi'] = {'published': None, 'status': 'not-yet-published'}
        body = json.dumps(mod)
        await pg.route(re.compile(r'.*/rand/data/series\.json.*'), lambda r: r.fulfill(status=200, content_type='application/json', body=body))
        await opened('?view=single&mode=real&start=2009-01&base=2026-10&show=goldzar&at=2012-01')
        row = await pg.inner_text('#ex-stats tbody tr:first-child')
        d = await pg.get_attribute('#ex-svg path.ln', 'd')
        check('a missing interior month suppresses window statistics with an explicit reason (C2)', 'Unavailable: cpi not-yet-published at Jun 2010' in row and 'not calculated across a missing month' in row, row[:160])
        check('the line breaks at the gap instead of bridging it', d.count('M') == 2, d.count('M'))
        await pg.select_option('#ex-cur', '2010-05')
        row = await pg.inner_text('#ex-stats tbody tr:first-child')
        check('statistics up to a cursor before the gap are still calculated', 'Largest fall' in row, row[:120])
        await pg.unroute(re.compile(r'.*/rand/data/series\.json.*'))

        # 10. 95 before 2006: unavailable message, explicit move, dates kept, no clamping
        await opened('?view=compare&mode=nominal&grade=p95&start=1999-01&show=petrol,goldzar')
        w = await pg.inner_text('#ex-warn')
        names = await pg.eval_on_selector_all('#ex-fig figcaption > span', 'es => es.map(e => e.textContent)')
        check('95 with a 1999 start: unavailable message, other lines keep Jan 1999, no petrol line drawn', 'Petrol 95 is unavailable before Jan 2006' in w and 'keep your start of Jan 1999' in w and not any('Petrol' in n for n in names) and any('(Jan 1999 = 100)' in n for n in names))
        await pg.click('#ex-move95')
        check('"Move start to Jan 2006" moves the start explicitly', (await pg.evaluate('EOT_RAND.state().start')) == '2006-01' and any('Petrol 95' in n for n in await pg.eval_on_selector_all('#ex-fig figcaption > span', 'es => es.map(e => e.textContent)')))

        # 11. real-mode CPI strip with index / year-on-year choice
        await opened('?view=compare&mode=real&start=2005-01&show=petrol,goldzar,cpi&at=2009-02')
        names = await pg.eval_on_selector_all('#ex-fig figcaption > span', 'es => es.map(e => e.textContent)')
        check('real mode: CPI is not a comparison line; the CPI strip is shown', await pg.locator('#ex-strip-svg').count() == 1 and not any(n.startswith('CPI') for n in names))
        r1 = await pg.inner_text('#ex-strip-read')
        check('strip index readout at the cursor equals B1', r1.startswith('Feb 2009: %s (index)' % S['2009-02']['cpi']['published']), r1[:60])
        await pg.check('input[name=strip][value=yoy]')
        r2 = await pg.inner_text('#ex-strip-read')
        yoy = (float(S['2009-02']['cpi']['published']) / float(S['2008-02']['cpi']['published']) - 1) * 100
        check('strip year-on-year readout equals B1(t)/B1(t-12) - 1 to 1 dp', r2.startswith('Feb 2009: %.1f%% year on year' % yoy) or r2.startswith('Feb 2009: %s%% year on year' % ('{:.1f}'.format(round(yoy + 1e-9, 1)))), r2[:60])
        await opened('?view=compare&mode=nominal&start=2005-01&show=petrol,cpi')
        check('nominal mode: no strip; CPI is a line', await pg.locator('#ex-strip-svg').count() == 0)

        # 12. gold per-segment rows across Jun 2025
        await opened('?view=single&mode=nominal&start=2020-01&show=goldzar&at=2026-10')
        st_ = await pg.inner_text('#ex-stats')
        check('gold window across Jun 2025 shows London PM and spot-average segment rows', 'London PM fixing segment (to May 2025)' in st_ and 'Spot-average segment (from Jun 2025)' in st_)

        # 13. layout, motion, network
        anim = await pg.evaluate('''() => [...document.querySelectorAll("#ex *")].some(e => { const s = getComputedStyle(e); return s.animationName !== "none" || parseFloat(s.transitionDuration) > 0; })''')
        check('no CSS animation or transition in the explorer (nothing to reduce)', not anim)
        await pg.set_viewport_size({'width': 390, 'height': 844})
        await opened('?view=compare&mode=real&start=2009-01&show=petrol,goldzar')
        bw = await pg.evaluate('document.getElementById("ex-svg").getBoundingClientRect().width')
        sw = await pg.evaluate('document.documentElement.scrollWidth')
        check('390 px: chart fits the viewport and the page does not scroll sideways', bw <= 390 and sw <= 390, (bw, sw))
        for u in ('../index.html', '../sources.html', 't/p93.html', 'provenance.html'):
            await pg.goto(B + u); await pg.wait_for_timeout(300)
            sw = await pg.evaluate('document.documentElement.scrollWidth')
            check('390 px: %s does not scroll sideways (five-link nav fits)' % u.replace('../', ''), sw <= 390, sw)
        check('no page errors', not errs, errs[:3])
        check('no requests outside the site except Google Fonts (blocked here, disclosed on the page)', not ext, ext[:3])
        await br.close()
    srv.shutdown()


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--site', required=True)
    o = a.parse_args()
    asyncio.run(run(os.path.abspath(o.site)))
    fails = [r for r in RESULTS if not r[1]]
    print('\n%d browser checks, %d PASS, %d FAIL' % (len(RESULTS), len(RESULTS) - len(fails), len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
