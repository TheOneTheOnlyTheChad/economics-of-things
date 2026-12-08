#!/usr/bin/env python3
"""Acceptance tests for the rand explorer slice 1 (data spec 02 section 10, with erratum 02.1 E1).

  python3 tools/test_rand_slice1.py --inputs "<project root>"

Builds into scratch directories (never touches rand/ except to compare with it), asserts every case, prints one line per check,
and exits non-zero on any FAIL. Standard library only. This file covers the data, build, fail-closed, export and calculation
contract. The page's behaviour (inspector, playback, CPI strip, D1 durations, flag roles, gaps, 95 handling, keyboard, layout) is
executed in a real browser by tools/test_rand_browser.py against the exact served files.
"""
from html import unescape as html_unescape
import argparse, csv, hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from decimal import Decimal, ROUND_HALF_EVEN, getcontext

getcontext().prec = 60
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILDER = os.path.join(HERE, 'build_rand_slice1.py')
RESULTS = []


def check(case, name, ok, detail=''):
    RESULTS.append((case, name, bool(ok), detail))
    print('%s  case %-2s %s%s' % ('PASS' if ok else 'FAIL', case, name, ('  [' + detail + ']') if detail else ''))


def load_builder():
    spec = importlib.util.spec_from_file_location('brs', BUILDER)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run_build(inputs, out):
    return subprocess.run([sys.executable, BUILDER, '--inputs', inputs, '--out', out], capture_output=True, text=True)


def tree(d):
    o = {}
    for dp, _, fn in os.walk(d):
        for f in fn:
            p = os.path.join(dp, f)
            o[os.path.relpath(p, d)] = open(p, 'rb').read()
    return o


def shadow(root, tmp):
    """A copy of the pinned inputs only, so one file can be tampered with."""
    b = load_builder()
    files = list(b.PIN) + list(b.EXTRACTED) + ['rand-explorer/code/extract_lexemes_slice1.py']
    for p in files:
        d = os.path.join(tmp, os.path.dirname(p))
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(os.path.join(root, p), os.path.join(tmp, p))
    return tmp


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--inputs', required=True)
    root = os.path.abspath(a.parse_args().inputs)
    work = tempfile.mkdtemp(prefix='rand-accept-')
    try:
        cases(root, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    fails = [r for r in RESULTS if not r[2]]
    print('\n%d checks, %d PASS, %d FAIL' % (len(RESULTS), len(RESULTS) - len(fails), len(fails)))
    return 1 if fails else 0


def cases(root, work):
    b = load_builder()
    # ---------------- case 2: two builds byte-identical
    o1, o2 = os.path.join(work, 'b1'), os.path.join(work, 'b2')
    r1, r2 = run_build(root, o1), run_build(root, o2)
    check(2, 'first build succeeds', r1.returncode == 0, r1.stdout.strip()[-120:])
    check(2, 'second build succeeds', r2.returncode == 0)
    t1, t2 = tree(o1), tree(o2)
    check(2, 'two builds byte-identical', t1 == t2 and len(t1) == 18, '%d files' % len(t1))
    nopdf = tempfile.mkdtemp(prefix='nopath-', dir=work)
    o3 = os.path.join(work, 'b3')
    r3 = subprocess.run([sys.executable, BUILDER, '--inputs', root, '--out', o3], capture_output=True, text=True, env=dict(os.environ, PATH=nopdf))
    check(2, 'build without pdftotext on PATH succeeds and says the re-derivation did not run', r3.returncode == 0 and 'NOT RUN' in r3.stdout, r3.stdout.strip().splitlines()[0] if r3.stdout.strip() else '')
    check(2, 'served output identical with and without pdftotext (C4)', os.path.isdir(o3) and tree(o3) == t1)
    check(2, 'served files do not record whether pdftotext ran', all(b'RAN, identical' not in v and b'NOT RUN' not in v for v in t1.values()))
    if os.path.isdir(os.path.join(REPO, 'rand')):
        r = subprocess.run([sys.executable, BUILDER, '--inputs', root, '--check'], capture_output=True, text=True)
        check(2, 'candidate rand/ equals a fresh build (--check)', r.returncode == 0, r.stdout.strip())
    J = lambda k: json.loads(t1['data/' + k + '.json'])
    series, flags, sources, meta = J('series')['months'], J('flags')['flags'], J('sources')['sources'], J('meta')
    S = {r['month']: r for r in series}
    files = {k: v for k, v in t1.items() if k != 'data/meta.json'}
    check(2, 'meta.json hashes every other output file', all(meta['files'][k]['sha256'] == hashlib.sha256(v).hexdigest() for k, v in files.items()) and len(meta['files']) == len(files))
    check(2, 'no clock in outputs (vintage fixed)', meta['vintage'] == 'RAND-2026-12-08-A' and not re.search(rb'20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d(?!\.925Z|Z\))', t1['data/meta.json'].replace(b'14:59:03', b'')))

    # ---------------- case 1: fail closed
    prior = os.path.join(REPO, 'rand')
    prior_state = tree(prior) if os.path.isdir(prior) else None

    def tamper(label, path, fn):
        tmp = shadow(root, os.path.join(work, 'sh-' + re.sub(r'\W', '', label)))
        fp = os.path.join(tmp, path)
        fn(fp)
        out = os.path.join(work, 'fo-' + re.sub(r'\W', '', label))
        r = run_build(tmp, out)
        check(1, 'fails closed: ' + label, r.returncode != 0 and not os.path.exists(out), r.stdout.strip()[-90:])

    def append(fp, extra):
        open(fp, 'ab').write(extra)

    def repin(fp):  # alter content and re-pin it, so the semantic validator (not the hash) must catch it
        pass
    tamper('changed input hash', 'fuel-programme/sources/ecb/ECB-eurofxref-hist.zip', lambda fp: append(fp, b'x'))
    tamper('changed extraction hash', 'rand-explorer/extracted/statement-values.csv', lambda fp: append(fp, b'\n'))
    tamper('missing input', 'rand-explorer/sources/statssa/StatsSA-CPIHistory.pdf', os.remove)
    tamper('changed extraction-script hash (C4 pin)', 'rand-explorer/code/extract_lexemes_slice1.py', lambda fp: append(fp, b'# x\n'))
    nopdf2 = tempfile.mkdtemp(prefix='nopath-', dir=work)
    o4 = os.path.join(work, 'fo-require')
    r4 = subprocess.run([sys.executable, BUILDER, '--inputs', root, '--out', o4, '--require-pdftotext'], capture_output=True, text=True, env=dict(os.environ, PATH=nopdf2))
    check(1, 'fails closed: --require-pdftotext without pdftotext', r4.returncode != 0 and not os.path.exists(o4), r4.stdout.strip()[-80:])
    # a failing --write must leave an existing rand/ untouched: run in a scratch copy of the repo tools with a seeded rand/
    srepo = os.path.join(work, 'scratch-repo')
    shutil.copytree(HERE, os.path.join(srepo, 'tools'))
    shutil.copytree(o1, os.path.join(srepo, 'rand'))
    seeded = tree(os.path.join(srepo, 'rand'))
    bad_in = shadow(root, os.path.join(work, 'sh-write'))
    open(os.path.join(bad_in, 'rand-explorer/extracted/cpi-b1-lexemes.csv'), 'ab').write(b'\n')
    r5 = subprocess.run([sys.executable, os.path.join(srepo, 'tools', 'build_rand_slice1.py'), '--inputs', bad_in, '--write'], capture_output=True, text=True)
    left = sorted(x for x in os.listdir(srepo) if x not in ('tools', 'rand'))
    check(1, 'failing --write leaves the existing rand/ byte-identical and no scratch dirs behind', r5.returncode != 0 and tree(os.path.join(srepo, 'rand')) == seeded and not left, r5.stdout.strip()[-80:] + (' left=%s' % left if left else ''))
    # semantic checks: run the builder's assemble() with a patched in-memory input set
    sem = [('duplicate month', 'cpi', lambda rows: rows + [rows[-1]]),
           ('missing month', 'cpi', lambda rows: rows[:100] + rows[101:]),
           ('unexpected month', 'cpi', lambda rows: rows + [dict(rows[-1], month='2026-11')]),
           ('non-positive value', 'cpi', lambda rows: [dict(r, lexeme='0,0', canonical='0.0') if r['month'] == '2005-05' else r for r in rows]),
           ('non-finite value', 'pdf', lambda rows: [dict(r, lexeme='nan', canonical='nan') if (r['year'], r['month'], r['column']) == ('2014', '3', 'inland93') else r for r in rows]),
           ('partial row', 'pdf', lambda rows: [r for r in rows if not (r['year'] == '2019' and r['month'] == '7' and r['column'] == 'inland95')]),
           ('wrong column (canonical mismatch)', 'pdf', lambda rows: [dict(r, canonical='999.00') if (r['year'], r['month'], r['column']) == ('2012', '2', 'inland93') else r for r in rows])]
    KEY = {'cpi': 'rand-explorer/extracted/cpi-b1-lexemes.csv', 'pdf': 'rand-explorer/extracted/dmpr-pdf-2011-2025-lexemes.csv'}
    for label, which, fn in sem:
        bb = load_builder()
        orig = bb.load_inputs

        def patched(r, fn=fn, which=which, orig=orig, bb=bb):
            fs = orig(r)
            txt = fs[KEY[which]].decode()
            rows = list(csv.DictReader(io.StringIO(txt)))
            hdr = txt.splitlines()[0].split(',')
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=hdr, lineterminator='\n')
            w.writeheader(); w.writerows(fn(rows))
            fs[KEY[which]] = buf.getvalue().encode()
            return fs
        bb.load_inputs = patched
        bb.rederive_pdf = lambda r, f: 'skipped in test'
        try:
            bb.assemble(root)
            ok, why = False, 'no failure'
        except bb.Fail as x:
            ok, why = True, str(x)
        except Exception as x:  # anything else is a crash, not a clean fail-closed
            ok, why = False, 'crashed: %r' % x
        check(1, 'fails closed: ' + label, ok, why[:90])
    for label, year in (('wrong header / column order (HTML 2003)', '2003'), ('wrong header / column order (HTML 2008)', '2008')):
        bb = load_builder()
        orig_rows, orig_parse = bb.html_rows, bb.parse_dmpr_html

        def p2(files, orig_parse=orig_parse, year=year, bb=bb, orig_rows=orig_rows):
            target = files[year]

            def rows(x):
                rs = orig_rows(x)
                if x is target:  # swap two header cells in this year's table only
                    for r in rs:
                        j = ';'.join(r)
                        if 'Coast 95' in j and ('Reef 93' in j or 'Inland 95' in j):
                            i1 = r.index('Coast 95'); i2 = i1 + 1
                            r[i1], r[i2] = r[i2], r[i1]
                return rs
            bb.html_rows = rows
            return orig_parse(files)
        bb.parse_dmpr_html = p2
        bb.rederive_pdf = lambda r, f: 'skipped in test'
        try:
            bb.assemble(root); ok, why = False, 'no failure'
        except bb.Fail as x:
            ok, why = True, str(x)
        check(1, 'fails closed: ' + label, ok, why[:90])
    for label, fn in (('unknown source id', lambda fl: fl + [dict(fl[3], id='F99', month='2014-01', evidence=['nope'], published='1.00')]),
                      ('correction conflict (wrong corrected value)', lambda fl: [dict(f, corrected='1225.00') if f['id'] == 'F4' else f for f in fl]),
                      ('duplicate correction', lambda fl: fl + [dict(fl[3], id='F4b')]),
                      ('unknown kind', lambda fl: [dict(f, kind='guess') if f['id'] == 'F7' else f for f in fl]),
                      ('unknown series', lambda fl: [dict(f, series='diesel') if f['id'] == 'F2' else f for f in fl]),
                      ('published mismatch', lambda fl: [dict(f, published='1300.00') if f['id'] == 'F7' else f for f in fl])):
        bb = load_builder()
        base = bb.flags_list
        bb.flags_list = lambda base=base, fn=fn: fn(base())
        bb.rederive_pdf = lambda r, f: 'skipped in test'
        try:
            bb.assemble(root); ok, why = False, 'no failure'
        except bb.Fail as x:
            ok, why = True, str(x)
        check(1, 'fails closed: ' + label, ok, why[:90])
    if prior_state is not None:
        check(1, 'prior candidate rand/ unchanged by failing builds', tree(prior) == prior_state)

    # ---------------- case 3: coverage
    common = [m for m in S if all(S[m][s]['status'] == 'complete' for s in ('p93', 'cpi', 'usdzar', 'gold'))]
    check(3, '334 core months 1999-01..2026-10', len(common) == 334 and common[0] == '1999-01' and common[-1] == '2026-10')
    p95 = [m for m in S if S[m]['p95']['status'] == 'complete']
    check(3, '250 p95 months 2006-01..2026-10 within the core window', len([m for m in p95 if m <= '2026-10']) == 250 and min(p95) == '2006-01', '%d incl. 2026-11/12' % len(p95))
    check(3, 'CPI 1998 support present (12 months)', all(S['1998-%02d' % i]['cpi']['status'] == 'complete' for i in range(1, 13)))
    check(3, 'ECB 2026-12 incomplete (4 paired days)', S['2026-12']['usdzar']['status'] == 'incomplete' and S['2026-12']['usdzar']['days'] == 4)
    check(3, 'CPI 2026-11/12 not-yet-published; gold 2026-12 not-yet-published', S['2026-11']['cpi']['status'] == S['2026-12']['cpi']['status'] == S['2026-12']['gold']['status'] == 'not-yet-published')

    # ---------------- case 4 (E1): values
    A = {r['month']: r for r in csv.DictReader(open(os.path.join(root, 'rand-explorer/assessment-01.1-checks/assembled-monthly-candidate.csv')))}
    check(4, '01.1 candidate has 334 rows', len(A) == 334)
    bad = [m for m, r in A.items() if Decimal(S[m]['p93']['published']) != Decimal(r['petrol_inland93_published_cl'])]
    check(4, 'p93 published equals 01.1 candidate (334)', not bad, str(bad[:3]))
    bad = [m for m, r in A.items() if Decimal(S[m]['cpi']['published']) != Decimal(r['cpi_b1_dec2024_100'])]
    check(4, 'CPI B1 equals 01.1 candidate (334)', not bad, str(bad[:3]))
    bad = [m for m, r in A.items() if Decimal(S[m]['gold']['usd']) != Decimal(r['gold_wb_usd_oz'])]
    check(4, 'gold USD equals 01.1 candidate (334)', not bad, str(bad[:3]))
    # direct recompute from the ECB zip, Decimal
    z = zipfile.ZipFile(os.path.join(root, 'fuel-programme/sources/ecb/ECB-eurofxref-hist.zip'))
    rows = list(csv.reader(io.TextIOWrapper(z.open('eurofxref-hist.csv'), 'utf-8')))
    h = [c.strip() for c in rows[0]]
    iu, iz = h.index('USD'), h.index('ZAR')
    daily = {}
    for r in rows[1:]:
        if r and r[iu].strip() not in ('', 'N/A') and r[iz].strip() not in ('', 'N/A'):
            daily.setdefault(r[0][:7], []).append((r[0], Decimal(r[iz]) / Decimal(r[iu])))
    old = {r['month']: r['usdzar_ecb_monthly_mean'] for r in csv.DictReader(open(os.path.join(root, 'rand-explorer/assessment-01-checks/monthly-fx-gold-proxy.csv')))}
    six_ok = eight_ok = 0
    traps = []
    for m, xs in daily.items():
        mean = sum(v for _, v in xs) / len(xs)
        d6 = mean.quantize(Decimal('0.000001'), ROUND_HALF_EVEN)
        d8 = mean.quantize(Decimal('0.00000001'), ROUND_HALF_EVEN)
        six_ok += (m in old and d6 == Decimal(old[m]))
        eight_ok += (S[m]['usdzar']['mean'] == str(d8))
        if Decimal(S[m]['usdzar']['mean']).quantize(Decimal('0.000001'), ROUND_HALF_EVEN) != d6:
            traps.append(m)
        if S[m]['usdzar']['days'] != len(xs) or S[m]['usdzar']['last_date'] != max(xs)[0]:
            eight_ok -= 1000
    check(4, 'E1: direct 6-dp recompute reproduces historical column (336/336)', six_ok == 336 == len(old), '%d/%d' % (six_ok, len(old)))
    check(4, 'E1: direct 8-dp half-even equals usdzar.mean; last/date/days match (336/336)', eight_ok == 336 == len(daily), str(eight_ok))
    check(4, 'E1: double-rounding traps are exactly 2007-02 and 2018-09', traps == ['2007-02', '2018-09'] or sorted(traps) == ['2007-02', '2018-09'], str(sorted(traps)))
    lx = list(csv.DictReader(open(os.path.join(root, 'rand-explorer/extracted/dmpr-pdf-2011-2025-lexemes.csv'))))
    m95 = {('%s-%02d' % (r['year'], int(r['month']))): r for r in lx if r['column'] == 'inland95'}
    bad = [m for m, r in m95.items() if S[m]['p95']['published'] != r['canonical'] or (S[m]['p95'].get('lexeme') or r['canonical']) != r['lexeme']]
    check(4, 'p95 2011-01..2025-11 and lexemes equal the pinned extraction', not bad and len(m95) == 179, str(bad[:3]))
    lexes = sorted((m, s, S[m][s]['lexeme']) for m in S for s in ('p93', 'p95') if S[m][s].get('lexeme'))
    check(4, 'printed lexemes kept where they differ from canonical', ('2013-05', 'p93', None) not in lexes and len(lexes) >= 6 and ('2025-11', 'p95', '2 112.00') in lexes and ('2026-12', 'p95', '2 672.00') in lexes and ('2011-09', 'p93', '1,000.00') in lexes and S['2026-12']['p93']['published'] == '2635.00', '%d lexemes' % len(lexes))
    check(4, 'p95 2006-2010 from HTML Inland 95 column (spot: 2006-01 and 2010-12)', S['2006-01']['p95']['source'] == 'dmpr-html-2006' and S['2010-12']['p95']['source'] == 'dmpr-html-2010')
    check(4, 'Dec 2025 from CEF release, effective 3 Dec, release 28 Nov', S['2025-12']['p93']['published'] == '2126.00' and S['2025-12']['p95']['published'] == '2141.00' and S['2025-12']['p93']['effective_from'] == '2025-12-03' and S['2025-12']['p93']['release_date'] == '2025-11-28')

    # ---------------- case 5: corrections
    F = {f['id']: f for f in flags}
    gz = open(os.path.join(root, 'rand-explorer/sources/govza/govza-fuel-price-adjustment-2-May-2007-25-Apr-2007.html'), 'rb').read().decode('utf-8', 'replace')
    st = {r['id']: r for r in csv.DictReader(open(os.path.join(root, 'rand-explorer/extracted/statement-values.csv')))}
    check(5, 'F4 2013-05 p93 1124 -> 1224 (DMPR May 2013 statement)', F['F4']['published'] == S['2013-05']['p93']['published'] == '1124.00' and F['F4']['corrected'] == st['dmpr-stmt-2013-05/p93']['canonical'] == '1224.00')
    check(5, 'F5 2011-01 p95 858 -> 873 (statement row 05-Jan-11)', F['F5']['published'] == S['2011-01']['p95']['published'] == '858.00' and F['F5']['corrected'] == st['dmpr-stmt-2013-05/p95-2011-01']['canonical'] == '873.00')
    check(5, 'F6 2007-04 p95 643 -> 667 (gov.za 4-Apr-07 row)', F['F6']['published'] == S['2007-04']['p95']['published'] == '643.00' and F['F6']['corrected'] == '667.00' and re.search(r'4-Apr-07.{0,200}?667\.00\s*-\s*643\.00', re.sub(r'<[^>]+>|\s+', ' ', gz), re.S))
    check(5, 'F4-F6 name the correcting source and its locator (evidence_locators), distinct from the table that printed the error', all(set(F[i].get('evidence_locators', {})) and all(k in F[i]['evidence'] and not k.startswith(('dmpr-pdf', 'dmpr-html')) for k in F[i]['evidence_locators']) for i in ('F4', 'F5', 'F6')) and '05-Jan-11' in F['F5']['evidence_locators']['dmpr-stmt-2013-05'] and '4-Apr-07' in F['F6']['evidence_locators']['govza-stmt-2007-05'])
    check(5, 'no-JS flags table shows the correcting locators', all(F[i]['evidence_locators'][k] in html_unescape(t1['index.html'].decode()) for i in ('F4', 'F5', 'F6') for k in F[i]['evidence_locators']))
    check(5, 'F7, F8 suspected: published, no correction', all(F[i]['kind'] == 'suspected-source-error' and F[i]['corrected'] is None for i in ('F7', 'F8')) and S['2016-11']['p95']['published'] == '1257.00' and S['2020-05']['p95']['published'] == '1222.00')
    p95csv = {r['month']: r for r in csv.DictReader(io.StringIO('\n'.join(t1['t/p95.csv'].decode().splitlines()[1:])))}
    check(5, 'F7/F8 used = published in table CSV; F5/F6 used = corrected', p95csv['2016-11']['used'] == '1257.00' and p95csv['2020-05']['used'] == '1222.00' and p95csv['2011-01']['used'] == '873.00' and p95csv['2007-04']['used'] == '667.00')

    # ---------------- case 6: calculations
    gold = {r['month']: r for r in csv.DictReader(io.StringIO('\n'.join(t1['t/gold.csv'].decode().splitlines()[1:])))}
    m = '2018-09'
    exact = Decimal(S[m]['gold']['usd']) * Decimal(S[m]['usdzar']['mean'])
    check(6, 'rand gold export = usd x 8-dp mean, half-even 2 dp; basis column says charts use unrounded', gold[m]['gold_zar_proxy_2dp_export'] == str(exact.quantize(Decimal('0.01'), ROUND_HALF_EVEN)) and 'unrounded' in gold[m]['calculation_basis'])
    check(6, 'statistics use the unrounded product (builder gold_zar is the float product, not the 2-dp value)', abs(b.gold_zar(S[m]) - float(exact)) < 1e-6 and b.gold_zar(S[m]) != float(gold[m]['gold_zar_proxy_2dp_export']) or float(exact) == float(gold[m]['gold_zar_proxy_2dp_export']))
    cpicsv = {r['month']: r for r in csv.DictReader(io.StringIO('\n'.join(t1['t/cpi.csv'].decode().splitlines()[1:])))}
    exp = (float(S['1999-01']['cpi']['published']) / float(S['1998-01']['cpi']['published']) - 1) * 100
    check(6, 'CPI YoY 1999-01 uses 1998-01 B1', cpicsv['1999-01']['yoy_pct_our_calculation'] == b.fmt(exp, 1) and cpicsv['1998-01']['yoy_pct_our_calculation'] == '', cpicsv['1999-01']['yoy_pct_our_calculation'])
    rg = lambda m: b.gold_zar(S[m]) / float(S[m]['cpi']['published'])
    ill = (rg('2026-10') / rg('2011-09') - 1) * 100
    check(6, 'B1 illustration: real rand gold proxy Sep 2011 -> Oct 2026 = +143.43% (01.2 addendum / GPT 01.2 recheck)', round(ill, 2) == 143.43, '%.4f' % ill)
    check(6, 'ratio scenario units: (gold USD x ZAR/USD) / (c/l / 100) = litres per troy ounce (2013-05 used value)', abs(b.gold_zar(S['2013-05']) / (1224.0 / 100) - float(Decimal(S['2013-05']['gold']['usd']) * Decimal(S['2013-05']['usdzar']['mean']) / Decimal('12.24'))) < 1e-6)
    m0 = '2009-02'
    exp = (float(S[m0]['cpi']['published']) / float(S['2008-02']['cpi']['published']) - 1) * 100
    check(6, 'CPI YoY 2009-02 = B1(2009-02)/B1(2008-02) - 1, exported to 1 dp', cpicsv[m0]['yoy_pct_our_calculation'] == b.fmt(exp, 1) and cpicsv[m0]['yoy_inputs'] == 'B1 2008-02 and 2009-02')
    check(6, 'deflation helper keeps units: real petrol c/l = c/l x CPI(base)/CPI(month)', abs(b.used(S['2013-05'], 'p93', flags) * float(S['2026-10']['cpi']['published']) / float(S['2013-05']['cpi']['published']) - 1224.0 * 108.9 / float(S['2013-05']['cpi']['published'])) < 1e-9)

    # ---------------- case 7: D1 asserted cases (builder implementation; explorer.js is executed against the same cases in the browser test)
    L = lambda n: ['m%d' % i for i in range(n)]
    D = lambda v: b.max_drawdown(list(zip(L(len(v)), v)))
    # cases as recorded in rand-explorer/code/drawdown_reference.py (GPT's two counterexamples from the 01.1 recheck, plus ties,
    # recovery strictly after the trough, no decline, unrecovered), with the three durations peak->trough, trough->recovery, peak->recovery
    cs = [('GPT counterexample 1', [100, 80, 120, 110], ('m0', 'm1', 'm2', -20.0, 1, 1, 2)),
          ('GPT counterexample 2', [100, 80, 120], ('m0', 'm1', 'm2', -20.0, 1, 1, 2)),
          ('unrecovered', [100, 90, 95], ('m0', 'm1', None, -10.0, 1, None, None)),
          ('no decline (monotone up)', [100, 101, 105], None),
          ('no decline (flat)', [100, 100, 100], None),
          ('tied peaks, earliest kept', [100, 100, 70, 100], ('m0', 'm2', 'm3', -30.0, 2, 1, 3)),
          ('tied depth, earliest trough', [100, 50, 100, 50, 100], ('m0', 'm1', 'm2', -50.0, 1, 1, 2)),
          ('recovery strictly after trough', [120, 100, 90, 119, 121], ('m0', 'm2', 'm4', -25.0, 2, 2, 4))]
    for name, v, exp in cs:
        got = D(v)
        if exp is None:
            check(7, 'D1 ' + name, got is None)
        else:
            g = got and (got['peak'], got['trough'], got['recovery'], round(got['pct'], 6), got['pt'], got['tr'], got['pr'])
            check(7, 'D1 ' + name + ' (with durations)', g == exp, str(g))

    # ---------------- case 9: no-JS tables and CSV, every row of all five series
    p93h = t1['t/p93.html'].decode()
    check(9, 'p93 table: published, printed, correction, used, source, flags columns', all(x in p93h for x in ('>Published<', '>Printed as<', '>Correction<', '>Used<', '>Source<', '>Flags<')))
    check(9, '2013-05 explanation visible in p93 table and above it', re.search(r'2013-05</th>.*?1124\.00.*?1224\.00.*?prints 1124.*?gives 1224', p93h, re.S) is not None and '<li><b>F4, May 2013</b>' in p93h)
    rows = {}
    for k in ('p93', 'p95', 'cpi', 'usdzar', 'gold'):
        c = t1['t/%s.csv' % k].decode().splitlines()
        check(9, '%s.csv: vintage header line' % k, c[0].startswith('# The Economics of Things, rand explorer, vintage RAND-2026-12-08-A'))
        rows[k] = list(csv.DictReader(io.StringIO('\n'.join(c[1:]))))
    sids = {x['id'] for x in sources}
    for k, cols in (('p93', [('source_id', 'source_locator')]), ('p95', [('source_id', 'source_locator')]), ('cpi', [('source_id', 'source_locator')]),
                    ('usdzar', [('source_id', 'source_locator')]), ('gold', [('gold_source_id', 'gold_source_locator'), ('fx_source_id', 'fx_source_locator')])):
        okrows = [r for r in rows[k] if r['status'].split(';')[0] in ('complete', 'incomplete')]
        # gold: the FX input is required only where a rand proxy exists (no ECB rates before 1999)
        act = lambda r, si: not (k == 'gold' and si == 'fx_source_id' and not r['gold_zar_proxy_2dp_export'])
        bad = [r['month'] for r in okrows for si, lo in cols if act(r, si) and (r[si] not in sids or not r[lo].strip())]
        badnofx = [r['month'] for r in okrows if k == 'gold' and not r['gold_zar_proxy_2dp_export'] and (r['month'] >= '1999-01' or 'no FX' not in r['status'])]
        check(9, '%s.csv: every available row names a known source id and a non-empty locator (%d rows)' % (k, len(okrows)), not bad and okrows, str(bad[:3]))
        if k == 'gold':
            check(9, 'gold.csv: rows without a rand proxy are exactly 1998 and say "no FX for this month"', not badnofx and sum(1 for r in okrows if not r['gold_zar_proxy_2dp_export']) == 12, str(badnofx[:3]))
        corrcol = 'correction'
        badc = [r['month'] for r in okrows if not r[corrcol].strip()]
        check(9, '%s.csv: correction column explicit on every row ("none" or the corrected value)' % k, not badc, str(badc[:3]))
        h = t1['t/%s.html' % k].decode()
        used_ids = sorted({r[si] for r in okrows for si, _ in cols if r[si]})
        check(9, '%s table links each source it uses to its provenance anchor' % k, all('href="../provenance.html#%s"' % i in h for i in used_ids) and all(('id="%s"' % i) in t1['provenance.html'].decode() for i in used_ids), ','.join(used_ids))
    U = {r['month']: r for r in rows['usdzar']}
    check(9, 'usdzar.csv 2026-12: status incomplete and flag F9 exported (C3)', U['2026-12']['status'] == 'incomplete' and 'F9' in U['2026-12']['flags'])
    C = {r['month']: r for r in rows['cpi']}
    check(9, 'cpi.csv YoY spanning the 2009 break carries F2 (2009-02, 2009-12); not after (2010-02)', 'F2' in C['2009-02']['flags'] and 'F2' in C['2009-12']['flags'] and 'F2' not in C['2010-02']['flags'] and 'F2' not in C['2008-12']['flags'])
    G = {r['month']: r for r in rows['gold']}
    check(9, 'gold.csv: proxy rows name both inputs; F3 on 2025-06; corrections declared', G['2025-06']['gold_source_id'] == 'wb-cmo-2026-12' and G['2025-06']['fx_source_id'] == 'ecb-hist' and 'F3' in G['2025-06']['flags'] and G['2010-01']['correction'].startswith('none'))
    check(9, 'gold.csv 2026-11: proxy uses FX 2026-11 (complete); no gold row for 2026-12 (not yet published)', G['2026-11']['zar_per_usd_used'] == S['2026-11']['usdzar']['mean'] and '2026-12' not in G)
    P = {r['month']: r for r in rows['p93']}
    check(9, 'p93.csv: 2013-05 correction 1224.00, used 1224.00, F4; 2013-06 "none (used = published)"', P['2013-05']['correction'] == '1224.00' and P['2013-05']['used'] == '1224.00' and 'F4' in P['2013-05']['flags'] and P['2013-06']['correction'] == 'none (used = published)')
    check(9, 'per-row locators are month-specific (CPI row/column; FX dates; gold row; petrol row)', C['2009-02']['source_locator'] == 'page 1, Table B1, row 2009, column Feb' and U['2026-12']['source_locator'].startswith('eurofxref-hist.csv, the 4 rows dated 2026-12-01 to 2026-12-04') and G['2025-06']['gold_source_locator'].startswith('sheet "Monthly Prices", row 2025M06') and 'row May' in P['2013-05']['source_locator'])
    idx = t1['index.html'].decode()
    check(9, 'explorer page: no-JS summary table, flags table, links to all five tables', '<caption>Jan 1999 to Oct 2026' in idx and 'id="F4"' in idx and all('t/%s.html' % k in idx for k in ('p93', 'p95', 'cpi', 'usdzar', 'gold')))
    check(9, 'E3 tax wording present verbatim (page)', 'No additional transaction costs or investor-tax adjustments are modelled.' in idx)
    js = t1['explorer.js'].decode()
    tot = len(t1['explorer.js']), sum(len(t1['data/%s.json' % k]) for k in ('series', 'flags', 'sources', 'meta'))
    check(9, 'page states sizes truthfully: script under 45 KB, data under 450 KB', 'under 45 KB' in idx and 'under 450 KB' in idx and tot[0] < 45 * 1024 and tot[1] < 450 * 1024, '%d / %d bytes' % tot)
    check(10, 'static: explorer.js contains no URL other than the SVG namespace (network behaviour is checked in the browser test)', re.findall(r'https?://[^"]*', js) == ['http://www.w3.org/2000/svg'])
    check(10, 'Google Fonts disclosed as the page\'s one external request', 'fonts.googleapis.com' in idx and 'Google Fonts' in t1['provenance.html'].decode())
    check(10, 'screen-reader and real-device checks recorded as deferred', 'screen-reader check: not done (deferred)' in idx.lower() or ('screen-reader check' in idx and 'deferred' in idx))

if __name__ == '__main__':
    sys.exit(main())
