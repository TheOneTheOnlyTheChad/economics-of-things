#!/usr/bin/env python3
"""Build the rand explorer, slice 1 (rand/) for The Economics of Things.

Contract: research folder rand-explorer/ — data specification 02 + erratum 02.1 (GPT PASS, 8 Dec 2026).

  python3 tools/build_rand_slice1.py --inputs "<project root>" --write   # validate, build in a scratch dir, then replace rand/
  python3 tools/build_rand_slice1.py --inputs "<project root>" --check   # rebuild in a scratch dir; compare with rand/ byte for byte
  python3 tools/build_rand_slice1.py --inputs "<project root>" --out DIR # build into a new directory DIR (must not exist)

Fail closed: every input is hash-pinned; any validation failure exits non-zero before anything is written, and the existing
rand/ is replaced only after a complete scratch build. Output is deterministic (no clock, sorted keys, fixed separators).
Standard library only. The three pinned extraction CSVs and the extraction script are hash-checked on every build. Re-deriving the
CSVs from the PDFs with pdftotext (poppler) is an optional verification: if pdftotext is present it runs and must agree byte for byte
(--require-pdftotext makes its absence a failure). Its result is printed to the build log only; served files never depend on whether
the tool is installed, so builds with and without it are byte-identical.
"""
import argparse, csv, hashlib, html, io, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP, getcontext
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

getcontext().prec = 60
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..'))
VINTAGE = 'RAND-2026-12-08-A'
CUTOFF = {'ecb': '2026-12-04', 'note': 'ECB file retrieved 2026-12-04T14:59:03Z (data through 2026-12-04); World Bank workbook updated 2 Dec 2026 (data through 2026-11); Stats SA CPI history created 17 Nov 2026 (data through 2026-10); DMPR history to 2026-12.'}
COMMON = ('1999-01', '2026-10')
P95_START = '2006-01'
BASE_DEFAULT = '2026-10'
MONTHS_ALL = ('1998-01', '2026-12')

R = 'rand-explorer/sources/'
PIN = {  # path relative to --inputs : sha256
    R + 'dmpr/DMPR-hist-petrol-1990-1999.html': '1adf18ec7997007d5fdede6efb5d7be280b78606e590db7de1bf40bbe72d9d39',
    R + 'dmpr/DMPR-historyprice2000.html': 'a8231366958fd9c7f7e330b821e078b061bde682b9300cdf69e2ed4da51006dd',
    R + 'dmpr/DMPR-historyprice2001.html': 'a97607fe6e87e077c527da2716494cffea173e6dbdee7089739f241dba5263c4',
    R + 'dmpr/DMPR-historyprice2002.html': '6f144ab6ca14b74ade88f93a9cbec3f5307a1c5564c71842a0aeb411a758ed54',
    R + 'dmpr/DMPR-historyprice2003.html': 'e54eeceb160c509577a446b4ccbb0ddc68a2b540f72d156d94e54da08164c979',
    R + 'dmpr/DMPR-historyprice2004.html': 'd2c6652c24e5f8fb4aa75f314af5218747844fb7ae91f66125635e55bb975dfd',
    R + 'dmpr/DMPR-historyprice2005.html': 'c7641d661d97a0ac726cc0113cdd1e74e690686483cd56b444c6b8e57f1bd852',
    R + 'dmpr/DMPR-historyprice2006.html': 'ab4570715e1d3166a2b5e69e2867a9e8f631d5ffd1e6ef8fb7b561135827b716',
    R + 'dmpr/DMPR-historyprice2007.html': '1fe55070b31cc4731d82cc4dea443853abaf5064e9a7065f95a7e1159e10ff86',
    R + 'dmpr/DMPR-historyprice2008.html': '49414e6690cf2fbbb7bccbc6676c75025d5e00e40cfb150502fa36d98c3d5991',
    R + 'dmpr/DMPR-historyprice2009.html': 'e4a92a2f68a5160bfbfa89144c53fdb90d2e94c076774f7a0c87e63487ccc00a',
    R + 'dmpr/DMPR-historyprice2010.html': 'a6d76f6a9fa69058114a4419dc0675a83c5e07e88d1ec511f1de2e059d3789ad',
    R + 'dmpr/DMPR-Fuel-Price-History-2011.pdf': '63f7c295f645460afebd608578a1be1fe8ca29357424090a20052503ed22e3bb',
    R + 'dmpr/DMPR-Fuel-Price-History-2012.pdf': '67913f6c8b510b50bb11d5212a0250614916ac14fc4ce15402765cc60c13dd0b',
    R + 'dmpr/DMPR-Fuel-Price-History-2013.pdf': '2e5baf0a6b66c82b8e4de766a84b91934b9d80865fd99e0792426e745fbe19be',
    R + 'dmpr/DMPR-Fuel-Price-History-2014.pdf': 'f7102580cffdfcb176409fef6ec60f4cce26a24e35771f079726c63a1a7567a9',
    R + 'dmpr/DMPR-Fuel-Price-History-2015.pdf': 'acc4c176ef95f9b674b5a944601ed90e35ea3accf5822232cf3435b2fed2ab88',
    R + 'dmpr/DMPR-Fuel-Price-History-2016.pdf': '4217c5623f3fb485b649ba27648a5617f6fc972ae38555e1fba6817fba457d2d',
    R + 'dmpr/DMPR-Fuel-Price-History-2017.pdf': 'a341f2495f02bac90de078541c091a0efcf7ddc061b47336be0b65f87e2612d5',
    R + 'dmpr/DMPR-Fuel-Price-History-2018.pdf': 'ac03f26524b2f168a4e0c7b1b3be7b9f4be1fae3b49fc731a7aa31e9d9201d68',
    R + 'dmpr/DMPR-Fuel-Price-History-2019.pdf': '2e3e1c904f7b1d63b51ae337e66e47b10c5fb960a2dbe086b1af7c1c21932d57',
    R + 'dmpr/DMPR-Fuel-Price-History-2020.pdf': 'c64d0c7bb9ae2471ed3aaa45a88e927d05c1aae56d6212c8312e890f37265399',
    R + 'dmpr/DMPR-Fuel-Price-History-2021-Erratum.pdf': 'bb4049bc144992e9f6b533d15f1fb2bd56674f69d159147960f3cda26d5a33be',
    R + 'dmpr/DMPR-Fuel-Price-History-2022.pdf': '53b21992e0342936c6591c698981a8fef509b76a03e8bb354d31fbac5105dbbb',
    R + 'dmpr/DMPR-Fuel-Price-History-2023.pdf': '260a9a3ede47b9a1efe72cae77bc110f2fa862446056ba23b1b9b68fd4793ae7',
    R + 'dmpr/DMPR-Fuel-Price-History-2024.pdf': 'b085671d18d24e437bfea7c9874793ffa77d7d2894d68cf04e43cde386d27808',
    R + 'dmpr/DMPR-Fuel-Price-History-2025-to-Nov.pdf': 'b5010b1995ed7fdc41caa2da47d78b3d363ce6113ce18f06678b0b8fc58f11dc',
    R + 'dmpr/Fuel_Prices_December_2026.zip': '6a649c575f68436399e5db23eee8b5471c54ac73fc35e5a6b0ca6f3d38333214',
    R + 'statssa/StatsSA-CPIHistory.pdf': 'fa6f3d2076913f6c1735d62b7882a42f413f52c1a713f08bafe5fc1907d0bcf2',
    R + 'dmpr-statements/DMPR-Fuel-Price-Adjustment-May-2013.pdf': '86d5c92898c6df53cbfe546f0bdcc47e0f836c4cf9a4d2de85f98c2063193984',
    R + 'govza/govza-fuel-price-adjustment-2-May-2007-25-Apr-2007.html': '8d91095861e3da49ccea58928d648c470200f00e58cd923dbac333296e2fb551',
    'petrol-case/sources/CEF-2025-12-Change-03-Dec-2025.pdf': 'b95827d66eaa0557e910b979613d38ffdf82be1e5c1e1c161b176652b157baf1',
    'fuel-programme/sources/ecb/ECB-eurofxref-hist.zip': 'f3d4cb0e2429ccabcb48dcc4adf53bba1c9fbd113d8904debdf268660e8399bd',
    'fuel-programme/sources/worldbank/WB-CMO-Historical-Data-Monthly.xlsx': 'd7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14',
}
EXTRACT_SCRIPT = 'rand-explorer/code/extract_lexemes_slice1.py'  # pinned in rand_slice1_extraction_pins.json
EXTRACTED = {  # pinned extraction files (made by rand-explorer/code/extract_lexemes_slice1.py; filled in by --pin-extractions)
    'rand-explorer/extracted/dmpr-pdf-2011-2025-lexemes.csv': None,
    'rand-explorer/extracted/cpi-b1-lexemes.csv': None,
    'rand-explorer/extracted/statement-values.csv': None,
}
DOCX_MEMBER = ('History of Fuel Prices December 2026.docx', 'e166cf4908a53b1eec5049a50bf1c500c2d9dacfad511943fae6af49edb8a32a')

DMPR_HIST = 'https://www.dmpr.gov.za/Portals/0/Energy_Website/files/esources/petroleum/'
DMPR_ZONE = 'https://www.dmpr.gov.za/Portals/0/Resources/Fuel%20Prices%20Adjustments/Fuel%20Prices%20Per%20Zone/'
DMPR_TERMS = 'https://www.dmpr.gov.za/terms-conditions'


class Fail(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Fail(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------- months
def mrange(a, b):
    y, m = map(int, a.split('-'))
    out = []
    while '%d-%02d' % (y, m) <= b:
        out.append('%d-%02d' % (y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


MONTHS = mrange(*MONTHS_ALL)
MON = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7, 'aug': 8, 'sep': 9,
       'sept': 9, 'oct': 10, 'nov': 11, 'dec': 12}
MNAME = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def mlabel(m):
    return '%s %s' % (MNAME[int(m[5:]) - 1], m[:4])


# ---------------------------------------------------------------- numbers
def canon(lex):
    """Canonical decimal string from a printed amount; fails on anything unexpected."""
    x = lex.strip().replace('\u00a0', ' ')
    need(re.fullmatch(r'\d{1,2},\d{3}\.\d{1,3}|\d{1,2} \d{3}[.,]\d{1,3}|\d{1,5}([.,]\d{1,3})?', x), 'unparseable amount %r' % lex)
    x = x.replace(' ', '')
    if re.fullmatch(r'\d{1,2},\d{3}\.\d+', x):
        x = x.replace(',', '')
    x = x.replace(',', '.')
    if '.' not in x:
        x += '.00'
    ip, fp = x.split('.')
    out = '%d.%s' % (int(ip), fp.ljust(2, '0'))
    need(Decimal(out) > 0, 'non-positive amount %r' % lex)
    return out


def fmt(x, k):
    """Display rounding: half away from zero on the exact binary value (matches explorer.js toFixed on |x|)."""
    if x is None:
        return '—'
    d = Decimal(abs(x)).quantize(Decimal(1).scaleb(-k), rounding=ROUND_HALF_UP)
    s = '{:,.%df}' % k
    s = s.format(d)
    return ('-' if x < 0 and d != 0 else '') + s


def pct(x):
    return fmt(x, 1) + '%'


# ---------------------------------------------------------------- HTML tables (DMPR archive pages)
class Rows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.rows, self.cell = [], [], None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            if self.stack:
                self.stack[-1]['nested'] = True
            self.stack.append({'cells': [], 'nested': False})
        elif tag in ('td', 'th') and self.stack:
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.stack and self.cell is not None:
            self.stack[-1]['cells'].append(re.sub(r'\s+', ' ', ''.join(self.cell)).strip())
            self.cell = None
        elif tag == 'tr' and self.stack:
            r = self.stack.pop()
            if not r['nested']:
                self.rows.append(r['cells'])

    def handle_data(self, d):
        if self.cell is not None:
            self.cell.append(d)


def html_rows(b):
    p = Rows()
    p.feed(b.decode('utf-8', errors='replace'))
    return p.rows


def parse_dmpr_html(files):
    """Returns {month: {'p93':(lex,label,eff), 'p95':(lex,label,eff)}} for 1999-01..2010-12."""
    out = {}
    # 1990-1999 file: DATE;COAST 97;COAST 93;REEF 93;COAST 95;REEF 91
    rows = html_rows(files['1999'])
    hdr = [r for r in rows if r and r[0].upper() == 'DATE']
    need(hdr and [c.upper() for c in hdr[0][:6]] == ['DATE', 'COAST 97', 'COAST 93', 'REEF 93', 'COAST 95', 'REEF 91'], '1990-99 header')
    for r in rows:
        m = re.fullmatch(r'(\d{1,2})-(\w{3})-(\d\d)', r[0] if r else '')
        if not m:
            continue
        y = 1900 + int(m.group(3)) if int(m.group(3)) > 50 else 2000 + int(m.group(3))
        if y != 1999:
            continue
        k = '%d-%02d' % (y, MON[m.group(2).lower()])
        need(k not in out, 'duplicate %s' % k)
        out[k] = {'p93': (r[3], 'Reef 93 (leaded)', '%d-%02d-%02d' % (y, MON[m.group(2).lower()], int(m.group(1))), 'dmpr-html-1999')}
    for y in range(2000, 2011):
        rows = html_rows(files[str(y)])
        flat = [';'.join(r) for r in rows]
        if y <= 2001:
            need(any(f.startswith('Coast 97;Coast 93;Reef 93;Coast 95;Reef 91;Reef 93') for f in flat), 'header %d' % y)
            cols = {'lead': 3, 'ulp': 6}
            lab = {'lead': 'Reef 93 (leaded)', 'ulp': 'Reef 93 (unleaded)'}
        elif y <= 2005:
            need(any(f.startswith('Coast 97;Coast 93;Reef 93;Coast 95;Coast 97;Reef 93') for f in flat) and any('Leaded;Unleaded' in f for f in flat), 'header %d' % y)
            cols = {'lead': 3, 'ulp': 6}
            lab = {'lead': 'Reef 93 (leaded)', 'ulp': 'Reef 93 (unleaded)'}
        else:
            need(any(re.search(r'Inland 93;Coast 95;Inland 95;Inland 93', f) for f in flat), 'header %d' % y)
            cols = {'lrp': 1, 'c95': 2, 'i95': 3, 'ulp': 4}
            lab = {'ulp': 'Inland 93 (unleaded)', 'i95': 'Inland 95 (unleaded)'}
        seen = set()
        for r in rows:
            if len(r) < 7:
                continue
            m = re.match(r'^(\d{1,2} )?([A-Za-z]{3,5})$', r[0])
            if not m or m.group(2).lower() not in MON:
                continue
            mo = MON[m.group(2).lower()]
            k = '%d-%02d' % (y, mo)
            need(k not in seen, 'duplicate %s' % k)
            seen.add(k)
            eff = '%d-%02d-%02d' % (y, mo, int(m.group(1))) if m.group(1) else None
            src = 'dmpr-html-%d' % y
            rec = {}
            if y <= 2005:
                ulp = r[cols['ulp']].strip()
                if ulp and ulp.upper() != 'N/A':
                    rec['p93'] = (ulp, lab['ulp'], eff, src)
                else:
                    rec['p93'] = (r[cols['lead']], lab['lead'], eff, src)
            else:
                rec['p93'] = (r[cols['ulp']], lab['ulp'], eff, src)
                rec['p95'] = (r[cols['i95']], lab['i95'], eff, src)
            out[k] = rec
        need(len(seen) == 12, '%d months in %d' % (len(seen), y))
    for k in mrange('1999-01', '2010-12'):
        need(k in out, 'missing %s' % k)
    # product transition exactly at 2000-05
    need('leaded' in out['2000-04']['p93'][1] and 'unleaded' in out['2000-05']['p93'][1], 'product transition not at 2000-05')
    for k in mrange('2000-05', '2010-12'):
        need('unleaded' in out[k]['p93'][1], 'leaded value after 2000-04 at ' + k)
    return out


def parse_docx_2026(zb):
    z = zipfile.ZipFile(io.BytesIO(zb))
    need(DOCX_MEMBER[0] in z.namelist(), 'ZIP member missing')
    d = z.read(DOCX_MEMBER[0])
    need(sha(d) == DOCX_MEMBER[1], 'DOCX member hash')
    xml = zipfile.ZipFile(io.BytesIO(d)).read('word/document.xml').decode('utf-8')
    rows = []
    for tr in re.findall(r'<w:tr[ >].*?</w:tr>', xml, re.S):
        cells = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<w:p[ >]', ' <w:p ', c)))).strip()
                 for c in re.findall(r'<w:tc>.*?</w:tc>', tr, re.S)]
        rows.append(cells)
    flat = [';'.join(r) for r in rows]
    need(any('Leaded Replacement Petrol' in f for f in flat) and any(f.endswith(';Inland93;Coast95;Inland95;Inland;Coast;Coast;Inland') or ';Inland93;Coast95;Inland95;' in f for f in flat), 'DOCX header')
    out = {}
    for r in rows:
        if not r or r[0].lower().rstrip() not in MON:
            continue
        mo = MON[r[0].lower().rstrip()]
        k = '2026-%02d' % mo
        need(k not in out, 'duplicate ' + k)
        out[k] = {'p93': (r[1], 'Leaded Replacement Petrol / Inland93', None, 'dmpr-zip-2026-12'),
                  'p95': (r[3], 'Inland95', None, 'dmpr-zip-2026-12')}
    need(sorted(out) == mrange('2026-01', '2026-12'), 'DOCX months')
    return out


# ---------------------------------------------------------------- xlsx (World Bank)
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def wb_gold(xb):
    z = zipfile.ZipFile(io.BytesIO(xb))
    wbk = ET.fromstring(z.read('xl/workbook.xml'))
    rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    rid = [s.get('{%s}id' % NS['r']) for s in wbk.find('m:sheets', NS) if s.get('name') == 'Monthly Prices']
    need(rid, 'sheet Monthly Prices')
    target = [r.get('Target') for r in rels if r.get('Id') == rid[0]][0].lstrip('/')
    target = target if target.startswith('xl/') else 'xl/' + target
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', NS):
            ss.append(''.join(t.text or '' for t in si.iter('{%s}t' % NS['m'])))
    sheet = ET.fromstring(z.read(target))
    cells = {}
    for c in sheet.iter('{%s}c' % NS['m']):
        ref = c.get('r')
        col = re.match(r'[A-Z]+', ref).group(0)
        if col not in ('A', 'BR'):
            continue
        v = c.find('m:v', NS)
        if v is None:
            continue
        val = ss[int(v.text)] if c.get('t') == 's' else v.text
        cells[ref] = val
    need(cells.get('BR5') == 'Gold' and cells.get('BR6') == '($/troy oz)', 'World Bank Gold column BR5/BR6')
    out = {}
    for ref, val in cells.items():
        if not ref.startswith('A'):
            continue
        m = re.fullmatch(r'(\d{4})M(\d{2})', val or '')
        if not m:
            continue
        row = ref[1:]
        g = cells.get('BR' + row)
        if g in (None, '', '..', '…'):
            continue
        d = Decimal(g)
        need(d > 0, 'gold non-positive')
        lex = g
        can = format(d.normalize(), 'f') if d == d.to_integral() else format(d, 'f')
        k = '%s-%s' % m.groups()
        need(k not in out, 'duplicate gold ' + k)
        out[k] = (lex, can)
    return out


# ---------------------------------------------------------------- ECB
def ecb(zb):
    z = zipfile.ZipFile(io.BytesIO(zb))
    need(z.namelist() == ['eurofxref-hist.csv'], 'ECB member')
    rows = list(csv.reader(io.TextIOWrapper(z.open('eurofxref-hist.csv'), 'utf-8')))
    h = [c.strip() for c in rows[0]]
    need(h[0] == 'Date' and 'USD' in h and 'ZAR' in h, 'ECB header')
    iu, iz = h.index('USD'), h.index('ZAR')
    by, missing, seen = {}, {}, set()
    for r in rows[1:]:
        if not r:
            continue
        d = r[0].strip()
        need(re.fullmatch(r'\d{4}-\d{2}-\d{2}', d) and d not in seen, 'ECB date ' + d)
        seen.add(d)
        if d > CUTOFF['ecb']:
            raise Fail('ECB date after vintage cutoff: ' + d)
        u, zr = r[iu].strip(), r[iz].strip()
        ok = lambda s: s not in ('', 'N/A')
        if ok(u) and ok(zr):
            need(Decimal(u) > 0 and Decimal(zr) > 0, 'ECB non-positive ' + d)
            by.setdefault(d[:7], []).append((d, Decimal(zr) / Decimal(u)))
        elif d >= '1999-01-01':
            missing.setdefault(d[:7], []).append(d)
    out = {}
    for m, xs in by.items():
        xs.sort()
        mean = sum(v for _, v in xs) / len(xs)
        out[m] = {'first_date': xs[0][0], 'mean': str(mean.quantize(Decimal('0.00000001'), rounding=ROUND_HALF_EVEN)),
                  'mean6': str(mean.quantize(Decimal('0.000001'), rounding=ROUND_HALF_EVEN)),
                  'last': str(xs[-1][1].quantize(Decimal('0.00000001'), rounding=ROUND_HALF_EVEN)),
                  'last_date': xs[-1][0], 'days': len(xs), 'missing': sorted(missing.get(m, []))}
    return out


# ---------------------------------------------------------------- sources
def sources_list():
    S = []

    def add(i, publisher, title, url, path, locator, terms, attribution, release=None, eff=None, eff_to=None, feeds=''):
        S.append({'id': i, 'publisher': publisher, 'title': title, 'url': url, 'retained_path': path, 'sha256': PIN.get(path) or EXTRACTED.get(path),
                  'locator': locator, 'terms_url': terms, 'attribution': attribution, 'release_date': release,
                  'effective_from': eff, 'effective_to': eff_to, 'feeds': feeds})
    dmpr_attr = 'Department of Mineral and Petroleum Resources (DMPR), {t}, {u}, © DMPR. Reproduced for non-commercial use; published values unaltered, corrections shown separately.'
    t = 'Petrol prices, South African cents/litre: September 1990 to December 1999'
    add('dmpr-html-1999', 'DMPR (formerly Department of Energy)', t, DMPR_HIST + 'history_petrol_price.html', R + 'dmpr/DMPR-hist-petrol-1990-1999.html',
        'table rows by effective date; column "REEF 93" (leaded)', DMPR_TERMS, dmpr_attr.format(t=t, u=DMPR_HIST + 'history_petrol_price.html'), feeds='p93 1999')
    for y in range(2000, 2011):
        t = 'Comparison of prices %d - Petrol, diesel and illuminating paraffin (IP)' % y
        loc = ('rows by month; columns "Reef 93" leaded and "Reef 93" unleaded' if y <= 2005 else
               'rows by month; columns "Inland 93" (LRP), "Coast 95", "Inland 95", "Inland 93" (unleaded)')
        add('dmpr-html-%d' % y, 'DMPR (formerly Department of Energy)', t, DMPR_HIST + 'historyprice%d.html' % y,
            R + 'dmpr/DMPR-historyprice%d.html' % y, loc, DMPR_TERMS, dmpr_attr.format(t=t, u=DMPR_HIST + 'historyprice%d.html' % y),
            feeds='p93' + (', p95' if y >= 2006 else ''))
    pdfurl = {2011: 'Dec2011/FuelPriceHistory.pdf', 2012: 'December2012/Fuel_Price_History.pdf', 2013: 'Dec-2013/Fuel-Price-History.pdf'}
    for y in range(2011, 2026):
        name = 'DMPR-Fuel-Price-History-%s.pdf' % ('2021-Erratum' if y == 2021 else '2025-to-Nov' if y == 2025 else y)
        if y == 2024:
            u = DMPR_ZONE + '2024/December%202024/Fuel-Price-History.pdf'
        elif y == 2025:
            u = DMPR_ZONE + '2025/November%202025/Fuel-Price-History.pdf'
        elif y == 2021:
            u = DMPR_HIST + 'December2021/Erratum-Fuel-Price-History.pdf'
        else:
            u = DMPR_HIST + pdfurl.get(y, 'December%d/Fuel-Price-History.pdf' % y)
        t = 'Fuel Price History: %d%s' % (y, ' (erratum)' if y == 2021 else ' (to November)' if y == 2025 else '')
        add('dmpr-pdf-%d' % y, 'DMPR', t, u, R + 'dmpr/' + name,
            'page 1, month rows; columns 1-3: "Leaded Replacement Petrol, Inland 93" / "Coast 95" / "Inland 95"', DMPR_TERMS, dmpr_attr.format(t=t, u=u), feeds='p93, p95')
    t = 'Fuel Price Adjustment Documents – December 2026 (ZIP): History of Fuel Prices December 2026'
    u = 'https://www.dmpr.gov.za/API/Evotiva-UserFiles/FileActionsServices/DownloadFile?ItemId=3571&ModuleId=2305&TabId=154'
    add('dmpr-zip-2026-12', 'DMPR', t, u, R + 'dmpr/Fuel_Prices_December_2026.zip',
        'member "%s" (SHA-256 %s); columns "Leaded Replacement Petrol / Inland93", "Inland95"' % DOCX_MEMBER, DMPR_TERMS,
        dmpr_attr.format(t=t, u='https://www.dmpr.gov.za/Branches/Petroleum-Resources/Fuel-Prices'), feeds='p93, p95 2026')
    t = 'Fuel price adjustment, Change 03 December 2025 (press release 28 November 2025)'
    add('cef-2025-12', 'Central Energy Fund (CEF) / DMPR', t,
        'https://cefgroup.co.za/wp-content/uploads/2025/12/Press-Release-28-November-2025-Change-03-December-25-1.pdf',
        'petrol-case/sources/CEF-2025-12-Change-03-Dec-2025.pdf',
        'p. 2, Gauteng price structure, "Retail Price": "Petrol 95 ULP" 2,141.00 and "Petrol 93 ULP & LRP" 2,126.00',
        'https://cefgroup.co.za/',
        'Central Energy Fund, price adjustment effective 3 Dec 2025. No reuse licence was found in the locations we checked, so that status is recorded as unknown; selected numbers cited with attribution, documents not hosted or copied.',
        release='2025-11-28', eff='2025-12-03', eff_to='2026-01-06', feeds='p93, p95 2025-12')
    t = 'Fuel Price Adjustment for May 2013 (statement of 26 April 2013)'
    u = 'https://www.dmpr.gov.za/Portals/0/Energy_Website/files/media/fuelprice/2013/Fuel%20Price%20Adjustment%20for%20May%202013.pdf'
    add('dmpr-stmt-2013-05', 'DMPR (then Department of Energy)', t, u, R + 'dmpr-statements/DMPR-Fuel-Price-Adjustment-May-2013.pdf',
        'Gauteng composition for 01/05/2013 to 04/06/2013, "Retail Price", column "Petrol 93 ULP & LRP" 1,224.00; "Statistics of price changes", row 05-Jan-11, Gauteng 95 873.00',
        DMPR_TERMS, dmpr_attr.format(t=t, u=u), release='2013-04-26', eff='2013-05-01', eff_to='2013-06-04', feeds='corrections F4, F5')
    t = 'Adjustment to fuel price on 2 May 2007 (25 Apr 2007)'
    u = 'https://www.gov.za/news/adjustment-fuel-price-2-may-2007-25-apr-2007'
    add('govza-stmt-2007-05', 'South African Government (gov.za)', t, u, R + 'govza/govza-fuel-price-adjustment-2-May-2007-25-Apr-2007.html',
        'price history list, row "4-Apr-07": Petrol 95 ULP Gauteng 667.00, Coast 643.00', 'https://www.gov.za/terms-conditions-use',
        'South African Government, gov.za, "%s", %s.' % (t, u), release='2007-04-25', feeds='correction F6')
    t = 'CPI history, Table B1: CPI headline index numbers (Dec 2024 = 100)'
    add('statssa-cpihistory', 'Statistics South Africa', t, 'https://www.statssa.gov.za/publications/P0141/CPIHistory.pdf',
        R + 'statssa/StatsSA-CPIHistory.pdf', 'page 1, Table B1, year row × month column; note 1: primary urban areas to Dec 2008, all urban from Jan 2009, linked',
        'https://www.statssa.gov.za/?page_id=624',
        'Basic data: Statistics South Africa, CPI history (P0141), Table B1. Calculations and presentation: The Economics of Things; our own processing.',
        release='2026-11-17', feeds='cpi')
    add('ecb-hist', 'European Central Bank', 'Euro foreign exchange reference rates, full history (eurofxref-hist.zip)',
        'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip', 'fuel-programme/sources/ecb/ECB-eurofxref-hist.zip',
        'member eurofxref-hist.csv, columns Date, USD, ZAR (units per 1 EUR); retrieved 2026-12-04T14:59:03Z',
        'https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html',
        'Source: European Central Bank, euro foreign exchange reference rates. ZAR per USD cross rates, monthly means and every further transform are our calculations.',
        feeds='usdzar')
    add('wb-cmo-2026-12', 'The World Bank', 'Commodity Price Data (The Pink Sheet), monthly prices, updated 2 Dec 2026',
        'https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx',
        'fuel-programme/sources/worldbank/WB-CMO-Historical-Data-Monthly.xlsx',
        'sheet "Monthly Prices", column BR ("Gold", "($/troy oz)"), rows "YYYYMmm"; definition and sources on sheet "Description"',
        'https://www.worldbank.org/ext/en/legal/terms-conditions/datasets',
        'The World Bank: Commodity Price Data (The Pink Sheet): Bloomberg Finance L.P.; Kitco.com; International Monetary Fund, International Financial Statistics; London Bullion Market; Metals Week; Platts Metals Week; Shearson Lehman Brothers, Metal Market Weekly Review; Thomson Reuters Datastream; World Bank. Licence CC BY 4.0. The rand conversion and all transforms are ours.',
        release='2026-12-02', feeds='gold')
    for path, i, title in (('rand-explorer/extracted/dmpr-pdf-2011-2025-lexemes.csv', 'x-dmpr-pdf', 'Pinned extraction of the DMPR 2011-2025 PDFs (pdftotext -layout), with printed lexemes'),
                           ('rand-explorer/extracted/cpi-b1-lexemes.csv', 'x-cpi-b1', 'Pinned extraction of CPIHistory.pdf Table B1, with printed lexemes'),
                           ('rand-explorer/extracted/statement-values.csv', 'x-statements', 'Pinned extraction of the CEF Dec 2025 and DMPR May 2013 values')):
        add(i, 'The Economics of Things (extraction)', title, None, path, 'research folder; independently checked by GPT (537 petrol cells, 562 CPI values)', None, None, feeds='build input')
    return S


# ---------------------------------------------------------------- flags
FLAG_KINDS = {'confirmed-correction', 'suspected-source-error', 'definition-break', 'product-transition', 'incomplete-month'}
SERIES_IDS = {'p93', 'p95', 'cpi', 'usdzar', 'gold'}


def flags_list():
    return [
        {'id': 'F1', 'month': '2000-05', 'series': 'p93', 'kind': 'product-transition', 'published': None, 'corrected': None, 'evidence': ['dmpr-html-2000'],
         'note': 'From May 2000 the main line uses unleaded 93 (Reef/Inland 93 ULP); before that, leaded 93. A linked product history, not one product throughout.'},
        {'id': 'F2', 'month': '2009-01', 'series': 'cpi', 'kind': 'definition-break', 'published': None, 'corrected': None, 'evidence': ['statssa-cpihistory'],
         'note': 'CPI covers primary urban areas up to Dec 2008 and all urban areas from Jan 2009; Stats SA links the two in Table B1.'},
        {'id': 'F3', 'month': '2025-06', 'series': 'gold', 'kind': 'definition-break', 'published': None, 'corrected': None, 'evidence': ['wb-cmo-2026-12'],
         'note': 'World Bank gold: London afternoon fixing, average of daily rates, to May 2025; spot average of daily rates from June 2025. The workbook does not name the provider of the later spot averages.'},
        {'id': 'F4', 'month': '2013-05', 'series': 'p93', 'kind': 'confirmed-correction', 'published': '1124.00', 'corrected': '1224.00', 'evidence': ['dmpr-pdf-2013', 'dmpr-stmt-2013-05'],
         'evidence_locators': {'dmpr-stmt-2013-05': 'Gauteng price composition for 01/05/2013 to 04/06/2013, row "Retail Price", column "Petrol 93 ULP & LRP": 1,224.00'},
         'note': "The department's 2013 annual table prints 1124; its dated statement for 1 May to 4 June 2013 gives 1224 (a 73 c/l cut from April's 1297). We use 1224."},
        {'id': 'F5', 'month': '2011-01', 'series': 'p95', 'kind': 'confirmed-correction', 'published': '858.00', 'corrected': '873.00', 'evidence': ['dmpr-pdf-2011', 'dmpr-stmt-2013-05'],
         'evidence_locators': {'dmpr-stmt-2013-05': '"Statistics of price changes", row 05-Jan-11, Gauteng 95: 873.00'},
         'note': "The 2011 annual table prints inland 95 as 858, the same as inland 93; the department's price-change statistics list Gauteng 95 at 873 from 5 Jan 2011. We use 873."},
        {'id': 'F6', 'month': '2007-04', 'series': 'p95', 'kind': 'confirmed-correction', 'published': '643.00', 'corrected': '667.00', 'evidence': ['dmpr-html-2007', 'govza-stmt-2007-05'],
         'evidence_locators': {'govza-stmt-2007-05': 'price history list, row "4-Apr-07": Petrol 95 ULP Gauteng 667.00 (Coast 643.00)'},
         'note': 'The 2007 archive table prints Coast 95 667 and Inland 95 643; the dated government statement lists 4 Apr 2007 Gauteng 95 667 and Coast 95 643, so the archive columns are reversed. We use 667.'},
        {'id': 'F7', 'month': '2016-11', 'series': 'p95', 'kind': 'suspected-source-error', 'published': '1257.00', 'corrected': None, 'evidence': ['dmpr-pdf-2016'],
         'note': 'The 2016 table prints Coast 95 1305 above Inland 95 1257 (the paraffin columns are reversed in the same row). Unconfirmed: shown as published, flagged.'},
        {'id': 'F8', 'month': '2020-05', 'series': 'p95', 'kind': 'suspected-source-error', 'published': '1222.00', 'corrected': None, 'evidence': ['dmpr-pdf-2020'],
         'note': 'The 2020 table prints Coast 95 1252 above Inland 95 1222. Unconfirmed: shown as published, flagged.'},
        {'id': 'F9', 'month': '2026-12', 'series': 'usdzar', 'kind': 'incomplete-month', 'published': None, 'corrected': None, 'evidence': ['ecb-hist'],
         'note': 'December 2026 was still in progress at the vintage cutoff (fixings to 4 Dec 2026). Shown for context, excluded from window statistics.'},
    ]


# ---------------------------------------------------------------- assemble
def pet_locator(src, k, label, eff):
    if src == 'cef-2025-12':
        return 'p. 2, Gauteng price structure, row "Retail Price", column "%s"' % ('Petrol 93 ULP & LRP' if '93' in label else 'Petrol 95 ULP')
    if src == 'dmpr-zip-2026-12':
        return 'DOCX table, row %s, column "%s"' % (MNAME[int(k[5:]) - 1], label.split(' / ')[-1])
    if src.startswith('dmpr-pdf'):
        return 'page 1, row %s, column "%s"' % (MNAME[int(k[5:]) - 1], label)
    if src == 'dmpr-html-1999':
        return 'table row dated %s, column "REEF 93" (leaded)' % eff
    return 'table row %s%s, column "%s"' % (mlabel(k), (' (effective %s)' % eff) if eff else '', label)


def load_inputs(root):
    files = {}
    for p, h in PIN.items():
        fp = os.path.join(root, p)
        need(os.path.isfile(fp), 'missing input ' + p)
        b = open(fp, 'rb').read()
        need(sha(b) == h, 'hash mismatch ' + p)
        files[p] = b
    pins = json.load(open(os.path.join(HERE, 'rand_slice1_extraction_pins.json')))
    for p in EXTRACTED:
        fp = os.path.join(root, p)
        need(os.path.isfile(fp), 'missing extraction ' + p)
        b = open(fp, 'rb').read()
        need(sha(b) == pins[p], 'hash mismatch ' + p)
        EXTRACTED[p] = pins[p]
        files[p] = b
    fp = os.path.join(root, EXTRACT_SCRIPT)
    need(os.path.isfile(fp), 'missing extraction script ' + EXTRACT_SCRIPT)
    need(sha(open(fp, 'rb').read()) == pins[EXTRACT_SCRIPT], 'hash mismatch ' + EXTRACT_SCRIPT)
    return files


REQUIRE_PDFTOTEXT = False
RD_POLICY = ('The three pinned extraction files and the extraction script are hash-checked on every build. Re-deriving the extraction '
             'files from the PDFs with pdftotext is an optional check; when it runs it must match byte for byte, and its outcome is recorded '
             'in the build log, not in these files. The independent check of 537 petrol cells and 562 CPI values is in the research record.')


def rederive_pdf(root, files):
    """If pdftotext exists, re-run the pinned (hash-checked) extraction script in a temp dir and require identical CSVs.
    Returns a log line only; nothing served depends on it."""
    if not shutil.which('pdftotext'):
        need(not REQUIRE_PDFTOTEXT, 'pdftotext required (--require-pdftotext) but not found on PATH')
        return 'PDF re-derivation: NOT RUN (pdftotext not on PATH); pinned extraction and script hashes verified'
    script = os.path.join(root, EXTRACT_SCRIPT)
    tmp = tempfile.mkdtemp(prefix='rand-x-')
    try:
        os.makedirs(os.path.join(tmp, 'rand-explorer'), exist_ok=True)
        for p in list(PIN):
            if p.endswith('.pdf'):
                d = os.path.join(tmp, os.path.dirname(p)); os.makedirs(d, exist_ok=True)
                shutil.copyfile(os.path.join(root, p), os.path.join(tmp, p))
        subprocess.run([sys.executable, script], cwd=tmp, check=True, capture_output=True)
        for p in EXTRACTED:
            need(open(os.path.join(tmp, p), 'rb').read() == files[p], 'pdftotext re-derivation differs: ' + p)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    v = subprocess.run(['pdftotext', '-v'], capture_output=True, text=True)
    ver = (v.stderr or v.stdout).strip().splitlines()[0] if (v.stderr or v.stdout).strip() else 'unknown version'
    return 'PDF re-derivation: RAN, identical (3 files) with %s' % ver


def assemble(root):
    files = load_inputs(root)
    rd = rederive_pdf(root, files)
    html_files = {'1999': files[R + 'dmpr/DMPR-hist-petrol-1990-1999.html']}
    for y in range(2000, 2011):
        html_files[str(y)] = files[R + 'dmpr/DMPR-historyprice%d.html' % y]
    pet = parse_dmpr_html(html_files)
    # PDFs via pinned lexemes
    lx = list(csv.DictReader(io.StringIO(files['rand-explorer/extracted/dmpr-pdf-2011-2025-lexemes.csv'].decode())))
    need(len(lx) == 537, 'pdf cell count %d' % len(lx))
    cells = {}
    for r in lx:
        k = '%s-%02d' % (r['year'], int(r['month']))
        need((k, r['column']) not in cells, 'duplicate cell')
        need(canon(r['lexeme']) == r['canonical'], 'canonical mismatch %s' % r)
        cells[(k, r['column'])] = r['lexeme']
    for k in mrange('2011-01', '2025-11'):
        y = k[:4]
        src = 'dmpr-pdf-%s' % y
        pet[k] = {'p93': (cells[(k, 'inland93')], 'Leaded Replacement Petrol, Inland 93', None, src),
                  'p95': (cells[(k, 'inland95')], 'Inland 95', None, src)}
    st = {r['id']: r for r in csv.DictReader(io.StringIO(files['rand-explorer/extracted/statement-values.csv'].decode()))}
    need(set(st) == {'cef-2025-12/p95', 'cef-2025-12/p93', 'dmpr-stmt-2013-05/p93', 'dmpr-stmt-2013-05/p95-2011-01'}, 'statement ids')
    pet['2025-12'] = {'p93': (st['cef-2025-12/p93']['lexeme'], 'Petrol 93 ULP & LRP (Gauteng)', '2025-12-03', 'cef-2025-12'),
                      'p95': (st['cef-2025-12/p95']['lexeme'], 'Petrol 95 ULP (Gauteng)', '2025-12-03', 'cef-2025-12')}
    pet.update(parse_docx_2026(files[R + 'dmpr/Fuel_Prices_December_2026.zip']))
    cpi = {}
    for r in csv.DictReader(io.StringIO(files['rand-explorer/extracted/cpi-b1-lexemes.csv'].decode())):
        need(r['month'] not in cpi and r['lexeme'].replace(',', '.') == r['canonical'], 'cpi row')
        need(Decimal(r['canonical']) > 0, 'cpi non-positive')
        cpi[r['month']] = (r['lexeme'], r['canonical'])
    need(min(cpi) == '1980-01' and max(cpi) == '2026-10' and len(cpi) == 562, 'cpi coverage')
    fx = ecb(files['fuel-programme/sources/ecb/ECB-eurofxref-hist.zip'])
    gold = wb_gold(files['fuel-programme/sources/worldbank/WB-CMO-Historical-Data-Monthly.xlsx'])
    gz = files[R + 'govza/govza-fuel-price-adjustment-2-May-2007-25-Apr-2007.html'].decode('utf-8', 'replace')
    gzt = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', gz)))
    m = re.search(r'4-Apr-07\s*\*\s*Petrol 95 ULP: Gauteng SA c/l - Coast SA c/l:\s*([\d.]+)\s*-\s*([\d.]+)', gzt)
    need(m and m.group(1) == '667.00' and m.group(2) == '643.00', 'gov.za 2007 statement value')
    corr_src = {'F4': st['dmpr-stmt-2013-05/p93']['canonical'], 'F5': st['dmpr-stmt-2013-05/p95-2011-01']['canonical'], 'F6': '667.00'}

    series = []
    for k in MONTHS:
        rec = {'month': k}
        p = pet.get(k, {})
        for g in ('p93', 'p95'):
            if g in p and k >= '1999-01':
                lex, label, eff, src = p[g]
                c = canon(lex)
                rec[g] = {'published': c, 'lexeme': lex if lex != c else None, 'source': src, 'printed_label': label,
                          'product': ('leaded-93' if 'leaded' in label and 'unleaded' not in label else '93-ulp-lrp-shared') if g == 'p93' else '95-ulp',
                          'effective_from': eff, 'release_date': '2025-11-28' if src == 'cef-2025-12' else None,
                          'locator': pet_locator(src, k, label, eff), 'status': 'complete'}
            else:
                rec[g] = {'published': None, 'status': 'out-of-coverage'}
        if k in cpi:
            lex, c = cpi[k]
            rec['cpi'] = {'published': c, 'lexeme': lex, 'source': 'statssa-cpihistory',
                          'locator': 'page 1, Table B1, row %s, column %s' % (k[:4], MNAME[int(k[5:]) - 1]),
                          'geography': 'primary-urban' if k <= '2008-12' else 'all-urban', 'status': 'complete'}
        else:
            rec['cpi'] = {'published': None, 'status': 'not-yet-published'}
        if k in fx:
            f = fx[k]
            st_ = 'incomplete' if k == CUTOFF['ecb'][:7] else 'complete'
            rec['usdzar'] = {'mean': f['mean'], 'last': f['last'], 'last_date': f['last_date'], 'days': f['days'],
                             'missing_dates': f['missing'], 'source': 'ecb-hist', 'status': st_,
                             'locator': 'eurofxref-hist.csv, the %d rows dated %s to %s with both USD and ZAR' % (f['days'], f['first_date'], f['last_date'])}
        else:
            rec['usdzar'] = {'mean': None, 'status': 'out-of-coverage'}
        if k in gold:
            lex, c = gold[k]
            rec['gold'] = {'usd': c, 'source': 'wb-cmo-2026-12', 'segment': 'spot-average-daily' if k >= '2025-06' else 'london-pm-fixing-average',
                           'locator': 'sheet "Monthly Prices", row %sM%s, column BR ("Gold", "($/troy oz)")' % (k[:4], k[5:]), 'status': 'complete'}
        else:
            rec['gold'] = {'usd': None, 'status': 'not-yet-published'}
        series.append(rec)
    S = {r['month']: r for r in series}
    # coverage assertions
    common = [k for k in MONTHS if all(S[k][s]['status'] == 'complete' for s in ('p93', 'cpi', 'usdzar', 'gold'))]
    need(common == mrange(*COMMON), 'common window %s..%s (%d)' % (common[0], common[-1], len(common)))
    p95m = [k for k in mrange(*COMMON) if S[k]['p95']['status'] == 'complete']
    need(p95m == mrange(P95_START, COMMON[1]), 'p95 coverage')
    need(S['2026-12']['usdzar']['status'] == 'incomplete', 'ECB 2026-12 must be incomplete')
    need(all(S[k]['cpi']['status'] == 'complete' for k in mrange('1998-01', '1998-12')), 'CPI 1998 support')
    # flags
    flags = flags_list()
    src_ids = {s['id'] for s in sources_list()}
    seen = set()
    for f in flags:
        need(f['kind'] in FLAG_KINDS and f['series'] in SERIES_IDS, 'flag kind/series ' + f['id'])
        need(f['evidence'] and all(e in src_ids for e in f['evidence']), 'flag evidence ' + f['id'])
        need(f['month'] in S, 'flag month ' + f['id'])
        if f['kind'] in ('confirmed-correction', 'suspected-source-error'):
            key = (f['month'], f['series'])
            need(key not in seen, 'duplicate correction ' + f['id'])
            seen.add(key)
            need(S[f['month']][f['series']]['published'] == f['published'], 'published mismatch ' + f['id'])
        if f['kind'] == 'confirmed-correction':
            need(f['corrected'] == corr_src[f['id']], 'correction value vs primary source ' + f['id'])
            el_ = f.get('evidence_locators') or {}
            need(el_ and all(k in f['evidence'] for k in el_), 'correction evidence locator ' + f['id'])
    for r in series:
        for s in ('p93', 'p95', 'cpi'):
            if r[s].get('source'):
                need(r[s]['source'] in src_ids, 'unknown source ' + r[s]['source'])
    return series, flags, rd, fx


# ---------------------------------------------------------------- calculations shared with the page (floats, same order as explorer.js)
def used(rec, s, flags):
    for f in flags:
        if f['kind'] == 'confirmed-correction' and f['month'] == rec['month'] and f['series'] == s:
            return float(f['corrected'])
    v = rec[s].get('published')
    return float(v) if v is not None else None


def gold_zar(rec):
    if rec['gold']['usd'] is None or rec['usdzar'].get('mean') is None:
        return None
    return float(rec['gold']['usd']) * float(rec['usdzar']['mean'])


def deps_flags(flags, inputs, spans):
    """Dependency rule (spec 02 s7), shared with explorer.js: a figure carries every flag on each (series, month) input it uses,
    plus every definition break or product transition of a series strictly after a and at or before b for each (series, a, b) span."""
    out = []
    for f in flags:
        hit = (f['series'], f['month']) in inputs or any(f['kind'] in ('definition-break', 'product-transition') and f['series'] == sr and a < f['month'] <= b
                                                         for sr, a, b in spans)
        if hit:
            out.append(f)
    return out


def max_drawdown(vals):
    """vals: list of (month, value). Spec 02 / addendum 01.2 D1."""
    best, pk = None, 0
    for i, (_, x) in enumerate(vals):
        if x > vals[pk][1]:
            pk = i
        d = x / vals[pk][1] - 1
        if best is None or d < best[0]:
            best = (d, i, pk)
    d, t, p = best
    if d == 0:
        return None
    rec = next((r for r in range(t + 1, len(vals)) if vals[r][1] >= vals[p][1]), None)
    return {'pct': d * 100, 'peak': vals[p][0], 'trough': vals[t][0], 'recovery': vals[rec][0] if rec is not None else None,
            'pt': t - p, 'tr': (rec - t) if rec is not None else None, 'pr': (rec - p) if rec is not None else None}


# ---------------------------------------------------------------- page writing
CSSV = '202612083'
STARTS = None
def page(title, promise, body, current=True, desc='', depth=2):
    return _page(title, promise, body, current, desc, '../' * depth)


def _page(title, promise, body, current, desc, up):
    head = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&amp;family=IBM+Plex+Mono:wght@400;500&amp;display=swap">\n'
            '<link rel="stylesheet" href="{up}style.css?v=202612041321">\n<link rel="stylesheet" href="{up}rand/rand.css?v={v}">\n'
            '<link rel="icon" href="{up}assets/brand/favicon.ico" sizes="16x16 32x32 48x48">\n'
            '<link rel="icon" href="{up}assets/brand/eot-mark-small.svg" type="image/svg+xml">\n'
            '<title>The Economics of Things — {t}</title>\n<meta name="description" content="{d}">\n</head>\n<body class="module">\n'
            '<header class="top">\n  <h1><a href="{up}index.html"><img class="brand-mark" src="{up}assets/brand/eot-mark.svg" width="32" height="32" alt="">The Economics of Things</a></h1>\n'
            '  <div class="promise">{p}</div>\n  <nav aria-label="Pages"><a href="{up}index.html">Home</a><a href="{up}petrol.html">Petrol</a><a href="{up}fuel/index.html">Fuel</a>'
            '<a href="{up}rand/index.html"{cur}>Rand</a><a href="{up}sources.html">Sources</a></nav>\n</header>\n<main>\n')
    head = head.format(up=up, v=CSSV, t=html.escape(title), d=html.escape(desc, quote=True), p=html.escape(promise), cur=' aria-current="page"' if current else '')
    return head + body + ('</main>\n<footer>The Economics of Things · sister site of <a href="https://theonetheonlythechad.github.io/mother-earth/">Mother Earth</a> · code under AGPL-3.0</footer>\n</body>\n</html>\n')


def e(s):
    return html.escape('' if s is None else str(s), quote=True)


def src_link(sid, sources):
    return '<a href="../provenance.html#%s">%s</a>' % (e(sid), e(sid))


def build_pages(series, flags, sources_l, rd):
    sources = {s['id']: s for s in sources_l}
    S = {r['month']: r for r in series}
    fl_by = {}
    for f in flags:
        fl_by.setdefault((f['month'], f['series']), []).append(f)
    out = {}
    basis = ('usdzar.mean is the arithmetic mean of daily ZAR-per-USD cross rates (ZAR per EUR ÷ USD per EUR on paired ECB fixing dates), '
             'rounded half-even to 8 decimals; charts and statistics use gold USD × that mean unrounded; the 2-decimal rand gold column is a display/export value.')
    win = mrange(*COMMON)

    def tbl(caption, head, rows, cls=''):
        h = ''.join('<th scope="col"%s>%s</th>' % (' class="n"' if n else '', e(t)) for t, n in head)
        b = ''.join('<tr>' + ''.join(r) + '</tr>' for r in rows)
        return ('<div class="scroll" tabindex="0" role="region" aria-label="%s"><table%s><caption>%s</caption><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
                % (e(caption), ' class="%s"' % cls if cls else '', e(caption), h, b))

    def flagtxt(m, s):
        return '; '.join('%s %s' % (f['id'], f['kind']) for f in fl_by.get((m, s), []))

    tables, csvs = {}, {}
    # --- petrol tables
    for g, unit, title in (('p93', 'c/l', 'Petrol 93, inland (Gauteng): regulated retail price'), ('p95', 'c/l', 'Petrol 95, inland (Gauteng): regulated retail price')):
        rows, crow = [], []
        for r in series:
            o = r[g]
            if o['status'] == 'out-of-coverage':
                continue
            u = used(r, g, flags)
            fl = fl_by.get((r['month'], g), [])
            corr = [f for f in fl if f['kind'] == 'confirmed-correction']
            expl = ' '.join(f['note'] for f in fl)
            rows.append(['<th scope="row">%s</th>' % e(r['month']), '<td class="n">%s</td>' % e(o['published']), '<td>%s</td>' % e(o.get('lexeme') or ''),
                         '<td class="n">%s</td>' % e(corr[0]['corrected'] if corr else 'none (used = published)'), '<td class="n"><b>%s</b></td>' % e('%.2f' % u),
                         '<td>%s</td>' % e(o['printed_label']), '<td>%s<br><span class="dim">%s</span></td>' % (src_link(o['source'], sources), e(o['locator'])),
                         '<td>%s</td>' % e(o.get('effective_from') or ''), '<td>%s%s</td>' % (e(flagtxt(r['month'], g)), ('<br><span class="dim">%s</span>' % e(expl)) if expl else '')])
            crow.append([r['month'], o['published'], o.get('lexeme') or '', corr[0]['corrected'] if corr else 'none (used = published)', '%.2f' % u, unit, o['printed_label'], o['product'],
                         o['source'], o['locator'], o.get('effective_from') or '', o.get('release_date') or '', flagtxt(r['month'], g), o['status']])
        tables[g] = (title, tbl(title + ' (' + unit + ')', [('Month', 0), ('Published', 1), ('Printed as', 0), ('Correction', 1), ('Used', 1), ('Printed column', 0), ('Source', 0), ('Effective from', 0), ('Flags', 0)], rows, 'wide'))
        csvs[g] = (['month', 'published', 'printed_lexeme', 'correction', 'used', 'unit', 'printed_column_label', 'harmonised_product', 'source_id', 'source_locator', 'effective_from', 'release_date', 'flags', 'status'], crow)
    NOCORR = 'none (used = published)'

    def srccell(sid, loc):
        return '%s<br><span class="dim">%s</span>' % (src_link(sid, sources), e(loc))

    def flagcell(fs):
        return (e('; '.join('%s %s' % (f['id'], f['kind']) for f in fs)) + ''.join('<br><span class="dim">%s</span>' % e(f['note']) for f in fs)) if fs else ''

    def flagcsv(fs):
        return '; '.join('%s %s' % (f['id'], f['kind']) for f in fs)
    # --- CPI (inputs of the YoY figure: B1(t-12) and B1(t); breaks inside (t-12, t])
    rows, crow = [], []
    for r in series:
        o, m = r['cpi'], r['month']
        if o['status'] != 'complete':
            rows.append(['<th scope="row">%s</th>' % e(m)] + ['<td></td>'] * 8 + ['<td>%s</td>' % e(o['status'])])
            crow.append([m, '', '', '', '', 'index (Dec 2024 = 100)', '', '', '', 'statssa-cpihistory', '', '', o['status']])
            continue
        pm = '%d-%s' % (int(m[:4]) - 1, m[5:])
        prev = S.get(pm)
        has = prev is not None and prev['cpi'].get('published') is not None
        yoy = (float(o['published']) / float(prev['cpi']['published']) - 1) * 100 if has else None
        fs = deps_flags(flags, [('cpi', m)] + ([('cpi', pm)] if has else []), [('cpi', pm, m)] if has else [])
        rows.append(['<th scope="row">%s</th>' % e(m), '<td class="n">%s</td>' % e(o['published']), '<td>%s</td>' % e(o['lexeme']), '<td>%s</td>' % e(NOCORR),
                     '<td class="n"><b>%s</b></td>' % e(o['published']), '<td>%s</td>' % e(o['geography']),
                     '<td class="n">%s</td>' % e(pct(yoy) if yoy is not None else '—'), '<td>%s</td>' % srccell('statssa-cpihistory', o['locator']),
                     '<td>%s</td>' % flagcell(fs), '<td>%s</td>' % e(o['status'])])
        crow.append([m, o['published'], o['lexeme'], NOCORR, o['published'], 'index (Dec 2024 = 100)', o['geography'], '' if yoy is None else fmt(yoy, 1),
                     ('B1 %s and %s' % (pm, m)) if has else '', 'statssa-cpihistory', o['locator'], flagcsv(fs), o['status']])
    tables['cpi'] = ('CPI headline index (Stats SA Table B1, Dec 2024 = 100)', tbl('CPI headline index, Dec 2024 = 100. Year-on-year: our calculation from B1 (it carries the flags of both months it uses and of any break between them); official rates are Stats SA Table B2 (rounding differences possible).',
                     [('Month', 0), ('Published', 1), ('Printed as', 0), ('Correction', 0), ('Used', 1), ('Geography', 0), ('Year on year', 1), ('Source', 0), ('Flags', 0), ('Status', 0)], rows, 'wide'))
    csvs['cpi'] = (['month', 'published', 'printed_lexeme', 'correction', 'used', 'unit', 'geography', 'yoy_pct_our_calculation', 'yoy_inputs', 'source_id', 'source_locator', 'flags', 'status'], crow)
    # --- USD/ZAR (our calculation from published daily rates)
    rows, crow = [], []
    for r in series:
        o, m = r['usdzar'], r['month']
        if o['status'] == 'out-of-coverage':
            continue
        fs = deps_flags(flags, [('usdzar', m)], [])
        rows.append(['<th scope="row">%s</th>' % e(m), '<td class="n"><b>%s</b></td>' % e(o['mean']), '<td class="n">%s</td>' % e(o['last']), '<td>%s</td>' % e(o['last_date']),
                     '<td class="n">%s</td>' % e(o['days']), '<td>%s</td>' % e(', '.join(o['missing_dates']) or '—'), '<td>%s</td>' % e('none'),
                     '<td>%s</td>' % srccell('ecb-hist', o['locator']), '<td>%s</td>' % flagcell(fs), '<td>%s</td>' % e(o['status'])])
        crow.append([m, o['mean'], o['last'], o['last_date'], o['days'], ' '.join(o['missing_dates']), 'none', o['mean'], 'ZAR per USD',
                     'our calculation from published ECB daily reference rates', 'ecb-hist', o['locator'], flagcsv(fs), o['status']])
    tables['usdzar'] = ('Rand per US dollar (from ECB reference rates)', tbl('ZAR per USD: monthly mean of daily cross rates (our calculation from published ECB daily rates; this mean is the value used), 8 decimals', [('Month', 0), ('Mean (used)', 1), ('Last fixing', 1), ('Last date', 0), ('Days', 1), ('Dates with a rate missing', 0), ('Correction', 0), ('Source', 0), ('Flags', 0), ('Status', 0)], rows, 'wide'))
    csvs['usdzar'] = (['month', 'zar_per_usd_mean_8dp', 'zar_per_usd_last', 'last_date', 'paired_days', 'missing_rate_dates', 'correction', 'used', 'unit', 'evidence', 'source_id', 'source_locator', 'flags', 'status'], crow)
    # --- gold (USD published; rand proxy = our calculation from gold(t) and usdzar(t))
    rows, crow = [], []
    for r in series:
        o, m = r['gold'], r['month']
        if o['status'] != 'complete':
            continue
        fx_ = r['usdzar']
        has = fx_.get('mean') is not None
        gz2 = str((Decimal(o['usd']) * Decimal(fx_['mean'])).quantize(Decimal('0.01'), rounding=ROUND_HALF_EVEN)) if has else ''
        fs = deps_flags(flags, [('gold', m)] + ([('usdzar', m)] if has else []), [])
        note = '' if has and fx_['status'] == 'complete' else ('FX month %s' % fx_['status'] if has else 'no FX for this month: no rand proxy')
        rows.append(['<th scope="row">%s</th>' % e(m), '<td class="n">%s</td>' % e(o['usd']), '<td>%s</td>' % e(NOCORR), '<td class="n"><b>%s</b></td>' % e(o['usd']),
                     '<td>%s</td>' % e(o['segment']), '<td>%s</td>' % srccell('wb-cmo-2026-12', o['locator']),
                     '<td class="n">%s</td>' % e(fx_['mean'] if has else '—'), '<td>%s</td>' % (srccell('ecb-hist', fx_['locator']) if has else ''),
                     '<td class="n">%s</td>' % e(gz2 or '—'), '<td>%s</td>' % flagcell(fs), '<td>%s</td>' % e((o['status'] + ('; ' + note if note else '')))])
        crow.append([m, o['usd'], NOCORR, o['usd'], 'USD per troy ounce', o['segment'], 'wb-cmo-2026-12', o['locator'], fx_['mean'] if has else '',
                     'ecb-hist' if has else '', fx_['locator'] if has else '', gz2, 'ZAR per troy ounce (proxy)',
                     'gold_usd x usdzar.mean (unrounded) rounded half-even to 0.01; charts and statistics use the unrounded product', flagcsv(fs), o['status'] + ('; ' + note if note else '')])
    tables['gold'] = ('Gold: World Bank monthly average (USD/oz) and rand proxy', tbl('Gold, USD per troy ounce (World Bank, published) and our rand proxy (approximation: USD price × monthly mean ZAR per USD; it carries the flags of both inputs)', [('Month', 0), ('Published USD/oz', 1), ('Correction', 0), ('Used USD/oz', 1), ('Definition segment', 0), ('Gold source', 0), ('ZAR/USD used', 1), ('FX source', 0), ('Rand/oz (proxy, 2 dp)', 1), ('Flags', 0), ('Status', 0)], rows, 'wide'))
    csvs['gold'] = (['month', 'gold_usd_published', 'correction', 'gold_usd_used', 'gold_unit', 'segment', 'gold_source_id', 'gold_source_locator', 'zar_per_usd_used', 'fx_source_id', 'fx_source_locator', 'gold_zar_proxy_2dp_export', 'proxy_unit', 'calculation_basis', 'flags', 'status'], crow)

    for k, (title, t) in tables.items():
        intro = {'p93': 'The department publishes one regulated Gauteng (inland) price for 93 octane. Before May 2000 the column is leaded 93; from May 2000 unleaded 93; from 2011 the tables print it under "Leaded Replacement Petrol, Inland 93", the price shared by 93 ULP and LRP (see the explorer page for the basis). "Used" equals "Published" except where a dated official statement confirms a correction.',
                 'p95': 'Inland (Gauteng) 95 from January 2006, the first year the selected annual tables print it. "Used" equals "Published" except where a dated official statement confirms a correction; two unconfirmed anomalies are shown as published and flagged.',
                 'cpi': 'Headline consumer price index from Stats SA\'s CPI history Table B1: primary urban areas to Dec 2008, all urban areas from Jan 2009, linked by Stats SA. 1998 is shown so that 1999 year-on-year rates can be calculated.',
                 'usdzar': 'Our calculation from ECB euro reference rates: on each date with both rates, ZAR per USD = ZAR per EUR ÷ USD per EUR; the monthly mean averages those daily cross rates. The ECB rates are set around 14:10 CET and published around 16:00 CET; they are reference rates, not trading prices.',
                 'gold': 'World Bank Pink Sheet monthly gold price: London afternoon fixing average to May 2025, spot average of daily rates from June 2025 (provider not named in the workbook). The rand figure is our approximation: monthly average USD price × monthly mean ZAR per USD. It is not a price paid by a South African buyer (no premiums, VAT where it applies, spreads or storage).'}[k]
        fk = [f for f in flags if f['series'] == k]
        fnote = ('<ul class="notes">' + ''.join('<li><b>%s, %s</b> (%s): %s</li>' % (e(f['id']), e(mlabel(f['month'])), e(f['kind'].replace('-', ' ')), e(f['note'])) for f in fk) + '</ul>') if fk else ''
        body = ('<p class="kicker">Vintage <code>%s</code> · <a href="../index.html">back to the explorer</a> · <a href="%s.csv">CSV</a> · <a href="../provenance.html">provenance</a></p>'
                '<h2 class="pagetitle">%s</h2><p>%s</p>%s<p class="dim">%s</p>%s') % (VINTAGE, k, e(title), e(intro), fnote, e(basis) if k in ('usdzar', 'gold') else '', t)
        out['t/%s.html' % k] = page(title, 'The rand through time', body, False, title, depth=2)
        buf = io.StringIO()
        buf.write('# The Economics of Things, rand explorer, vintage %s. %s\n' % (VINTAGE, basis if k in ('usdzar', 'gold') else 'Values as published; "used" applies confirmed corrections from flags.json.'))
        w = csv.writer(buf, lineterminator='\n')
        w.writerow(csvs[k][0]); w.writerows(csvs[k][1])
        out['t/%s.csv' % k] = buf.getvalue()
    return out


def static_summary(series, flags):
    S = {r['month']: r for r in series}
    s, t, b = COMMON[0], COMMON[1], BASE_DEFAULT
    cb, cs, ct = float(S[b]['cpi']['published']), float(S[s]['cpi']['published']), float(S[t]['cpi']['published'])

    def row(name, unit, xs, xt, dp, mdd_series=None, dd_word=None, flagnote='', deflate=True):
        nom = (xt / xs - 1) * 100
        rs, rt = xs * cb / cs, xt * cb / ct
        real = (rt / rs - 1) * 100 if deflate else None
        mdd = ''
        if mdd_series:
            d = max_drawdown(mdd_series)
            if d:
                mdd = '%s %s (%s → %s), %s' % (dd_word, pct(d['pct']), mlabel(d['peak']), mlabel(d['trough']),
                                                 ('recovered %s' % mlabel(d['recovery'])) if d['recovery'] else 'not recovered as of %s' % mlabel(t))
        return ('<tr><th scope="row">%s</th><td class="n">%s</td><td class="n">%s</td><td class="n">%s</td><td class="n">%s</td><td>%s%s</td></tr>'
                % (e(name), e(fmt(xs, dp) + ' ' + unit), e(fmt(xt, dp) + ' ' + unit), e(('+' if nom > 0 else '') + pct(nom)), e((('+' if real > 0 else '') + pct(real)) if real is not None else 'not adjusted (not a rand price)'), e(mdd), e(flagnote)))
    w = mrange(s, t)
    p = [(m, used(S[m], 'p93', flags)) for m in w]
    gz = [(m, gold_zar(S[m])) for m in w]
    fx = [(m, float(S[m]['usdzar']['mean'])) for m in w]
    gzr = [(m, v * cb / float(S[m]['cpi']['published'])) for m, v in gz]
    rows = [row('Petrol 93, inland', 'c/l', p[0][1], p[-1][1], 2, None, '', ' Flags: F1 (leaded to unleaded, May 2000), F4 (May 2013 correction used), F2 (real figures cross the 2009 CPI change).'),
            row('Gold, rand per ounce (proxy)', 'R/oz', gz[0][1], gz[-1][1], 0, gzr, 'Largest fall in real terms:', ' Flags: F3 (gold definition change, Jun 2025), F2.'),
            row('Rand per US dollar', 'ZAR/USD', fx[0][1], fx[-1][1], 4, None, '', 'Monthly mean of ECB cross rates (our calculation).', deflate=False),
            ]
    def realgold(a):
        return (gold_zar(S[t]) * cb / ct) / (gold_zar(S[a]) * cb / float(S[a]['cpi']['published'])) * 100 - 100
    global STARTS
    STARTS = ('Start dates matter. The same rand gold proxy, measured to October 2026 in October 2026 rand, changed by %s from January 2009 '
              'and by %s from August 2020. The explorer lets you choose the start.' % (pct(realgold('2009-01')), pct(realgold('2020-08'))))
    cpi_change = (ct / cs - 1) * 100
    return ('<div class="scroll" tabindex="0" role="region" aria-label="Summary"><table class="wide"><caption>Jan 1999 to Oct 2026 (common window). Real = CPI-adjusted to Oct 2026 rand. '
            'Over the same period the CPI index rose %s (Table B1: %s to %s).</caption><thead><tr><th scope="col">Series</th><th scope="col" class="n">Jan 1999</th><th scope="col" class="n">Oct 2026</th>'
            '<th scope="col" class="n">Nominal change</th><th scope="col" class="n">Real change</th><th scope="col">Path and flags</th></tr></thead><tbody>%s</tbody></table></div>'
            % (e(pct(cpi_change)), e(S[s]['cpi']['published']), e(S[t]['cpi']['published']), ''.join(rows)))


def build(root):
    series, flags, rd, fx = assemble(root)
    sources_l = sources_list()
    out = build_pages(series, flags, sources_l, rd)
    explorer = open(os.path.join(HERE, 'rand_explorer.src.js'), 'rb').read()
    css = open(os.path.join(HERE, 'rand.src.css'), 'rb').read()
    J = lambda o: json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n'
    data = {'data/series.json': J({'vintage': VINTAGE, 'months': series}),
            'data/flags.json': J({'vintage': VINTAGE, 'flags': flags}),
            'data/sources.json': J({'vintage': VINTAGE, 'sources': sources_l})}
    flags_rows = ''.join('<tr><th scope="row" id="%s">%s</th><td>%s</td><td>%s</td><td>%s</td><td class="n">%s</td><td class="n">%s</td><td>%s</td><td>%s</td></tr>'
                         % (e(f['id']), e(f['id']), e(f['month']), e(f['series']), e(f['kind']), e(f['published'] or ''), e(f['corrected'] or ''),
                            ', '.join('<a href="provenance.html#%s">%s</a>' % (e(x), e(x)) + ((' <span class="dim">(%s)</span>' % e(f['evidence_locators'][x])) if x in (f.get('evidence_locators') or {}) else '') for x in f['evidence']), e(f['note'])) for f in flags)
    flags_tbl = ('<div class="scroll" tabindex="0" role="region" aria-label="Flags and corrections"><table class="wide"><caption>Flags and corrections (the single list used by charts, statistics, tables and CSV)</caption>'
                 '<thead><tr><th scope="col">Id</th><th scope="col">Month</th><th scope="col">Series</th><th scope="col">Kind</th><th scope="col" class="n">Published</th><th scope="col" class="n">Corrected</th><th scope="col">Evidence</th><th scope="col">Note</th></tr></thead><tbody>%s</tbody></table></div>' % flags_rows)
    srows = ''.join('<tr><th scope="row" id="%s">%s</th><td>%s</td><td>%s%s</td><td>%s</td><td><code>%s</code></td><td>%s</td><td>%s</td></tr>'
                    % (e(s['id']), e(s['id']), e(s['publisher']), ('<a href="%s">%s</a>' % (e(s['url']), e(s['title']))) if s['url'] else e(s['title']),
                       (' <span class="dim">(release %s%s)</span>' % (e(s['release_date']), (', effective %s%s' % (e(s['effective_from']), (' to ' + e(s['effective_to'])) if s['effective_to'] else '')) if s['effective_from'] else '')) if s['release_date'] else '',
                       e(s['locator']), e(s['sha256']), ('<a href="%s">terms</a>' % e(s['terms_url'])) if s['terms_url'] else '', e(s['feeds'])) for s in sources_l)
    meta = {'vintage': VINTAGE, 'cutoff': CUTOFF, 'common_window': list(COMMON), 'p95_start': P95_START, 'base_default': BASE_DEFAULT,
            'calculation_basis': 'All transforms use published (or confirmed-corrected) petrol c/l, CPI B1 and gold USD as published, and usdzar.mean (8 dp, half-even) as the FX input, in IEEE double; rounding only at display (half away from zero). The 2-decimal rand gold proxy in tables/CSV is export-only.',
            'pdf_rederivation_policy': RD_POLICY, 'extraction_script': {EXTRACT_SCRIPT: json.load(open(os.path.join(HERE, 'rand_slice1_extraction_pins.json')))[EXTRACT_SCRIPT]}, 'inputs': PIN, 'extractions': {k: v for k, v in EXTRACTED.items()},
            'builder_sha256': sha(open(os.path.abspath(__file__), 'rb').read()), 'explorer_src_sha256': sha(explorer), 'css_src_sha256': sha(css),
            'attribution': {s['id']: s['attribution'] for s in sources_l if s['attribution']}}
    summary = static_summary(series, flags)
    idx = open(os.path.join(HERE, 'rand_index.src.html'), encoding='utf-8').read()
    idx = idx.replace('{{VINTAGE}}', VINTAGE).replace('{{SUMMARY}}', summary).replace('{{STARTS}}', e(STARTS)).replace('{{FLAGS}}', flags_tbl)
    prov = open(os.path.join(HERE, 'rand_provenance.src.html'), encoding='utf-8').read()
    prov = prov.replace('{{VINTAGE}}', VINTAGE).replace('{{SOURCES}}', srows).replace('{{FLAGS}}', flags_tbl).replace('{{RD}}', e(RD_POLICY))
    files = {'index.html': idx, 'provenance.html': prov, 'explorer.js': explorer, 'rand.css': css}
    files.update(out)
    files.update(data)
    man = {}
    for k in sorted(files):
        b = files[k] if isinstance(files[k], bytes) else files[k].encode('utf-8')
        files[k] = b
        man[k] = {'bytes': len(b), 'sha256': sha(b)}
    meta['files'] = man
    files['data/meta.json'] = J(meta).encode('utf-8')
    return files, rd


def write_tree(files, d):
    for k, b in files.items():
        p = os.path.join(d, k)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(b)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--inputs', required=True)
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument('--write', action='store_true')
    g.add_argument('--check', action='store_true')
    g.add_argument('--out')
    a.add_argument('--require-pdftotext', action='store_true', help='fail if pdftotext is not available for the optional re-derivation')
    o = a.parse_args()
    global REQUIRE_PDFTOTEXT
    REQUIRE_PDFTOTEXT = o.require_pdftotext
    try:
        files, rd = build(os.path.abspath(o.inputs))
    except Fail as x:
        print('BUILD FAILED (nothing written): %s' % x)
        return 2
    print(rd)
    target = os.path.join(REPO, 'rand')
    if o.out:
        need_new = not os.path.exists(o.out)
        if not need_new:
            print('BUILD FAILED: --out exists'); return 2
        write_tree(files, o.out)
        print('BUILT %d files into %s' % (len(files), o.out))
        return 0
    tmp = tempfile.mkdtemp(prefix='rand-build-', dir=REPO)
    try:
        write_tree(files, os.path.join(tmp, 'rand'))
        if o.check:
            bad = []
            have = set()
            for dp, dn, fn in os.walk(target):
                for f in fn:
                    have.add(os.path.relpath(os.path.join(dp, f), target).replace(os.sep, '/'))
            for k, b in files.items():
                p = os.path.join(target, k)
                if not os.path.isfile(p) or open(p, 'rb').read() != b:
                    bad.append(k)
            extra = sorted(have - set(files))
            if bad or extra:
                print('CHECK FAILED: %d differ, %d extra: %s %s' % (len(bad), len(extra), bad[:5], extra[:5]))
                return 1
            print('CHECK OK: %d files identical' % len(files))
            return 0
        old = target + '.old-build'
        if os.path.exists(target):
            os.rename(target, old)
        os.rename(os.path.join(tmp, 'rand'), target)
        shutil.rmtree(old, ignore_errors=True)
        print('WROTE rand/: %d files' % len(files))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
