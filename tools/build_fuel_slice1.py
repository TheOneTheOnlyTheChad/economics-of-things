#!/usr/bin/env python3
"""Build the fuel slice-1 preview ("Crude to pump, 2026") from pinned, reviewed research files.

Standard library only. Governing specification: research folder
fuel-programme/CLAUDE-FUEL-SLICE1-SPECIFICATION-01.1-2026-12-04.md read with
CLAUDE-FUEL-SLICE1-CORRECTIONS-01.2-2026-12-04.md and Chad's D-1..D-4
(CLAUDE-FUEL-DECISIONS-D-1-TO-D-4-2026-12-04.md).

  build    python3 tools/build_fuel_slice1.py --inputs RESEARCH_ROOT
  --check  python3 tools/build_fuel_slice1.py --inputs RESEARCH_ROOT --check
           read-only: rebuilds into a temporary directory and compares byte for
           byte with the committed copies; exits 1 on any difference.

Writes under fuel/: index.html, provenance.html, events*.html, fx/<CUR>.html and .csv, t/<series>.html and .csv,
t/ZA-intervals.html and .csv, data/*.json, and explorer.js (from tools/fuel_explorer.src.js). fuel/fuel.css is hand-written.
Research inputs are not in this repository. Any failure exits non-zero and writes nothing.
"""
import argparse, csv, hashlib, html, io, json, os, re, sys, tempfile
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP, getcontext

getcontext().prec = 34
VINTAGE = "FUEL-2026-12-04-A"
LAST_VERIFIED = "4 Dec 2026"          # changed deliberately, never from the clock
CSS_V = "202612042058"
SCHEMA = "eot-fuel/2"
PINS = {
    "fuel-programme/data/slice1_observations.csv": (555121, "68c67a87c7f597640a4722fcb844728c623e0e7d7609e168d31bb545d390db6d"),
    "fuel-programme/data/slice1_components.csv": (1132685, "24f4c80cd04cc0a12fb29520a5e60d8e7f0b541cd5309c0a88b90d48309d454a"),
    "fuel-programme/data/slice1_events.csv": (47236, "557fa7f607f13b3f19c7bacec91fcae5a0dcae08ee686607ff898a6d5e0507e8"),
    "fuel-programme/data/slice1_fx.csv": (62444, "a805fae1e619e93b43301599c773320f2fabe661af0e161706115b96d1c6a5b4"),
    "fuel-programme/sources/MANIFEST.json": (18568, "d2b3c71482980a8c236ff2f29d4978b7576fa66b6d87b746cb6c395a79ac8b26"),
    "petrol-case/data/monthly_reconciliation_2026.csv": (5298, "c452f9034b5dcf1a17013f7679014f8e379ba003be969491aaa491fb051ede53"),
    "fuel-programme/data/slice1_extract_report.json": (21166, "8493f36702896f70679c2762c362056f25ea03737d79df4515e1335f5d2fd5a8"),
}
CODE_PINS = {"fuel-programme/code/extract_slice1_v1.py": (28349, "5b1b9e42da79eaebffb34560d68544b1077ad567ddd96e095929103418dde5ef")}
FIRST_MON, LAST_MON, EXT_END = date(2025, 12, 1), date(2026, 11, 30), date(2026, 12, 6)
MONDAYS = [FIRST_MON + timedelta(days=7 * i) for i in range(53)]
TARGET_CLOSING = {date(2025, 12, 25), date(2025, 12, 26), date(2026, 1, 1), date(2026, 4, 3), date(2026, 4, 6), date(2026, 5, 1)}
FX_EXTENT = (date(2025, 11, 27), date(2026, 11, 30))
LOOKBACK_DAYS = 4
CURRENCY = {"UK": "GBP", "US": "USD", "NZ": "NZD", "ZA": "ZAR", "JP": "JPY"}
GAL = D("3.785411784")
EU_NAMES = {"AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "CY": "Cyprus", "CZ": "Czechia", "DE": "Germany", "DK": "Denmark",
            "EE": "Estonia", "ES": "Spain", "FI": "Finland", "FR": "France", "GR": "Greece", "HR": "Croatia", "HU": "Hungary",
            "IE": "Ireland", "IT": "Italy", "LT": "Lithuania", "LU": "Luxembourg", "LV": "Latvia", "MT": "Malta", "NL": "Netherlands",
            "PL": "Poland", "PT": "Portugal", "RO": "Romania", "SE": "Sweden", "SI": "Slovenia", "SK": "Slovakia"}
NON_EURO = {"CZ", "DK", "HU", "PL", "RO", "SE"}
# exact permitted gaps (corrections 01.2, R1); any other gap fails the build
PERMITTED_GAPS = {"ZA-diesel0005": ["2025-12-01"], "JP-regular": ["2025-12-29", "2026-05-04", "2026-09-21"],
                  "JP-diesel": ["2025-12-29", "2026-05-04", "2026-09-21"], "NZ-regular": ["2026-11-30"], "NZ-diesel": ["2026-11-30"]}
GAP_STATE = {"ZA-diesel0005": "absent in this vintage", "JP-regular": "no survey this week", "JP-diesel": "no survey this week",
             "NZ-regular": "not yet published", "NZ-diesel": "not yet published"}
# display precision (corrections 01.2, R2); SA diesel is 3 dp, set in unit_disp
DISP = {"EUR/1000 l": ("EUR/l", D("0.001"), D("1000")), "GBp/l": ("p/l", D("0.01"), D(1)), "USD/US gal": ("$/gal", D("0.001"), D(1)),
        "NZc/l": ("c/l", D("0.1"), D(1)), "JPY/l": ("¥/l", D("0.1"), D(1)), "ZAc/l": ("c/l", D("0.01"), D(1)), "USD/bbl": ("$/bbl", D("0.1"), D(1))}
OUT_DIR = "fuel"


class Fail(Exception):
    pass


def need(c, m):
    if not c:
        raise Fail(m)


def dec(s, what):
    try:
        v = D(str(s).strip())
    except Exception:
        raise Fail(f"not a number: {what} = {s!r}")
    need(v.is_finite(), f"non-finite number: {what}")
    return v


def pday(s):
    y, m, d = (int(x) for x in s.split("-"))
    return date(y, m, d)


def q(v, step):
    x = v.quantize(step, rounding=ROUND_HALF_UP)
    return abs(x) if x == 0 else x              # no signed zero in any display


def fmt(v, step):
    s = f"{q(v, step):,}"
    return s.replace("-", "−")


def esc(s):
    return html.escape(str(s), quote=True)


def human(d):
    return f"{d.day} {d.strftime('%b')} {d.year}"


# ------------------------------------------------------------------ inputs
def read_inputs(root):
    data = {}
    for rel, (size, digest) in {**PINS, **CODE_PINS}.items():
        p = os.path.join(root, rel)
        need(os.path.isfile(p), f"missing input {rel}")
        b = open(p, "rb").read()
        need(len(b) == size and hashlib.sha256(b).hexdigest() == digest, f"input does not match its pin: {rel}")
        data[rel] = b
    return data


def rows(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"))))


# ------------------------------------------------------------------ FX (spec 01.1 §4.4 + 01.2 R3)
class FX:
    def __init__(self, rs):
        self.r = {}
        for x in rs:
            d = pday(x["date"])
            need(FX_EXTENT[0] <= d <= FX_EXTENT[1], f"FX date outside extent {d}")
            self.r.setdefault(d, {})[x["currency"]] = (dec(x["units_per_eur"], f"fx {d} {x['currency']}"), x["units_per_eur"])
        exp = [FX_EXTENT[0] + timedelta(days=i) for i in range((FX_EXTENT[1] - FX_EXTENT[0]).days + 1)]
        self.expected = [d for d in exp if d.weekday() < 5 and d not in TARGET_CLOSING]
        need(len(self.expected) == 257, "FX calendar must have 257 expected dates")
        for d in self.expected:
            for c in CURRENCY.values():
                need(d in self.r and c in self.r[d] and self.r[d][c][0] > 0, f"FX incomplete: {c} {d}")
        for d in TARGET_CLOSING:
            need(d not in self.r, f"FX value on TARGET closing day {d}")

    def point(self, d, cur):
        need(d <= FX_EXTENT[1], f"FX vintage does not cover {d}")
        if d in self.r:
            return {"dates": [d], "rate": self.r[d][cur][0], "raw": [self.r[d][cur][1]], "age": 0}
        need(d in TARGET_CLOSING, f"FX missing on a non-closing day {d}")
        for k in range(1, LOOKBACK_DAYS + 1):
            e = d - timedelta(days=k)
            if e in self.r:
                return {"dates": [e], "rate": self.r[e][cur][0], "raw": [self.r[e][cur][1]], "age": k}
        return None                                              # FX stale -> no conversion

    def period_mean(self, a, b, cur):
        ds = [a + timedelta(days=i) for i in range((b - a).days + 1)]
        exp = [d for d in ds if d.weekday() < 5 and d not in TARGET_CLOSING]
        need(all(d in self.r for d in exp), f"FX incomplete in period {a}..{b}")
        if not exp:
            return None
        vals = [self.r[d][cur][0] for d in exp]
        return {"dates": exp, "rate": sum(vals) / len(vals), "raw": [self.r[d][cur][1] for d in exp], "age": 0}


def per_litre_local(v, unit):
    """source unit -> major currency per litre"""
    if unit == "EUR/1000 l":
        return v / 1000
    if unit in ("GBp/l", "NZc/l", "ZAc/l"):
        return v / 100
    if unit == "USD/US gal":
        return v / GAL
    if unit == "JPY/l":
        return v
    raise Fail(f"no litre conversion for {unit}")


# ------------------------------------------------------------------ model
SERIES_META = {}


def label_for(s, place, fuel):
    if s.startswith("EU-EU27"):
        return f"EU-27 weighted average ({'Euro-super 95' if fuel == 'petrol' else 'diesel'})"
    if s.startswith("EU-"):
        return f"{EU_NAMES[place]} ({'Euro-super 95' if fuel == 'petrol' else 'diesel'})"
    return {"UK-ULSP": "United Kingdom (ULSP petrol)", "UK-ULSD": "United Kingdom (ULSD diesel)",
            "US-regular": "United States (regular gasoline)", "US-diesel": "United States (No 2 diesel)",
            "NZ-regular": "New Zealand (regular petrol)", "NZ-diesel": "New Zealand (diesel)",
            "JP-regular": "Japan (regular petrol)", "JP-diesel": "Japan (diesel)",
            "ZA-petrol95": "South Africa (Petrol 95, Gauteng)", "ZA-diesel005": "South Africa (diesel 0.05% S wholesale, Gauteng)",
            "ZA-diesel0005": "South Africa (diesel 0.005% S wholesale, Gauteng)", "WB-brent": "Brent crude (World Bank monthly average)"}[s]



LICENCE = {"eu-oil-bulletin": "European Commission reuse policy (CC BY 4.0); changes indicated", "uk-desnz": "Open Government Licence v3.0",
           "us-eia": "U.S. government work, public domain", "nz-mbie": "CC BY 4.0 (Crown copyright)",
           "jp-anre": "Public Data License 1.0 (ANRE terms; some third-party rights may be unmarked)",
           "ecb": "ECB reuse policy: free reuse with the source quoted; rates shown unmodified",
           "worldbank": "CC BY 4.0 (Data Catalog 0038238); third-party data may carry its own conditions",
           "petrol-case": "CEF/DMPR official notice, as on the released petrol page"}
CEF_SRC = {f"CEF-{y}-{m}": n for n, (y, m) in enumerate([("2025", "12")] + [("2026", f"{i:02d}") for i in range(1, 13)], 1)}


def source_registry(manifest, ident):
    """Every source identity used, with a short public id (anchor on fuel/provenance.html)."""
    reg = {}
    for i, k in enumerate(sorted(ident), 1):
        r = {"id": f"S{i:02d}", "key": k, "sha256": ident[k]}
        if k in manifest:
            f = manifest[k]
            r.update(name=k.split("/")[-1], url=f["source_url"].split(" ")[0], bytes=f["bytes"], retrieved=f["retrieved_utc"],
                     licence=LICENCE[k.split("/")[0]], note="")
        else:
            base = k.split("/")[-1]
            n = CEF_SRC[base[:11]]
            r.update(name=base, url=f"../provenance.html#src-{n:03d}", bytes=None, retrieved="",
                     licence=LICENCE["petrol-case"],
                     note=f"Text extracted from the retained CEF PDF listed as SRC-{n:03d} on the released provenance page (same file identity as GPT's frozen research pins).")
        reg[k] = r
    return reg


def src_link(m, key, up=""):
    r = m["sources"][key]
    return f'<a href="{up}provenance.html#{r["id"]}">{r["id"]}</a>'


def src_key(path):
    """normalise a source path to the extraction report's key"""
    return path.replace("fuel-programme/sources/", "")


def model(inp):
    obs = rows(inp["fuel-programme/data/slice1_observations.csv"])
    comp = rows(inp["fuel-programme/data/slice1_components.csv"])
    evs = rows(inp["fuel-programme/data/slice1_events.csv"])
    fx = FX(rows(inp["fuel-programme/data/slice1_fx.csv"]))
    manifest = {f["path"]: f for f in json.loads(inp["fuel-programme/sources/MANIFEST.json"])["files"]}
    report = json.loads(inp["fuel-programme/data/slice1_extract_report.json"])
    need(all(v["ok"] for v in report["controls"].values()) and len(report["controls"]) == 186, "extraction report: controls")
    ident = {src_key(k): v for k, v in report["inputs"].items()}
    need(len(ident) == 24, "extraction report: 24 source identities")
    for k, v in ident.items():
        if k in manifest:
            need(manifest[k]["sha256"] == v, f"source identity differs from MANIFEST: {k}")
    rec = rows(inp["petrol-case/data/monthly_reconciliation_2026.csv"])

    by = {}
    for o in obs:
        need(set(o) >= {"series", "place", "fuel", "stage", "basis", "obs_date", "value", "unit", "source"}, "observation schema")
        need(src_key(o["source"]) in ident, f"observation source without identity: {o['source']}")
        by.setdefault(o["series"], []).append(o)
    need(len(by) == 68, f"expected 68 series, found {len(by)}")
    comps = {}
    for c in comp:
        comps.setdefault((c["series"], c["obs_date"]), []).append(c)

    series = {}
    for sid, os_ in sorted(by.items()):
        f0 = os_[0]
        need(len({o["unit"] for o in os_}) == 1, f"mixed units in {sid}")
        unit, place, fuel = f0["unit"], f0["place"], f0["fuel"]
        S = dict(id=sid, place=place, fuel=fuel, stage=f0["stage"], basis=f0["basis"], unit=unit, label=label_for(sid, place, fuel),
                 sources=sorted({src_key(o["source"]) for o in os_}), weeks=[])
        if sid == "WB-brent":
            S["months"] = [dict(start=o["period_start"], end=o["period_end"], v=dec(o["value"], sid), src=src_key(o["source"])) for o in os_]
            need(len(S["months"]) == 12, "WB Brent must have 12 months")
            series[sid] = S
            continue
        pts = [(pday(o["obs_date"]), o) for o in os_]
        need(len({p[0] for p in pts}) == len(pts), f"duplicate observation dates in {sid}")
        if f0["basis"] == "statutory interval":
            # every retained legal interval, for the continuous charts (corrections 01.2 R1; preview R2)
            S["intervals"] = sorted([(pday(o["period_start"]), pday(o["period_end"]), dec(o["value"], sid), src_key(o["source"]), o["flags"])
                                     for o in os_], key=lambda x: x[0])
            for a, b in zip(S["intervals"], S["intervals"][1:]):
                need(a[1] + timedelta(days=1) == b[0], f"{sid}: intervals not contiguous at {a[1]}")
        gaps = []
        for m in MONDAYS:
            if f0["basis"] == "statutory interval":
                hit = [o for d, o in pts if pday(o["period_start"]) <= m <= pday(o["period_end"])]
            elif f0["basis"] == "ISO-week average":
                hit = [o for d, o in pts if pday(o["period_start"]) == m]
            else:
                hit = [o for d, o in pts if m <= d <= m + timedelta(days=6)]
            need(len(hit) <= 1, f"more than one observation matches {sid} week {m}")
            if not hit:
                gaps.append(str(m))
                S["weeks"].append(None)
                continue
            o = hit[0]
            v = dec(o["value"], f"{sid} {o['obs_date']}")
            d = pday(o["obs_date"])
            w = dict(mon=m, d=d, v=v, status=o["status"], flags=o["flags"], src=src_key(o["source"]))
            if f0["basis"] == "statutory interval":
                w["ia"], w["ib"] = pday(o["period_start"]), pday(o["period_end"])
            if f0["basis"] == "ISO-week average":
                w["pa"], w["pb"] = pday(o["period_start"]), pday(o["period_end"])
            cs = comps.get((sid, o["obs_date"]), [])
            w["comp"] = [(c["component"], dec(c["value"], f"{sid} comp"), c["kind"]) for c in cs]
            if place in CURRENCY:
                cur = CURRENCY[place]
                if f0["basis"] == "ISO-week average":
                    fxr = fx.period_mean(w["pa"], w["pb"], cur)
                elif f0["basis"] == "statutory interval":
                    fxr = fx.point(m, cur)
                else:
                    fxr = fx.point(d, cur)
                w["fx"] = fxr
                w["eur_l"] = per_litre_local(v, unit) / fxr["rate"] if fxr else None
            else:
                w["fx"] = None
                w["eur_l"] = per_litre_local(v, unit)
            S["weeks"].append(w)
        need(gaps == PERMITTED_GAPS.get(sid, []), f"{sid}: gaps {gaps} differ from the permitted list {PERMITTED_GAPS.get(sid, [])}")
        S["gaps"] = gaps
        S["prov"] = [str(w["mon"]) for w in S["weeks"] if w and w["status"] == "Provisional"]
        series[sid] = S

    for sid, S in series.items():
        for w in S.get("weeks", []):
            if not w:
                continue
            cm = {c[0]: c[1] for c in w["comp"]}
            if sid.startswith("EU-"):
                need(abs(cm["price excluding taxes"] + cm["taxes and charges included"] - w["v"]) < D("1e-9") and cm["taxes and charges included"] > 0, f"EU split {sid}")
            if sid.startswith("UK-"):
                need(abs(cm["duty"] + cm["VAT"] + cm["price excluding duty and VAT"] - w["v"]) < D("1e-9"), f"UK split {sid}")
            if sid.startswith("NZ-"):
                need(abs(sum(cm.values()) - w["v"]) < D("1e-6"), f"NZ identity {sid} {w['d']}")
            if sid == "ZA-petrol95" and w["comp"]:
                need(abs(sum(cm.values()) - w["v"]) < D("0.0005"), f"SA identity {w['d']}")
    last = series["UK-ULSP"]["weeks"][-1]
    cm = {c[0]: c[1] for c in last["comp"]}
    need(abs(cm["price excluding duty and VAT"] - D("78.27145333333335")) < D("1e-6") and abs(cm["VAT"] - D("26.24429066666667")) < D("1e-6"), "UK golden test ULSP")
    last = series["UK-ULSD"]["weeks"][-1]
    cm = {c[0]: c[1] for c in last["comp"]}
    need(abs(cm["price excluding duty and VAT"] - D("105.40318749999999")) < D("1e-6") and abs(cm["VAT"] - D("31.670637499999998")) < D("1e-6"), "UK golden test ULSD")
    need(fmt(series["UK-ULSP"]["weeks"][-1]["v"], D("0.01")) == "157.47" and fmt(series["UK-ULSD"]["weeks"][-1]["v"], D("0.01")) == "190.02", "UK display test")
    # final statutory steps (preview R2): present, after the last selected Monday, never matched to a week
    for sid, a, v in (("ZA-petrol95", date(2026, 12, 2), D("2672.0")), ("ZA-diesel005", date(2026, 12, 2), D("3037.48")), ("ZA-diesel0005", date(2026, 12, 2), D("3065.88"))):
        need(series[sid]["intervals"][-1][0] == a and series[sid]["intervals"][-1][2] == v, f"{sid}: final interval")
        need(series[sid]["weeks"][-1]["ia"] == date(2026, 11, 4), f"{sid}: last Monday must use the 4 Nov interval")

    adj = []
    for r in rec:
        parts = {k: dec(r[k], k) for k in ("cef_product_prices", "cef_exchange_rate", "rounding_to_cent", "cef_pump_rounding",
                                           "delta_state_levies", "delta_slate_levy", "delta_margins", "delta_transport_zone")}
        need(abs(sum(parts.values()) - dec(r["published_change"], "chg")) < D("0.0005"), f"SA bridge identity {r['release']}")
        adj.append(dict(release=r["release"], frm=dec(r["from_retail"], "f"), to=dec(r["to_retail"], "t"), parts=parts,
                        eff="-".join(reversed(r["effective_period"][:10].split("/")))))
    need(len(adj) == 12, "SA bridge needs 12 adjustments")
    tot = sum(sum(a["parts"].values()) for a in adj)
    need(tot == D("531.000"), f"SA annual attribution total {tot}")

    events = []
    for e in evs:
        need(e["type"] in ("policy", "publication", "methodology", "external_event"), f"event type {e['type']}")
        need(src_key(e["source_file"]) in ident, f"event source without identity: {e['source_file']}")
        events.append(e)
    need(len(events) == 149, f"expected 149 events, found {len(events)}")
    return dict(series=series, events=events, fx=fx, adj=adj, manifest=manifest, ident=ident, sources=source_registry(manifest, ident))


# ------------------------------------------------------------------ rendering helpers
def unit_disp(S):
    u, step, div = DISP[S["unit"]]
    if S["id"].startswith("ZA-diesel"):
        step = D("0.001")                       # SA diesel: c/l, 3 dp as printed (corrections 01.2 display table)
    return u, step, div


def val_disp(S, v):
    u, step, div = unit_disp(S)
    return fmt(v / div, step) + " " + u


def eur_disp(v):
    return fmt(v, D("0.001")) + " EUR/l" if v is not None else "—"



def fx_text(w, cur):
    """text for the FX cell: rates unmodified; any mean labelled as our calculation"""
    f = w.get("fx")
    if f is None:
        return "no conversion: FX stale"
    if len(f["dates"]) > 1:
        return f"ECB {' · '.join(f['raw'])}; mean {fmt(f['rate'], D('0.000001'))} {cur}/EUR (our calculation)"
    t = f"ECB {human(f['dates'][0])}: {f['raw'][0]} {cur}/EUR"
    if f["age"]:
        t += f" (previous fixing, −{f['age']} days; TARGET closing day)"
    return t


def fx_links(w, cur, up):
    f = w.get("fx")
    if not f:
        return ""
    return " ".join(f'<a href="{up}fx/{cur}.html#d{d}">{d.day} {d.strftime("%b")}</a>' for d in f["dates"])


def head(title, desc, depth, current="fuel"):
    up = "../" * depth
    nav = "".join(f'<a href="{up}{h}"' + (' aria-current="page"' if k == current else "") + f">{t}</a>"
                  for k, h, t in (("home", "index.html", "Home"), ("petrol", "petrol.html", "Petrol"),
                                  ("fuel", "fuel/index.html", "Fuel"), ("sources", "sources.html", "Sources")))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&amp;family=IBM+Plex+Mono:wght@400;500&amp;display=swap">
<link rel="stylesheet" href="{up}style.css?v=202612041321">
<link rel="stylesheet" href="{up}fuel/fuel.css?v={CSS_V}">
<link rel="icon" href="{up}assets/brand/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="{up}assets/brand/eot-mark-small.svg" type="image/svg+xml">
<title>The Economics of Things — {esc(title)}</title>
<meta name="description" content="{esc(desc)}">
</head>
<body class="module">
<header class="top">
  <h1><a href="{up}index.html"><img class="brand-mark" src="{up}assets/brand/eot-mark.svg" width="32" height="32" alt="">The Economics of Things</a></h1>
  <div class="promise">Crude to pump, 2026</div>
  <nav aria-label="Pages">{nav}</nav>
</header>
<main>
"""


FOOT = """</main>
<footer>The Economics of Things · sister site of <a href="https://theonetheonlythechad.github.io/mother-earth/">Mother Earth</a> · code under AGPL-3.0</footer>
</body>
</html>
"""

BADGE = (f'<p class="kicker">Preview · historical snapshot · vintage <code>{VINTAGE}</code> · data as retrieved on 4 Dec 2026; '
         f'latest week starting 30 Nov 2026 · last verified {LAST_VERIFIED}</p>')

CREDITS = [
    ("European Commission, Weekly Oil Bulletin", "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en",
     "Reuse under the Commission's reuse policy (CC BY 4.0). Changes: prices shown per litre; tax amount calculated as with-tax minus ex-tax."),
    ("UK Department for Energy Security and Net Zero, weekly road fuel prices", "https://www.gov.uk/government/statistics/weekly-road-fuel-prices",
     "Contains public sector information licensed under the Open Government Licence v3.0. VAT and ex-tax amounts are our calculation from the published rates."),
    ("U.S. Energy Information Administration, Gasoline and Diesel Fuel Update", "https://www.eia.gov/petroleum/gasdiesel/",
     "Source: U.S. Energy Information Administration (Dec 2026). Public domain."),
    ("New Zealand Ministry of Business, Innovation and Employment, weekly fuel price monitoring", "https://www.mbie.govt.nz/building-and-energy/energy-and-natural-resources/energy-statistics-and-modelling/energy-statistics/weekly-fuel-price-monitoring",
     "CC BY 4.0. Values as published; EUR figures are our reference conversion."),
    ("出典：「石油製品価格調査」（資源エネルギー庁）", "https://www.enecho.meti.go.jp/statistics/petroleum_and_lpgas/pl007/results.html",
     "（2026年12月4日に利用）「石油製品価格調査」（資源エネルギー庁）を加工して作成 (edited: national series only, EUR reference conversion added). Public Data License 1.0. ANRE notes that some content may carry third-party rights that are not clearly marked."),
    ("Central Energy Fund / Department of Mineral and Petroleum Resources, monthly fuel price adjustments", "https://www.dmpr.gov.za/Branches/Petroleum-Resources/Fuel-Price-Structure",
     "Official price structures as published; groupings are ours. Same records as the released petrol page."),
    ("The World Bank: Commodity Prices – History and Projections: Bloomberg Finance L.P.; EIG; OPEC; World Bank", "https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections",
     "CC BY 4.0. Changes: Dec 2025–Nov 2026 Brent monthly averages only. Some World Bank datasets include third-party data with their own conditions; none was found labelled on this series."),
    ("European Central Bank, euro foreign exchange reference rates", "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html",
     "Source: ECB. Rates shown unmodified; the ECB publishes them for information purposes only. Conversions using them are our reference conversions."),
]


def credits_html():
    return "<ul class=\"notes\">" + "".join(f'<li><a href="{esc(u)}">{esc(n)}</a>. {esc(t)}</li>' for n, u, t in CREDITS) + "</ul>"


# ------------------------------------------------------------------ static table page

CSV_HEAD = ["series", "week_monday", "observation_date", "period_start", "period_end", "value_source_unit", "source_unit",
            "components_source_unit", "eur_per_litre_reference", "fx_rule_and_rates", "fx_fixing_dates", "status",
            "event_ids", "source_file", "source_sha256", "vintage"]


def table_page(m, S):
    sid, cur = S["id"], CURRENCY.get(S["place"])
    title = S["label"]
    out = [head(title + " — weekly table", f"Weekly table for {title}, Dec 2025 to Nov 2026, with source, basis and reference conversion.", 2)]
    out.append(BADGE)
    out.append(f'<h2 class="pagetitle">{esc(title)}</h2>')
    out.append(f'<p><span class="tag">Stage</span>{esc(S["stage"])} <span class="tag">Basis</span>{esc(S["basis"])} '
               f'<span class="tag">Unit</span>{esc(S["unit"])}</p>')
    notes = []
    if S["place"] in NON_EURO:
        notes.append("Prices are the Commission's published EUR values. Slice 1 shows no local-currency figure for non-euro members (D-2).")
    if S["place"] == "BG":
        notes.append("Bulgaria adopted the euro on 1 Jan 2026. The consumer prices were already in EUR, so there is no price-unit break (events E003, E004).")
    if S["place"] in EU_NAMES or S["place"] == "EU27":
        notes.append("National survey methods differ, and the Commission's national methodological notes were not retained.")
    if S["place"] == "EU27":
        notes.append("A weighted average published by the Commission, not a country and not our construction. The euro-area average is held.")
    if sid == "NZ-diesel":
        notes.append("Excludes road-user charges, which diesel vehicles pay outside the pump price.")
    if S["place"] == "NZ":
        notes.append("Weekly averages. EUR figures use the mean of the ECB fixings inside that week (rates listed, mean is our calculation), not MBIE's own exchange rate. Provisional weeks will change.")
    if S["place"] == "JP":
        notes.append("Consumption tax included. Whether diesel prices include the diesel transaction tax is not stated in the retained files, so no tax split is shown.")
    if S["place"] == "US":
        notes.append("Cash price including all taxes, as of 8:00 a.m. Monday. Regular gasoline is octane (R+M)/2 85 to under 88, not RON.")
    if S["place"] == "UK":
        notes.append("In bank-holiday weeks, DESNZ collects on the next working morning; the file dates those weeks Monday, and the EUR conversion uses the file's reference date.")
    if S["place"] == "ZA":
        notes.append("Regulated prices hold over a legal interval. Each week shows the price in force on its Monday; every interval, including the one from 2 Dec 2026, is in the interval table.")
    if sid.startswith("ZA-diesel"):
        notes.append("Regulated wholesale list price, not a pump price. Diesel retail prices are not regulated in South Africa.")
    if sid == "ZA-diesel005":
        notes.append("For 5 Nov – 2 Dec 2025 the grade is identified by our match: the statistics table's diesel equals the 0.05% S wholesale price in all 13 intervals.")
    if S["place"] in CURRENCY:
        notes.append(f"ECB rates used are listed unmodified on the {cur} fixing page; follow the dates in each row.")
    if notes:
        out.append('<ul class="notes">' + "".join(f"<li>{esc(n)}</li>" for n in notes) + "</ul>")
    if S["place"] == "ZA":
        out.append('<p><a href="ZA-intervals.html">All SA regulated intervals (table)</a></p>')
    comp_names = []
    for w in S["weeks"]:
        if w:
            for c in w["comp"]:
                k = c[0].split(" | ")[0] if sid == "ZA-petrol95" else c[0]
                if k not in comp_names:
                    comp_names.append(k)
    hdr = ["Week (Mon)", "Date / period", "Value"] + [f"{c} ({unit_disp(S)[0]})" for c in comp_names] + (["EUR/l (reference)", "ECB fixing used", "Fixing dates"] if cur else ["EUR/l"]) + ["Status", "Source", "Events"]
    out.append(f'<div class="scroll" tabindex="0" role="region" aria-label="Weekly table"><table class="wide"><caption>{esc(title)}: one row per selected week. '
               f'Values at display precision; calculations use full source precision. <a href="{esc(sid)}.csv">CSV</a></caption><thead><tr>'
               + "".join(f'<th scope="col">{esc(h)}</th>' for h in hdr) + "</tr></thead><tbody>")
    csvrows = []
    evs = [e for e in m["events"] if e["place"] in (S["place"], "global")]
    for i, mon in enumerate(MONDAYS):
        w = S["weeks"][i]
        wev = [e for e in evs if mon <= pday(e["date_start"]) <= mon + timedelta(days=6)]
        we = " ".join(e["id"] for e in wev)
        weh = " ".join(f'<a href="{ev_href(e, "../")}">{e["id"]}</a>' for e in wev)
        if w is None:
            state = GAP_STATE[sid]
            out.append(f'<tr><th scope="row">{human(mon)}</th><td colspan="{len(hdr) - 2}" class="dim">{esc(state)}</td><td>{weh}</td></tr>')
            csvrows.append([sid, str(mon), "", "", "", "", S["unit"], "", "", "", "", state, we, "", "", VINTAGE])
            continue
        if "ia" in w:
            dp = f"in force {human(w['ia'])} – {human(w['ib'])}"
        elif "pa" in w:
            dp = f"week {human(w['pa'])} – {human(w['pb'])} (dated {human(w['d'])})"
        else:
            dp = human(w["d"]) + (" (Tuesday survey)" if "Tuesday" in w["flags"] else "")
        cm = {}
        for c in w["comp"]:
            k = c[0].split(" | ")[0] if sid == "ZA-petrol95" else c[0]
            cm[k] = cm.get(k, D(0)) + c[1]
        u_, st_, dv_ = unit_disp(S)
        cells = [fmt(cm[c] / dv_, st_) if c in cm else "unsplit" for c in comp_names]
        st = w["status"] or ""
        if w["flags"]:
            st = (st + "; " if st else "") + w["flags"]
        eur = eur_disp(w["eur_l"])
        src = m["sources"][w["src"]]
        num_cells = [val_disp(S, w["v"])] + cells + [eur]
        row = f'<tr><th scope="row">{human(mon)}</th><td>{esc(dp)}</td>' + "".join(f'<td class="n">{esc(x)}</td>' for x in num_cells)
        if cur:
            row += f"<td>{esc(fx_text(w, cur))}</td><td>{fx_links(w, cur, '../')}</td>"
        row += f'<td>{esc(st)}</td><td>{src_link(m, w["src"], "../")}</td><td>{weh}</td></tr>'
        out.append(row)
        f = w.get("fx")
        csvrows.append([sid, str(mon), str(w["d"]), str(w.get("ia", w.get("pa", ""))), str(w.get("ib", w.get("pb", ""))), str(w["v"]), S["unit"],
                        ";".join(f"{c[0]}={c[1]}" for c in w["comp"]),
                        str(q(w["eur_l"], D("0.000001"))) if w["eur_l"] is not None else "",
                        fx_text(w, cur) if cur else "published in EUR (no conversion)",
                        " ".join(str(d) for d in f["dates"]) if f else "", st, we, src["key"], src["sha256"], VINTAGE])
    out.append("</tbody></table></div>")
    srcs = ", ".join(src_link(m, k, "../") for k in S["sources"])
    out.append(f'<p class="src">Sources: {srcs} (identities and links on the <a href="../provenance.html">fuel provenance page</a>) · '
               f'credits and licences on the <a href="../index.html#credits">fuel page</a> · event ids are listed in the <a href="../events.html">dated records</a>.</p>')
    out.append(FOOT)
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(CSV_HEAD)
    for r in csvrows:
        need(len(r) == len(CSV_HEAD), f"CSV row width {sid}")
    wr.writerows(csvrows)
    return "".join(out), buf.getvalue()


def intervals_page(m):
    out = [head("South Africa: regulated intervals", "Every retained South African regulated price interval, Nov 2025 to Jan 2027.", 2), BADGE,
           '<h2 class="pagetitle">South Africa: every regulated interval</h2>',
           '<p>The continuous charts draw these legal intervals, clipped to the view (1 Dec 2025 – 6 Dec 2026). Weekly tables show the price in force on each Monday, '
           'so the interval from 2 Dec 2026 appears here and in the charts but is never a week\'s matched value.</p>',
           '<div class="scroll" tabindex="0" role="region" aria-label="Interval table"><table><caption>Regulated intervals, SA c/l (Gauteng). <a href="ZA-intervals.csv">CSV</a></caption><thead><tr><th scope="col">Series</th><th scope="col">From</th>'
           '<th scope="col">To</th><th scope="col" class="n">c/l</th><th scope="col">Note</th><th scope="col">Source</th></tr></thead><tbody>']
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(["series", "interval_start", "interval_end", "value_zac_per_l", "note", "source_file", "source_sha256", "vintage"])
    for sid in ("ZA-petrol95", "ZA-diesel005", "ZA-diesel0005"):
        S = m["series"][sid]
        if sid == "ZA-diesel0005":
            out.append(f'<tr><th scope="row">{esc(S["label"])}</th><td>5 Nov 2025</td><td>2 Dec 2025</td><td class="n">—</td><td>absent in this vintage</td><td></td></tr>')
        for a, b, v, src, flags in S["intervals"]:
            step = unit_disp(S)[1]
            note = flags or ""
            out.append(f'<tr><th scope="row">{esc(S["label"])}</th><td>{human(a)}</td><td>{human(b)}</td><td class="n">{fmt(v, step)}</td>'
                       f'<td>{esc(note)}</td><td>{src_link(m, src, "../")}</td></tr>')
            wr.writerow([sid, a, b, v, note, m["sources"][src]["key"], m["sources"][src]["sha256"], VINTAGE])
    out.append("</tbody></table></div>")
    out.append(FOOT)
    return "".join(out), buf.getvalue()


def fx_pages(m):
    pages = {}
    fx = m["fx"]
    used = {}
    for S in m["series"].values():
        for w in S.get("weeks", []):
            if w and w.get("fx"):
                for d in w["fx"]["dates"]:
                    used.setdefault((CURRENCY[S["place"]], d), set()).add(S["id"])
    for cur in sorted(set(CURRENCY.values())):
        out = [head(f"ECB reference rates, {cur}", f"ECB euro reference rates for {cur} used in the fuel reference conversions.", 2), BADGE,
               f'<h2 class="pagetitle">ECB reference rates: {cur} per EUR</h2>',
               '<p>Every ECB fixing on the expected calendar from 27 Nov 2025 to 30 Nov 2026 (TARGET closing days excluded), shown unmodified. '
               'Source: ECB. Rows marked "used" were used for at least one reference conversion; weekly means are our calculation and are stated on the weekly tables.</p>',
               f'<table><caption>{cur} per EUR. <a href="{cur}.csv">CSV</a></caption><thead><tr><th scope="col">Date</th><th scope="col" class="n">{cur} per EUR</th><th scope="col">Used by</th></tr></thead><tbody>']
        buf = io.StringIO()
        wr = csv.writer(buf, lineterminator="\n")
        wr.writerow(["date", "units_per_eur", "used_by_series", "source_file", "source_sha256", "vintage"])
        key = "ecb/ECB-eurofxref-hist.zip"
        for d in fx.expected:
            raw = fx.r[d][cur][1]
            u = sorted(used.get((cur, d), []))
            out.append(f'<tr id="d{d}"><th scope="row">{d}</th><td class="n">{esc(raw)}</td><td>{esc(" ".join(u)) if u else ""}</td></tr>')
            wr.writerow([d, raw, " ".join(u), key, m["sources"][key]["sha256"], VINTAGE])
        out.append("</tbody></table>")
        out.append(f'<p class="src">Source: {src_link(m, key, "../")} · TARGET closing days in the extent: ' + ", ".join(str(x) for x in sorted(TARGET_CLOSING)) + ".</p>")
        out.append(FOOT)
        pages[f"fx/{cur}.html"], pages[f"fx/{cur}.csv"] = "".join(out), buf.getvalue()
    return pages


def provenance_page(m, inp):
    out = [head("Fuel slice 1: provenance", "Source, code and data identities behind the fuel pages.", 1), BADGE,
           '<h2 class="pagetitle">Provenance</h2>',
           '<p>Every source file behind a value or a dated record on these pages, with its fingerprint (SHA-256). The retained copies are private; '
           'this page records identities, not the files. Source values are observations; conversions, splits and means are our calculations, labelled where shown.</p>']
    for k, r in sorted(m["sources"].items(), key=lambda kv: kv[1]["id"]):
        out.append(f'<div class="prov" id="{r["id"]}"><h3>{r["id"]} · {esc(r["name"])}</h3><dl>'
                   f'<dt>Link</dt><dd><a href="{esc(r["url"])}">{esc(r["url"])}</a></dd>'
                   f'<dt>Retained file</dt><dd><code>{esc(k if k.startswith("petrol-case") else "fuel-programme/sources/" + k)}</code>'
                   + (f' ({r["bytes"]:,} B, retrieved {esc(r["retrieved"])})' if r["bytes"] else "") + '</dd>'
                   f'<dt>SHA-256</dt><dd><code>{r["sha256"]}</code></dd><dt>Terms</dt><dd>{esc(r["licence"])}</dd>'
                   + (f'<dt>Note</dt><dd>{esc(r["note"])}</dd>' if r["note"] else "") + "</dl></div>")
    out.append('<h2>Processed data and code</h2><div class="prov"><dl>')
    for rel, (size, digest) in sorted({**PINS, **CODE_PINS}.items()):
        out.append(f'<dt><code>{esc(rel)}</code></dt><dd>{size:,} B · <code>{digest}</code></dd>')
    out.append('</dl></div><p class="src">Built by <code>tools/build_fuel_slice1.py</code> in this repository (pinned inputs above; <code>--check</code> rebuilds read-only). '
               'Extraction controls: 186, all passing, recorded in <code>slice1_extract_report.json</code>.</p>')
    out.append(FOOT)
    return "".join(out)



def brent_page(m):
    S = m["series"]["WB-brent"]
    key = S["months"][0]["src"]
    out = [head("Brent crude, monthly average", "World Bank monthly Brent averages, Dec 2025 to Nov 2026.", 2), BADGE,
           '<h2 class="pagetitle">Brent crude, monthly average (World Bank)</h2>',
           '<p><span class="tag">Basis</span>monthly average <span class="tag">Unit</span>USD per barrel (nominal)</p>',
           '<ul class="notes"><li>Crude oil, UK Brent 38° API. Sources named by the World Bank: Bloomberg Finance L.P.; Energy Intelligence Group (EIG); OPEC; World Bank.</li>'
           '<li>Monthly averages only. A daily Brent series is held: the retained EIA file does not name its data provider.</li></ul>',
           '<table><caption>Brent monthly averages. <a href="WB-brent.csv">CSV</a></caption><thead><tr><th scope="col">Month</th><th scope="col" class="n">USD/bbl</th><th scope="col">Source</th><th scope="col">Events in month</th></tr></thead><tbody>']
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\n")
    wr.writerow(["month_start", "month_end", "usd_per_bbl", "event_ids", "source_file", "source_sha256", "vintage"])
    for mo in S["months"]:
        a, b = pday(mo["start"]), pday(mo["end"])
        wev = [e for e in m["events"] if e["type"] == "external_event" and a <= pday(e["date_start"]) <= b]
        out.append(f'<tr><th scope="row">{a.strftime("%b %Y")}</th><td class="n">{fmt(mo["v"], D("0.1"))}</td><td>{src_link(m, mo["src"], "../")}</td>'
                   f'<td>{" ".join(f"""<a href="{ev_href(e, "../")}">{e["id"]}</a>""" for e in wev)}</td></tr>')
        wr.writerow([a, b, mo["v"], " ".join(e["id"] for e in wev), m["sources"][mo["src"]]["key"], m["sources"][mo["src"]]["sha256"], VINTAGE])
    out.append("</tbody></table>")
    out.append('<p class="src">Source: The World Bank: Commodity Prices – History and Projections: Bloomberg Finance L.P.; EIG; OPEC; World Bank (CC BY 4.0) · '
               f'{src_link(m, key, "../")}.</p>')
    out.append(FOOT)
    return "".join(out), buf.getvalue()


def qkey(e):
    d = pday(e["date_start"])
    return f"{d.year}q{(d.month - 1) // 3 + 1}"


def ev_href(e, up=""):
    return f"{up}events-{qkey(e)}.html#{e['id']}"



def events_pages(m):
    """One page per calendar quarter (pagination rule, corrections 01.2), plus a short index page."""
    qs = {}
    for e in m["events"]:
        qs.setdefault(qkey(e), []).append(e)
    intro = ('<p>Every marker in the explorer is one of these records: a dated statement from a named source, never shown as the cause of a price move. '
             'Where a source states its own reason, its wording is quoted and marked <span class="tag">Official attribution</span>. '
             'Each record links to its source identity and gives the locator used to find it.</p>')
    nav = '<p>Quarters: ' + " · ".join(f'<a href="events-{k}.html">{k[:4]} Q{k[-1]}</a> ({len(v)})' for k, v in sorted(qs.items())) + "</p>"
    pages = {"events.html": "".join([head("Dated records (events)", "Typed, dated official records shown beside the fuel prices.", 1), BADGE,
                                     '<h2 class="pagetitle">Dated records</h2>', intro,
                                     f'<p>{len(m["events"])} records. Types: policy, publication, methodology, external event. Pages by calendar quarter of the record\'s start date:</p>',
                                     nav, FOOT])}
    for k, evs in sorted(qs.items()):
        out = [head(f"Dated records, {k[:4]} Q{k[-1]}", "Typed, dated official records shown beside the fuel prices.", 1), BADGE,
               f'<h2 class="pagetitle">Dated records, {k[:4]} Q{k[-1]}</h2>', intro, nav,
               f'<div class="scroll" tabindex="0" role="region" aria-label="Event table"><table class="wide"><caption>{len(evs)} records starting in {k[:4]} Q{k[-1]}</caption>'
               '<thead><tr><th scope="col">Id</th><th scope="col">Date</th><th scope="col">Type</th><th scope="col">Place</th><th scope="col">Record</th><th scope="col">Source and locator</th></tr></thead><tbody>']
        for e in evs:
            dt = e["date_start"] + (f" to {e['date_end']}" if e["date_end"] else "")
            lab = esc(e["label"])
            if e["attribution_text"]:
                lab += f' <span class="tag">Official attribution</span> “{esc(e["attribution_text"])}”'
            sk = src_key(e["source_file"])
            out.append(f'<tr id="{e["id"]}"><th scope="row">{e["id"]}</th><td>{dt}</td><td>{e["type"].replace("_", " ")}</td><td>{e["place"]}</td>'
                       f'<td>{lab}</td><td class="src">{src_link(m, sk)} · {esc(e["locator"])}</td></tr>')
        out.append("</tbody></table></div>")
        out.append(FOOT)
        pages[f"events-{k}.html"] = "".join(out)
    return pages


# ------------------------------------------------------------------ data files for the explorer

def ds(v, step):
    """display string: rounded once, half away from zero, from full precision; no thousands separator"""
    return None if v is None else str(q(v, step)).replace("-", "−")



def envelope(name, data):
    return json.dumps({"schema": SCHEMA, "vintage": VINTAGE, "file": name, "data": data}, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def explorer_data(m):
    """Per-view files. Every number the explorer shows is a display string made here, rounded once from full
    precision (preview R1); the browser does no rounding of rounded values. Each file is wrapped in an envelope
    and listed in meta.json with its size and SHA-256 (preview R3)."""
    sers = m["series"]
    meta = {"schema": SCHEMA, "vintage": VINTAGE, "mondays": [str(x) for x in MONDAYS], "extent_end": str(EXT_END), "series": []}
    prices = {"petrol": {"w": {}, "i": {}}, "diesel": {"w": {}, "i": {}}}
    taxes = {"petrol": {}, "diesel": {}}
    for sid, S in sers.items():
        if sid == "WB-brent":
            continue
        u, step, div = unit_disp(S)
        meta["series"].append({"id": sid, "place": S["place"], "fuel": S["fuel"], "label": S["label"], "stage": S["stage"], "basis": S["basis"],
                               "unit": u, "gaps": S["gaps"], "prov": S["prov"], "gap_state": GAP_STATE.get(sid, ""), "cur": CURRENCY.get(S["place"], "EUR"),
                               "aggregate": S["place"] == "EU27", "wholesale": sid.startswith("ZA-diesel")})
        if sid.startswith("ZA-diesel"):
            continue
        if "intervals" in S:
            prices[S["fuel"]]["i"][sid] = [[str(a), str(b), ds(v / div, step)] for a, b, v, _, _ in S["intervals"]]
        ws = []
        for i, w in enumerate(S["weeks"]):
            if w is None:
                ws.append(0)
                continue
            r = [ds(w["v"] / div, step), ds(w["eur_l"], D("0.001"))]
            ex = {}
            off = (w["d"] - MONDAYS[i]).days
            if off:
                ex["o"] = off
            if "ia" in w:
                ex["i"] = [str(w["ia"]), str(w["ib"])]
            if w["status"] == "Provisional":
                ex["s"] = 1
            if w["flags"] and not w["flags"].startswith("from CEF"):
                ex["f"] = 1 if "Tuesday" in w["flags"] else 2
            if S["place"] in CURRENCY:
                f = w.get("fx")
                if f is None:
                    ex["x"] = 0
                elif len(f["dates"]) > 1:
                    ex["n"], ex["m"] = len(f["dates"]), ds(f["rate"], D("0.000001"))
                else:
                    ex["r"] = f["raw"][0]
                    if f["age"]:
                        ex["a"] = f["age"]
            r.append(ex)
            ws.append(r)
        prices[S["fuel"]]["w"][sid] = ws
        names = []
        for w in S["weeks"]:
            if w:
                for c in w["comp"]:
                    k = c[0].split(" | ")[0] if sid == "ZA-petrol95" else c[0]
                    if k not in names:
                        names.append(k)
        tw = []
        for w in S["weeks"]:
            if w is None or not w["comp"]:
                tw.append(0)
                continue
            cm = {}
            for c in w["comp"]:
                k = c[0].split(" | ")[0] if sid == "ZA-petrol95" else c[0]
                cm[k] = cm.get(k, D(0)) + c[1]
            tw.append(" ".join([ds(cm[k] / div, step) for k in names] + [ds(cm[k] / w["v"] * 100, D("0.1")) for k in names]))
        taxes[S["fuel"]][sid] = {"n": names, "w": tw}
    sad = {sid: [[str(a), str(b), ds(v, unit_disp(sers[sid])[1])] for a, b, v, _, _ in sers[sid]["intervals"]] for sid in ("ZA-diesel005", "ZA-diesel0005")}
    za = sers["ZA-petrol95"]["intervals"]
    first = [x for x in za if x[1] + timedelta(days=1) == pday(m["adj"][0]["eff"])]
    need(len(first) == 1 and first[0][2] == m["adj"][0]["frm"], "SA bridge: opening interval")

    def milli(v):
        x = v * 1000
        need(x == x.to_integral_value(), f"SA bridge value not exact to 0.001: {v}")
        return int(x)
    for a, b in zip(m["adj"], m["adj"][1:]):
        need(a["to"] == b["frm"], "SA bridge chain")
    bridge = {"sa_dates": [str(first[0][0])] + [a["eff"] for a in m["adj"]],
              "sa_price": [milli(m["adj"][0]["frm"])] + [milli(a["to"]) for a in m["adj"]],
              "sa_parts": [[milli(a["parts"][k]) for k in ("cef_product_prices", "cef_exchange_rate", "rounding_to_cent", "cef_pump_rounding",
                                                           "delta_state_levies", "delta_slate_levy", "delta_margins", "delta_transport_zone")] for a in m["adj"]],
              "nz": {sid: [0 if w is None else [w["status"][0]] + [str(c[1]) for c in w["comp"]] for w in sers[sid]["weeks"]] for sid in ("NZ-regular", "NZ-diesel")},
              "nz_names": [c[0] for c in sers["NZ-regular"]["weeks"][0]["comp"]]}
    for sid in ("NZ-regular", "NZ-diesel"):
        need(all(w is None or [c[0] for c in w["comp"]] == bridge["nz_names"] for w in sers[sid]["weeks"]), f"{sid}: component order")
    ev = []
    for e in m["events"]:
        r = m["sources"][src_key(e["source_file"])]
        x = {"id": e["id"], "t": e["type"], "p": e["place"], "a": e["date_start"], "b": e["date_end"], "l": e["label"], "c": e["statement_class"],
             "s": r["id"], "h": r["sha256"], "k": e["locator"]}
        if e["attribution_text"]:
            x["q"] = e["attribution_text"]
        ev.append(x)
    upstream = {"brent": [{"m": mo["start"][:7], "v": ds(mo["v"], D("0.1")), "s": m["sources"][mo["src"]]["id"]} for mo in sers["WB-brent"]["months"]],
                "held": "Daily Brent (EIA) held: the retained EIA file does not name its data provider."}
    files = {"prices-petrol.json": prices["petrol"], "prices-diesel.json": prices["diesel"], "taxes-petrol.json": taxes["petrol"],
             "taxes-diesel.json": taxes["diesel"], "bridge.json": bridge, "events.json": ev, "upstream.json": upstream, "sa-diesel.json": sad}
    enc = {k: envelope(k, v) for k, v in files.items()}
    meta["files"] = {k: {"bytes": len(v.encode("utf-8")), "sha256": hashlib.sha256(v.encode("utf-8")).hexdigest()} for k, v in sorted(enc.items())}
    enc["meta.json"] = json.dumps(meta, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
    return {f"data/{k}": v for k, v in enc.items()}

IDC = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$")


def squeeze(ln):
    """drop spaces outside string and regex literals unless both neighbours are identifier characters"""
    out, i, n = [], 0, len(ln)
    while i < n:
        c = ln[i]
        prev = next((x for x in reversed(out) if x != " "), "")
        if c in "'\"":
            j = i + 1
            while ln[j] != c:
                j += 2 if ln[j] == "\\" else 1
            out.append(ln[i:j + 1]); i = j + 1; continue
        if c == "/" and (prev == "" or prev[-1] in "(,=:[!&|?{};"):
            j, cls = i + 1, False
            while cls or ln[j] != "/":
                if ln[j] == "\\":
                    j += 1
                elif ln[j] == "[":
                    cls = True
                elif ln[j] == "]":
                    cls = False
                j += 1
            j += 1
            while j < n and ln[j].isalpha():
                j += 1
            out.append(ln[i:j]); i = j; continue
        if c == " ":
            a = prev[-1:] if prev else ""
            b = ln[i + 1] if i + 1 < n else ""
            if a in IDC and b in IDC and a and b:
                out.append(" ")
            i += 1; continue
        out.append(c); i += 1
    return "".join(out)


def explorer_js():
    """fuel/explorer.js = tools/fuel_explorer.src.js with comments and indentation removed (deterministic)."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fuel_explorer.src.js"), encoding="utf-8").read()
    need("@VINTAGE@" in src and "@SCHEMA@" in src, "explorer source placeholders")
    src = src.replace("@VINTAGE@", VINTAGE).replace("@SCHEMA@", SCHEMA)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    out = "\n".join(squeeze(ln.strip()) for ln in src.split("\n") if ln.strip()) + "\n"
    need(len(out.encode("utf-8")) <= 30000, f"explorer.js over 30,000 B: {len(out.encode())}")
    return "/* Crude to pump, 2026 explorer. Generated from tools/fuel_explorer.src.js by tools/build_fuel_slice1.py; edit the source. */\n" + out


# ------------------------------------------------------------------ base page
SCHEMATIC = """<figure><svg viewBox="0 0 640 150" role="group" aria-labelledby="v7-t v7-d" class="chart schematic"><title id="v7-t">SCHEMATIC: from crude to the pump</title>
<desc id="v7-d">Schematic only, not measured flows. Crude oil price, then refined product and import costs, then wholesale and margins, then taxes and levies, then the pump price. Each box links to the view that shows it.</desc>
<text x="8" y="16" class="tick">SCHEMATIC — not measured flows</text>
<g class="lab"><a href="#v-upstream"><rect x="8" y="40" width="110" height="56" class="box"/><text x="63" y="66" text-anchor="middle">Crude</text><text x="63" y="84" text-anchor="middle" class="tick">V1 Brent</text></a>
<a href="#v-prices"><rect x="136" y="40" width="110" height="56" class="box"/><text x="191" y="66" text-anchor="middle">Product cost</text><text x="191" y="84" text-anchor="middle" class="tick">NZ, SA splits</text></a>
<a href="#v-prices"><rect x="264" y="40" width="110" height="56" class="box"/><text x="319" y="66" text-anchor="middle">Margins</text><text x="319" y="84" text-anchor="middle" class="tick">NZ, SA splits</text></a>
<a href="#v-prices"><rect x="392" y="40" width="110" height="56" class="box"/><text x="447" y="66" text-anchor="middle">Taxes</text><text x="447" y="84" text-anchor="middle" class="tick">V3</text></a>
<a href="#v-prices"><rect x="520" y="40" width="112" height="56" class="box"/><text x="576" y="66" text-anchor="middle">Pump price</text><text x="576" y="84" text-anchor="middle" class="tick">V2, V5</text></a></g>
<g class="arrow"><path d="M118 68h18M246 68h18M374 68h18M502 68h18"/></g>
<text x="8" y="130" class="tick">Timing, currency, taxes and market structure differ by place; this sketch shows order, not size.</text></svg>
<figcaption>V7 · SCHEMATIC. How the pieces connect; it does not measure flows or causes.</figcaption></figure>"""


def base_page(m):
    S = m["series"]
    last = MONDAYS[-1]
    out = [head("Crude to pump, 2026 (preview)", "Observed crude and fuel prices across the EU, UK, US, New Zealand, Japan and South Africa, Dec 2025 to Nov 2026, beside dated official records. It does not measure pass-through or attribute causes.", 1),
           BADGE, '<h2 class="pagetitle">Crude to pump, 2026</h2>',
           '<p>What petrol and diesel prices did, week by week from 1 Dec 2025 to 30 Nov 2026, in 32 places, beside the crude price and dated official records. '
           'It shows <b>what moved, when, and how much of each price is tax or charge</b> where the source publishes or permits that split. '
           'It does <b>not</b> measure pass-through or say why prices moved.</p>',
           '<ul class="legend"><li><b>Observation</b> a published value</li><li><b>Official attribution</b> a source\'s own stated reason, quoted</li>'
           '<li><b>Our calculation</b> arithmetic on published values, including every EUR reference conversion</li></ul>',
           '<details class="explain"><summary>What this is, and what it isn\'t</summary><ul class="notes">'
           '<li>Prices are not like-for-like: stage (pump, regulated retail, wholesale), grade, basis (a Monday reading, a weekly average, a regulated price in force) and taxes differ. Each value carries those labels.</li>'
           '<li>EUR figures are <b>reference conversions</b> with ECB rates: the fixing on the observation\'s reference date, the previous fixing (at most 4 days back) only when that date is a TARGET closing day, or the mean of the fixings inside a weekly-average period. Non-euro EU members use the Commission\'s published EUR values.</li>'
           '<li>Regulated prices are drawn over their legal interval; a week shows the price in force on its Monday.</li>'
           '<li>Markers are dated records with a source, never causes. Coincidence does not establish cause.</li></ul></details>']
    # explorer mount
    out.append('<section id="explorer" aria-labelledby="h-ex"><h2 id="h-ex">Explorer</h2>'
               '<p id="ex-intro">The explorer draws views V1–V6 in your browser. It loads one script (under 30 KB) and then each view\'s data file when you open that view, with sizes stated first. '
               'Every value is also in the static tables below, which need no script.</p>'
               '<p><button type="button" id="ex-open" hidden>Open the explorer</button></p><noscript><p class="dim">Scripts are off: use the tables below.</p></noscript>'
               '<div id="ex" aria-live="polite"></div></section>')
    out.append('<script>(function(){var b=document.getElementById("ex-open"),ex=document.getElementById("ex"),tm;b.hidden=false;'
               'function fail(m){clearTimeout(tm);b.disabled=false;b.textContent="Retry loading the explorer";ex.textContent=m+" The tables below are complete."}'
               'function go(){if(window.EOT_FUEL_LOADED)return;b.disabled=true;ex.textContent="Loading explorer.js…";var s=document.createElement("script");'
               's.src="explorer.js?v=' + CSS_V + '";s.onerror=function(){s.remove();fail("The explorer script failed to load.")};'
               'tm=setTimeout(function(){if(!window.EOT_FUEL_LOADED){s.remove();fail("The explorer script did not load within 20 s.")}},20000);'
               's.onload=function(){clearTimeout(tm)};document.body.appendChild(s)}'
               'b.addEventListener("click",go);if(/[?&]v=/.test(location.search))go()})();</script>')
    # default summary: latest week, all eligible places, both fuels
    out.append(f'<section id="summary" aria-labelledby="h-sum"><h2 id="h-sum">Week of {human(last)}: all places</h2>'
               '<p>The default view without a script: the latest selected week for every eligible retail series, in its own unit and as a EUR reference conversion. '
               'The EU-27 average and South African diesel (wholesale) are listed separately.</p>')
    for fuel in ("petrol", "diesel"):
        out.append(f'<div class="scroll" tabindex="0" role="region" aria-label="{fuel} summary"><table><caption>{"Petrol" if fuel == "petrol" else "Diesel"}, week of {human(last)}</caption>'
                   '<thead><tr><th scope="col">Place</th><th scope="col" class="n">Value</th><th scope="col" class="n">EUR/l</th><th scope="col">Basis / note</th></tr></thead><tbody>')
        rowsx = [x for x in S.values() if x["fuel"] == fuel and x["id"] != "WB-brent" and not x["id"].startswith("ZA-diesel") and x["place"] != "EU27"]
        rowsx.sort(key=lambda x: (x["place"] not in ("ZA", "UK", "US", "NZ"), x["label"]))
        for x in rowsx:
            w = x["weeks"][-1]
            name = x["label"].split(" (")[0]
            if w is None:
                prev = [y for y in x["weeks"] if y][-1]
                when = f"week of {human(prev['pa'])}" if "pa" in prev else human(prev["d"])
                out.append(f'<tr><th scope="row"><a href="t/{x["id"]}.html">{esc(name)}</a></th><td class="n">—</td><td class="n">—</td>'
                           f'<td class="dim">{esc(GAP_STATE[x["id"]])}; last: {val_disp(x, prev["v"])} ({when})</td></tr>')
                continue
            note = x["basis"]
            if "ia" in w:
                note = f"regulated, in force {human(w['ia'])}–{human(w['ib'])}"
            if w["status"] == "Provisional":
                note += "; provisional"
            out.append(f'<tr><th scope="row"><a href="t/{x["id"]}.html">{esc(name)}</a></th><td class="n">{val_disp(x, w["v"])}</td>'
                       f'<td class="n">{fmt(w["eur_l"], D("0.001"))}</td><td>{esc(note)}</td></tr>')
        out.append("</tbody></table></div>")
    # aggregate + SA diesel + Brent
    agg = [S["EU-EU27-petrol"]["weeks"][-1], S["EU-EU27-diesel"]["weeks"][-1]]
    out.append(f'<p>EU-27 weighted average (Commission aggregate, not a country): <a href="t/EU-EU27-petrol.html">Euro-super 95 {fmt(agg[0]["eur_l"], D("0.001"))} EUR/l</a>, '
               f'<a href="t/EU-EU27-diesel.html">diesel {fmt(agg[1]["eur_l"], D("0.001"))} EUR/l</a>. The euro-area average is held: its label still says Euro Area 20 after Bulgaria joined.</p>')
    d5, d05 = S["ZA-diesel005"]["weeks"][-1], S["ZA-diesel0005"]["weeks"][-1]
    out.append(f'<p>South African diesel, regulated <b>wholesale</b> list price (not a pump price), in force on {human(last)}: '
               f'<a href="t/ZA-diesel005.html">0.05% S {val_disp(S["ZA-diesel005"], d5["v"])}</a>, <a href="t/ZA-diesel0005.html">0.005% S {val_disp(S["ZA-diesel0005"], d05["v"])}</a>.</p>')
    out.append("</section>")
    # upstream
    br = S["WB-brent"]["months"]
    out.append('<section id="v-upstream" aria-labelledby="h-up"><h2 id="h-up">Crude: Brent, monthly average</h2><p>' +
               ", ".join(f'{pday(x["start"]).strftime("%b %Y")} {fmt(x["v"], D("0.1"))}' for x in br) +
               ' USD/bbl. <a href="t/WB-brent.html">Table</a>. Daily Brent is held: the retained EIA file does not name its data provider.</p></section>')
    # schematic
    out.append('<section id="v-prices" aria-labelledby="h-v7"><h2 id="h-v7">How the pieces connect</h2>' + SCHEMATIC + "</section>")
    # coverage
    out.append('<section id="coverage" aria-labelledby="h-cov"><h2 id="h-cov">Coverage</h2>'
               '<div class="scroll" tabindex="0" role="region" aria-label="Coverage table"><table><caption>Weeks with a value, out of 53 selected weeks, and every gap by state. Each name links to its weekly table.</caption>'
               '<thead><tr><th scope="col">Series</th><th scope="col" class="n">Weeks</th><th scope="col">Gaps</th></tr></thead><tbody>')
    for sid, x in sorted(S.items(), key=lambda kv: kv[1]["label"]):
        if sid == "WB-brent":
            out.append(f'<tr><th scope="row"><a href="t/WB-brent.html">{esc(x["label"])}</a></th><td class="n">12 months</td><td>—</td></tr>')
            continue
        g = "; ".join(f"{human(pday(d))}: {GAP_STATE[sid]}" for d in x["gaps"]) or "—"
        out.append(f'<tr><th scope="row"><a href="t/{sid}.html">{esc(x["label"])}</a></th><td class="n">{53 - len(x["gaps"])}</td><td>{esc(g)}</td></tr>')
    out.append('<tr><th scope="row">Brent crude, daily (EIA)</th><td class="n">—</td><td>held: data provider not named in retained files</td></tr>'
               '<tr><th scope="row">Euro-area weighted average</th><td class="n">—</td><td>held: membership not stated</td></tr>'
               "</tbody></table></div></section>")
    # events (non-EU-tax records in full; EU tax records counted per member, full list on events.html)
    nonEU = [e for e in m["events"] if not (e["type"] == "policy" and e["place"] in EU_NAMES and "adopts the euro" not in e["label"])]
    eu_tax = [e for e in m["events"] if e not in nonEU]
    out.append('<section id="events" aria-labelledby="h-ev"><h2 id="h-ev">Dated records</h2>'
               f'<p>{len(m["events"])} typed records: policy, publication, methodology and external event. Markers are dated records with a source, never causes. '
               '<a href="events.html">Full table of all records</a>.</p>'
               '<div class="scroll" tabindex="0" role="region" aria-label="Records"><table class="wide"><caption>Records outside the EU tax-rate tables</caption><thead><tr><th scope="col">Id</th><th scope="col">Date</th><th scope="col">Type</th><th scope="col">Record</th></tr></thead><tbody>')
    for e in nonEU:
        dt = e["date_start"] + (f" to {e['date_end']}" if e["date_end"] else "")
        lab = esc(e["label"])
        if e["attribution_text"]:
            lab += f' <span class="tag">Official attribution</span> “{esc(e["attribution_text"])}”'
        out.append(f'<tr><th scope="row"><a href="{ev_href(e)}">{e["id"]}</a></th><td>{dt}</td><td>{e["type"].replace("_", " ")}</td><td>{lab}</td></tr>')
    out.append("</tbody></table></div>")
    cnt = {}
    for e in eu_tax:
        cnt[e["place"]] = cnt.get(e["place"], 0) + 1
    out.append(f'<p>EU tax-rate records from the Commission\'s tables: {len(eu_tax)}, by member: ' +
               ", ".join(f"{k} {v}" for k, v in sorted(cnt.items())) + '. Each is listed on the <a href="events.html">full table</a>.</p></section>')
    out.append('<section id="credits" aria-labelledby="h-cr"><h2 id="h-cr">Sources, licences and changes</h2>' + credits_html() +
               '<p class="src">Built by <code>tools/build_fuel_slice1.py</code> from pinned research files; extraction by <code>fuel-programme/code/extract_slice1_v1.py</code>. '
               'Specification 01.1 with corrections 01.2. Manual screen-reader check: not done (deferred).</p>'
               '<p>Identities of every source, data and code file: <a href="provenance.html">fuel provenance</a>. ECB rates used, unmodified: '
               + ", ".join(f'<a href="fx/{c}.html">{c}</a>' for c in sorted(set(CURRENCY.values()))) +
               '. South African regulated intervals: <a href="t/ZA-intervals.html">all intervals</a>.</p></section>')
    out.append(FOOT)
    return "".join(out)


# ------------------------------------------------------------------ render

def render(root):
    inp = read_inputs(root)
    m = model(inp)
    files = {"index.html": base_page(m), "provenance.html": provenance_page(m, inp), **events_pages(m), **{k: v for k, v in fx_pages(m).items()}}
    files["t/ZA-intervals.html"], files["t/ZA-intervals.csv"] = intervals_page(m)
    for sid, S in m["series"].items():
        if sid == "WB-brent":
            files["t/WB-brent.html"], files["t/WB-brent.csv"] = brent_page(m)
            continue
        files[f"t/{sid}.html"], files[f"t/{sid}.csv"] = table_page(m, S)
    files.update(explorer_data(m))
    files["explorer.js"] = explorer_js()
    return {f"{OUT_DIR}/{k}": v.encode("utf-8") for k, v in files.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--out", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    try:
        files = render(a.inputs)
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    if a.check:
        bad = [p for p, b in files.items() if not os.path.isfile(os.path.join(a.out, p)) or open(os.path.join(a.out, p), "rb").read() != b]
        gen = {p for p in files}
        extra = [os.path.relpath(os.path.join(dp, f), a.out) for dp, _, fs in os.walk(os.path.join(a.out, OUT_DIR)) for f in fs]
        stray = [p for p in extra if p not in gen and p != f"{OUT_DIR}/fuel.css"]
        if bad or stray:
            print(f"CHECK FAILED: differing {bad[:5]} ({len(bad)}); stray {stray[:5]}", file=sys.stderr)
            return 1
        print(f"CHECK OK: {len(PINS)} inputs and {len(CODE_PINS)} research script verified, {len(files)} outputs byte-identical")
        return 0
    for p, b in files.items():
        full = os.path.join(a.out, p)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(b)
    print(f"BUILT {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
