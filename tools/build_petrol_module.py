#!/usr/bin/env python3
"""Build the petrol module of The Economics of Things from pinned, reviewed research files.

Standard library only. Two modes:

  build    python3 tools/build_petrol_module.py --inputs RESEARCH_ROOT
           Verifies every input against its pin, validates it, and writes
           petrol.html, assets/petrol/petrol-module.json and
           assets/petrol/catalogue.json deterministically.

  --check  python3 tools/build_petrol_module.py --inputs RESEARCH_ROOT --check
           Read-only. Rebuilds the same files in a temporary directory and
           compares them byte for byte with the committed copies. Exits 1 on
           any mismatch or input failure. Never writes tracked files.

RESEARCH_ROOT is the shared research folder (or the private archive's
research/ directory). The research inputs are not in this public repository.
Any failure exits non-zero with a message and writes nothing.
"""
import argparse, csv, hashlib, html, io, json, math, os, re, sys, tempfile
from decimal import Decimal as D, ROUND_HALF_UP

SCHEMA = "eot-petrol-module/1"
LAST_VERIFIED = "4 Dec 2026"   # changed deliberately, never from the clock
PINS = {
    "petrol-case/data/composition_petrol95_gauteng.csv": (937, "1779ed3dcd236f117a891c4ac6806cb934bda8f78638f1c4a37f1181e0ac7045"),
    "petrol-case/data/monthly_reconciliation_2026.csv": (5298, "c452f9034b5dcf1a17013f7679014f8e379ba003be969491aaa491fb051ede53"),
    "petrol-case/data/monthly_summary_2026.json": (3448, "3892230be1b910bf2d008e873bbf18dab924178d470124bc2826ee5894132e6f"),
    "petrol-case/data/cpi_fuel_series_2026-v1.1.csv": (3229, "8219a92ea5c3dcf199f64bf0551d316ea27cde35fd77f2f1f2688d9d736be690"),
    "petrol-case/data/cpi_deciles_2026.csv": (2204, "01445d6a7dce1f0ee23ec1619faae7a2002cda00af8b04d868e1367fee86e704"),
    "GPT-CURRENT-SOURCE-REGISTER-2026-12-04.csv": (23681, "3849557cfd44804107aaf7b5180b9b334ab83352344bc4d2a9d5d3b912f05f7d"),
}
# research code that produced the pinned data files: verified by identity, recorded in the catalogue, not executed here
CODE_PINS = {
    "petrol-case/code/reconcile.py": (4243, "7ffdad8db8d4d8ac97845e599048018acdf96523dce2e98e9c8e3b7086698b3d"),
    "petrol-case/code/parse_releases.py": (5893, "3e82de37648a329b9274dd86b8647fbb2e92cfdef42271e0f92d015e599d9a5a"),
    "petrol-case/code/reconcile_monthly.py": (14180, "177b376f0dc1ecca29e6ba5a95c3a5ea2ea39faad58f8387ce26fd752b25902f"),
    "petrol-case/code/cpi_fuel_series_v1_1.py": (14971, "cb7bbe3955ee229b3476fa331750cf08906decbf53a501d03c8de2e4092cbf0e"),
    "petrol-case/code/cpi_deciles.py": (8832, "80a7eadba84ae82a6151382fbd484841cf4833e941a9bcd226dc6370dfbc829a"),
}
# sources behind the module (current source register); excluded: SRC-015, 018, 020, 021 (register: not used in calculations)
USED_SOURCES = ["SRC-%03d" % i for i in list(range(1, 15)) + [16, 17, 19] + list(range(22, 37))]
METHOD = {"source": "SRC-022", "title": "Stats SA, Consumer Price Index: Sources and Methods 2026 (Report 01-41-01)",
          "sections": "sections 8.1.1 and 8.2.3 (index formula and additive contributions); section 4.3 and Annexure 1 (fuel and lubricants hierarchy)"}
REVIEWS = {
    "pump price": ("petrol-case/CLAUDE-PETROL-CASE-STEP1-PUMP-PRICE-v1.1-2026-12-04.md", "petrol-case/GPT-PETROL-STEP1-REVIEW-2026-12-04.md"),
    "2026 adjustments": ("petrol-case/CLAUDE-PETROL-CASE-STEP2-MONTHLY-v1.1-2026-12-04.md", "petrol-case/GPT-PETROL-STEP2-V11-AND-STEP3-INTERIM-REVIEW-2026-12-04.md"),
    "fuel in CPI": ("petrol-case/CLAUDE-PETROL-CASE-STEP3-CPI-v1.1-2026-12-04.md", "petrol-case/GPT-PETROL-STEP3-V11-RECHECK-2026-12-04.md"),
    "deciles": ("petrol-case/CLAUDE-PETROL-CASE-STEP3B-DECILES-v1.1-2026-12-04.md", "petrol-case/GPT-PETROL-STEP3B-V11-AND-SYNTHESIS-RECHECK-2026-12-04.md"),
    "wording": ("petrol-case/CLAUDE-PETROL-CASE-SYNTHESIS-v1.1-2026-12-04.md", "petrol-case/GPT-PETROL-SYNTHESIS-V11-RECHECK-2026-12-04.md"),
    "page specification": ("website/CLAUDE-SITE-ASSESSMENT-01-PETROL-MODULE-v1.1-2026-12-04.md", "website/GPT-SITE-ASSESSMENT-01-V11-RECHECK-2026-12-04.md"),
}
MONTHS = ["202512", "202601", "202602", "202603", "202604", "202605", "202606", "202607", "202608", "202609", "202610"]
MON = {"01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun", "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec"}
MON_NUM = {v: k for k, v in MON.items()}
RELEASES = ["CEF-2026-%s-Change-%s" % x for x in [
    ("01", "07-Jan-2026"), ("02", "04-Feb-2026"), ("03", "04-Mar-2026"), ("04", "01-Apr-2026"), ("05", "06-May-2026"), ("06", "03-Jun-2026"),
    ("07", "01-Jul-2026"), ("08", "05-Aug-2026"), ("09", "02-Sep-2026"), ("10", "07-Oct-2026"), ("11", "04-Nov-2026"), ("12", "02-Dec-2026")]]
BASELINE = "CEF-2025-12-Change-03-Dec-2025"
STATSSA_POLICY = "https://www.statssa.gov.za/?page_id=425"
OUTPUTS = ["petrol.html", "provenance.html", "assets/petrol/petrol-module.json", "assets/petrol/catalogue.json"]


class Fail(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Fail(msg)


def dec(s, what):
    try:
        v = D(str(s).strip())
    except Exception:
        raise Fail("not a number: %s = %r" % (what, s))
    need(v.is_finite(), "non-finite number: %s" % what)
    return v


def read_inputs(root):
    data = {}
    for rel, (size, sha) in PINS.items():
        p = os.path.join(root, rel)
        need(os.path.isfile(p), "missing input: " + rel)
        b = open(p, "rb").read()
        need(len(b) == size and hashlib.sha256(b).hexdigest() == sha, "input does not match its pin: " + rel)
        data[rel] = b.decode("utf-8")
    for rel, (size, sha) in CODE_PINS.items():
        p = os.path.join(root, rel)
        need(os.path.isfile(p), "missing research code: " + rel)
        b = open(p, "rb").read()
        need(len(b) == size and hashlib.sha256(b).hexdigest() == sha, "research code does not match its recorded identity: " + rel)
    return data


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def eff_date(release):
    m = re.search(r"Change-(\d\d)-([A-Z][a-z]{2})-(\d{4})$", release)
    need(m and m.group(2) in MON_NUM, "cannot read effective date from " + release)
    return "%s-%s-%s" % (m.group(3), MON_NUM[m.group(2)], m.group(1))


def human_date(iso):
    y, m, d = iso.split("-")
    return "%d %s %s" % (int(d), MON[m], y)


def mlabel(yyyymm):
    return "%s %s" % (MON[yyyymm[4:]], yyyymm[:4])


def q(v, places):
    return v.quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP)


def num(v, places, sign=False):
    s = "{:,.{p}f}".format(q(v, places), p=places)
    if sign and v > 0:
        s = "+" + s
    return s.replace("-", "−")


def esc(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- validate and model

def model(inp):
    comp = rows(inp["petrol-case/data/composition_petrol95_gauteng.csv"])
    need(len(comp) == 14, "composition: expected 14 rows")
    groups = {}
    for r in comp:
        groups.setdefault(r["group"], D(0))
        groups[r["group"]] += dec(r["dec2026"], "composition " + r["component"])
    order = [("Basic Fuel Price (import parity)", "Basic Fuel Price (BFP)"), ("State levy", "State levies"),
             ("Regulated industry margin", "Industry margins"), ("Slate (recovers past under-recoveries)", "Slate levy"),
             ("Transport to inland zone", "Transport to the inland zone"), ("Rounding", "Pump rounding")]
    need(set(groups) == set(g for g, _ in order), "composition: unexpected groups %s" % sorted(groups))
    litre_total = sum(groups.values())

    rec = rows(inp["petrol-case/data/monthly_reconciliation_2026.csv"])
    need([r["release"] for r in rec] == RELEASES, "adjustments: releases missing, duplicated or out of order")
    path = [{"release": BASELINE, "effective": eff_date(BASELINE), "price_cl": dec(rec[0]["from_retail"], "baseline"), "change_cl": None}]
    for r in rec:
        frm, to, ch = dec(r["from_retail"], "from"), dec(r["to_retail"], "to"), dec(r["published_change"], "change")
        need(frm == path[-1]["price_cl"], "adjustments: chain breaks at " + r["release"])
        need(to - frm == ch, "adjustments: published change inconsistent at " + r["release"])
        path.append({"release": r["release"], "effective": eff_date(r["release"]), "price_cl": to, "change_cl": ch})
    need(litre_total == path[-1]["price_cl"], "composition does not sum to the 2 Dec 2026 price")

    summ = json.loads(inp["petrol-case/data/monthly_summary_2026.json"])
    c = summ["contributions_cef_adjustment_basis_cl"]
    need(set(c) == {"cef_international_product_prices", "cef_exchange_rate", "rounding_of_over_under_recoveries",
                    "cef_adjustment_table_pump_rounding", "named_state_levy_adjustments", "named_slate_levy_adjustments",
                    "named_margin_adjustments", "named_transport_zone_adjustment"}, "split: unexpected contribution keys")
    cv = {k: dec(v, "split " + k) for k, v in c.items()}
    rounding = cv["rounding_of_over_under_recoveries"] + cv["cef_adjustment_table_pump_rounding"]
    split = [("International product prices", cv["cef_international_product_prices"], 3),
             ("Exchange rate", cv["cef_exchange_rate"], 3),
             ("State levies", cv["named_state_levy_adjustments"], 2),
             ("Slate levy", cv["named_slate_levy_adjustments"], 2),
             ("Industry margins", cv["named_margin_adjustments"], 1),
             ("Transport to the inland zone", cv["named_transport_zone_adjustment"], 1),
             ("Rounding (grouped)", rounding, 3)]
    split_total = sum(v for _, v, _ in split)
    net = path[-1]["price_cl"] - path[0]["price_cl"]
    need(split_total == D("531.000") == net == dec(summ["net_change_cl"], "net"), "split does not sum exactly to the net change")
    need(rounding == dec(summ["rounding"]["combined_cef_basis_cl"], "rounding"), "split: grouped rounding mismatch")
    need(summ["diagnostics_not_additive_with_contributions"]["months_with_nonzero_bridge_residual"] == ["CEF-2026-04-Change-01-Apr-2026"],
         "diagnostics: unexpected bridge-residual months")

    cpi = rows(inp["petrol-case/data/cpi_fuel_series_2026-v1.1.csv"])
    need([r["month"] for r in cpi] == MONTHS, "CPI: months missing, duplicated or out of order")
    fuel = []
    for r in cpi:
        env = r["fuel_contrib_annual_envelope_pp"].split(" to ")
        need(len(env) == 2, "CPI: envelope format")
        fuel.append({"month": r["month"], "pdf": r["pdf"],
                     "headline": dec(r["headline_yoy_pub"], "headline"), "fuel_yoy": dec(r["fuel_yoy_pub"], "fuel yoy"),
                     "contrib": dec(r["fuel_contrib_annual_pp"], "fuel contrib"),
                     "lo": dec(env[0], "env lo"), "hi": dec(env[1], "env hi"),
                     "petrol": dec(r["petrol_contrib_annual_pp"], "petrol"), "diesel": dec(r["diesel_contrib_annual_pp"], "diesel")})
        need(fuel[-1]["lo"] <= fuel[-1]["contrib"] <= fuel[-1]["hi"], "CPI: contribution outside its envelope " + r["month"])

    dcl = rows(inp["petrol-case/data/cpi_deciles_2026.csv"])
    need([r["month"] for r in dcl] == MONTHS, "deciles: months missing, duplicated or out of order")
    deciles = []
    for r, f in zip(dcl, fuel):
        rates = [dec(r["d%d_yoy_pub" % i], "decile %d" % i) for i in range(1, 11)]
        hi, lo = max(rates), min(rates)
        top = [i + 1 for i, v in enumerate(rates) if v == hi]
        bot = [i + 1 for i, v in enumerate(rates) if v == lo]
        need(int(r["highest_yoy_decile"]) in top and int(r["lowest_yoy_decile"]) in bot, "deciles: export disagrees with recomputed ties " + r["month"])
        need(dec(r["headline_yoy_pub"], "headline") == f["headline"], "deciles: headline differs from CPI file " + r["month"])
        deciles.append({"month": r["month"], "rates": rates, "highest": top, "lowest": bot,
                        "gap": rates[9] - rates[0], "headline": f["headline"]})

    reg = {r["source_id"]: r for r in rows(inp["GPT-CURRENT-SOURCE-REGISTER-2026-12-04.csv"])}
    by_file = {os.path.basename(r["relative_path"]): r for r in reg.values() if r["relative_path"]}
    for p in path:
        need(p["release"] + ".pdf" in by_file, "register: no source for " + p["release"])
        p["url"] = by_file[p["release"] + ".pdf"]["source_url"]
    for f in fuel:
        need(f["pdf"] in by_file, "register: no source for " + f["pdf"])
        f["url"] = by_file[f["pdf"]]["source_url"]
    # fixed statements in the page text, checked against the data
    levy = {r["component"]: dec(r["dec2026"], "c") for r in comp}
    need(levy["Fuel levy (General Fuel Levy incl. carbon fuel levy)"] == 329 and levy["RAF levy"] == 225 and levy["Customs & excise duty"] == 4
         and levy["Petroleum products levy"] == D("0.330"), "text claim: levy components")
    slate = [dec(r["delta_slate_levy"], "slate") for r in rec]
    need(all(v == 0 for v in slate[:4]) and slate[4] == D("122.7"), "text claim: slate zero through April, 122.70 from May")
    need(eff_date(RELEASES[4]) == "2026-05-06", "text claim: May effective date")
    for sid in USED_SOURCES:
        need(sid in reg, "register: missing " + sid)
        r = reg[sid]
        need((r["retained_bytes"] == "yes") == bool(r["sha256"]) and (r["retained_bytes"] in ("yes", "no")), "register: retained/hash inconsistent for " + sid)

    return {"groups": [(lab, groups[g]) for g, lab in order], "litre_total": litre_total, "path": path, "split": split,
            "split_total": split_total, "rounding_parts": (cv["rounding_of_over_under_recoveries"], cv["cef_adjustment_table_pump_rounding"]),
            "fuel": fuel, "deciles": deciles, "reg": reg,
            "summary": {"rises": dec(summ["sum_of_increases_cl"], "rises"), "falls": dec(summ["sum_of_decreases_cl"], "falls"),
                        "pct": dec(summ["net_change_pct"], "pct")}}


# ---------------------------------------------------------------- SVG charts (static)

def svg_open(id_, w, h, title, desc):
    return ['<svg viewBox="0 0 %d %d" role="img" aria-labelledby="%s-t %s-d" class="chart">' % (w, h, id_, id_),
            '<title id="%s-t">%s</title>' % (id_, esc(title)), '<desc id="%s-d">%s</desc>' % (id_, esc(desc))]


def chart_litre(m):
    W, L, R, rowh = 640, 236, 70, 30
    vals = m["groups"]
    H = 20 + rowh * len(vals) + 24
    vmax = D(1500)
    x0 = L + 8
    sc = lambda v: float(v) / float(vmax) * (W - L - R)
    out = svg_open("litre", W, H, "What a litre of Petrol 95 in Gauteng was made of, 2 Dec 2026",
                   "Horizontal bars in cents per litre: " + "; ".join("%s %s" % (l, num(v, 2)) for l, v in vals) + ".")
    for t in (0, 500, 1000, 1500):
        x = x0 + sc(t)
        out.append('<line class="grid" x1="%.0f" y1="12" x2="%.0f" y2="%d"/><text class="tick" x="%.0f" y="%d" text-anchor="middle">%s</text>' % (x, x, H - 22, x, H - 6, "{:,}".format(t)))
    for i, (lab, v) in enumerate(vals):
        y = 20 + i * rowh
        w = sc(abs(v))
        x = x0 if v >= 0 else x0 - max(w, 2)
        cls = "bar" if v >= 0 else "bar neg"
        out.append('<text class="lab" x="%d" y="%.0f" text-anchor="end">%s</text>' % (L, y + 15, esc(lab)))
        out.append('<rect class="%s" x="%.0f" y="%d" width="%.0f" height="18"/>' % (cls, x, y + 2, max(w, 2)))
        out.append('<text class="val" x="%.0f" y="%.0f">%s</text>' % (x0 + max(w, 2) + 6, y + 15, num(v, 2)))
    out.append('<text class="tick" x="%d" y="%d" text-anchor="end">c/l</text></svg>' % (W - 4, H - 6))
    return "".join(out)


def days(iso):
    y, mo, d = (int(x) for x in iso.split("-"))
    import datetime
    return (datetime.date(y, mo, d) - datetime.date(2025, 12, 3)).days


def chart_path(m):
    W, H, L, R, T, B = 640, 300, 56, 70, 16, 40
    p = m["path"]
    span = days(p[-1]["effective"])
    ymin, ymax = 2000, 3100
    X = lambda dd: L + dd / span * (W - L - R)
    Y = lambda v: T + (ymax - float(v)) / (ymax - ymin) * (H - T - B)
    out = svg_open("path", W, H, "Regulated pump price of Petrol 95 in Gauteng, 3 Dec 2025 to 2 Dec 2026",
                   "Step chart in rand per litre. The price changes only on the twelve 2026 effective dates: "
                   + "; ".join("%s R%s" % (human_date(x["effective"]), num(x["price_cl"] / 100, 2)) for x in p) + ".")
    for v in (2000, 2200, 2400, 2600, 2800, 3000):
        out.append('<line class="grid" x1="%d" y1="%.0f" x2="%d" y2="%.0f"/><text class="tick" x="%d" y="%.0f" text-anchor="end">R%s</text>' % (L, Y(v), W - R, Y(v), L - 6, Y(v) + 4, num(D(v) / 100, 0)))
    d = []
    for i, x in enumerate(p):
        xx = X(days(x["effective"]))
        if i == 0:
            d.append("M%.0f %.0f" % (xx, Y(x["price_cl"])))
        else:
            d.append("H%.0f V%.0f" % (xx, Y(x["price_cl"])))
    out.append('<path class="step" d="%s"/>' % " ".join(d))
    xe = X(span)
    out.append('<path class="step stub" d="M%.0f %.0f H%.0f"/>' % (xe, Y(p[-1]["price_cl"]), xe + 30))
    for x in p:
        out.append('<circle class="pt" cx="%.0f" cy="%.0f" r="3"/>' % (X(days(x["effective"])), Y(x["price_cl"])))
    pk = max(p, key=lambda z: z["price_cl"])
    for x, anc, dx, dy in ((p[0], "start", 6, -8), (pk, "middle", 0, -8), (p[-1], "start", 8, -8)):
        out.append('<text class="val" x="%.0f" y="%.0f" text-anchor="%s">R%s</text>' % (X(days(x["effective"])) + dx, Y(x["price_cl"]) + dy, anc, num(x["price_cl"] / 100, 2)))
    for iso, lab in (("2025-12-03", "Dec 2025"), ("2026-04-01", "Apr 2026"), ("2026-08-05", "Aug 2026"), ("2026-12-02", "Dec 2026")):
        out.append('<text class="tick" x="%.0f" y="%d" text-anchor="middle">%s</text>' % (X(days(iso)), H - 18, lab))
    out.append('<text class="tick" x="%.0f" y="%.0f" text-anchor="end">in force from 2 Dec →</text></svg>' % (xe + 30, Y(p[-1]["price_cl"]) + 18))
    return "".join(out)


def chart_split(m):
    W, H, L, R, T, B = 640, 320, 50, 16, 20, 56
    items = m["split"] + [("Net change", m["split_total"], 3)]
    n = len(items)
    ymin, ymax = 0, 600
    Y = lambda v: T + (ymax - float(v)) / (ymax - ymin) * (H - T - B)
    bw = (W - L - R) / n
    out = svg_open("split", W, H, "CEF's accounting split of the +531 c/l net change in 2026",
                   "Waterfall in cents per litre, signed: " + "; ".join("%s %s" % (l, num(v, p, True)) for l, v, p in items) + ". Not an explanation of causes.")
    for v in (0, 100, 200, 300, 400, 500, 600):
        out.append('<line class="grid" x1="%d" y1="%.0f" x2="%d" y2="%.0f"/><text class="tick" x="%d" y="%.0f" text-anchor="end">%d</text>' % (L, Y(v), W - R, Y(v), L - 6, Y(v) + 4, v))
    run = D(0)
    for i, (lab, v, p) in enumerate(items):
        x = L + i * bw + 6
        if lab == "Net change":
            a, b, cls = D(0), v, "bar total"
        else:
            a, b = run, run + v
            cls = "bar" if v >= 0 else "bar neg"
            run = b
        top, bot = Y(max(a, b)), Y(min(a, b))
        out.append('<rect class="%s" x="%.0f" y="%.0f" width="%.0f" height="%.0f"/>' % (cls, x, top, bw - 12, max(bot - top, 1.5)))
        out.append('<text class="val" x="%.0f" y="%.0f" text-anchor="middle">%s</text>' % (x + (bw - 12) / 2, top - 5, num(v, p, True)))
        lines = {"International product prices": ["Product", "prices"], "Exchange rate": ["Exchange", "rate"], "State levies": ["State", "levies"],
                 "Slate levy": ["Slate", "levy"], "Industry margins": ["Margins"], "Transport to the inland zone": ["Zone", "transport"],
                 "Rounding (grouped)": ["Rounding"], "Net change": ["Net", "change"]}[lab]
        for j, ln in enumerate(lines):
            out.append('<text class="lab" x="%.0f" y="%d" text-anchor="middle">%s</text>' % (x + (bw - 12) / 2, H - B + 16 + 13 * j, esc(ln)))
    out.append("</svg>")
    return "".join(out)


def chart_fuel(m):
    W, H, L, R, T, B = 640, 260, 50, 16, 20, 40
    f = m["fuel"]
    ymin, ymax = -0.6, 1.8
    Y = lambda v: T + (ymax - float(v)) / (ymax - ymin) * (H - T - B)
    bw = (W - L - R) / len(f)
    out = svg_open("fuel", W, H, "Fuel's direct contribution to annual all-urban CPI inflation, Dec 2025 to Oct 2026",
                   "Bars in percentage points of the headline annual rate: " + "; ".join("%s %s pp" % (mlabel(x["month"]), num(x["contrib"], 2, True)) for x in f) + ".")
    for v in (-0.5, 0, 0.5, 1.0, 1.5):
        out.append('<line class="grid%s" x1="%d" y1="%.0f" x2="%d" y2="%.0f"/><text class="tick" x="%d" y="%.0f" text-anchor="end">%s</text>' % (" zero" if v == 0 else "", L, Y(v), W - R, Y(v), L - 6, Y(v) + 4, num(D(str(v)), 1)))
    for i, x in enumerate(f):
        xx = L + i * bw + 5
        a, b = Y(max(x["contrib"], 0)), Y(min(x["contrib"], 0))
        out.append('<rect class="%s" x="%.0f" y="%.0f" width="%.0f" height="%.0f"/>' % ("bar" if x["contrib"] >= 0 else "bar neg", xx, a, bw - 10, max(b - a, 1.5)))
        ty = a - 5 if x["contrib"] >= 0 else b + 13
        out.append('<text class="val" x="%.0f" y="%.0f" text-anchor="middle">%s</text>' % (xx + (bw - 10) / 2, ty, num(x["contrib"], 2, True)))
        out.append('<text class="tick" x="%.0f" y="%d" text-anchor="middle">%s</text>' % (xx + (bw - 10) / 2, H - 22, MON[x["month"][4:]]))
    out.append('<text class="tick" x="%d" y="%d">pp</text><text class="tick" x="%d" y="%d" text-anchor="end">2025–2026</text></svg>' % (4, 14, W - R, H - 6))
    return "".join(out)


def chart_deciles(m):
    W, H, L, R, T, B = 640, 260, 46, 120, 16, 36
    dd = m["deciles"]
    ymin, ymax = 2.0, 6.0
    X = lambda i: L + i * (W - L - R) / (len(dd) - 1)
    Y = lambda v: T + (ymax - float(v)) / (ymax - ymin) * (H - T - B)
    series = [("Decile 10 (highest spending)", "s10", [x["rates"][9] for x in dd]),
              ("All urban (headline)", "sh", [x["headline"] for x in dd]),
              ("Decile 1 (lowest spending)", "s1", [x["rates"][0] for x in dd])]
    out = svg_open("dec", W, H, "Annual CPI inflation for the lowest- and highest-spending deciles and the all-urban headline",
                   "Lines in annual percent change, Dec 2025 to Oct 2026. "
                   + " ".join("%s: %s." % (n, ", ".join(num(v, 1) for v in vs)) for n, _, vs in series)
                   + " All ten deciles are in the tables below.")
    for v in (2, 3, 4, 5, 6):
        out.append('<line class="grid" x1="%d" y1="%.0f" x2="%d" y2="%.0f"/><text class="tick" x="%d" y="%.0f" text-anchor="end">%d%%</text>' % (L, Y(v), W - R, Y(v), L - 6, Y(v) + 4, v))
    for n, cls, vs in series:
        out.append('<polyline class="ln %s" points="%s"/>' % (cls, " ".join("%.0f,%.0f" % (X(i), Y(v)) for i, v in enumerate(vs))))
        lab = {"s10": "D10", "sh": "All urban", "s1": "D1"}[cls]
        out.append('<text class="lab end" x="%.0f" y="%.0f">%s %s%%</text>' % (X(len(dd) - 1) + 8, Y(vs[-1]) + 4 + {"s10": -4, "sh": 0, "s1": 4}[cls], lab, num(vs[-1], 1)))
    for i, x in enumerate(dd):
        if i % 2 == 0 or i == len(dd) - 1:
            out.append('<text class="tick" x="%.0f" y="%d" text-anchor="middle">%s</text>' % (X(i), H - 14, MON[x["month"][4:]]))
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- page

def cite(url, text):
    return '<a href="%s">%s</a>' % (esc(url), esc(text))


def page(m):
    p, f, dd, reg = m["path"], m["fuel"], m["deciles"], m["reg"]
    peak = max(p, key=lambda z: z["price_cl"])
    oct_ = f[-1]
    feb = next(x for x in f if x["month"] == "202602")
    s = m["summary"]
    cef_dec = p[-1]["url"]
    H = []
    a = H.append
    a('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
      '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&amp;family=IBM+Plex+Mono:wght@400;500&amp;display=swap">\n'
      '<link rel="stylesheet" href="style.css?v=202612041321">\n<link rel="icon" href="assets/brand/favicon.ico" sizes="16x16 32x32 48x48">\n'
      '<link rel="icon" href="assets/brand/eot-mark-small.svg" type="image/svg+xml">\n<link rel="apple-touch-icon" href="assets/brand/apple-touch-icon.png">\n'
      '<title>The Economics of Things — Petrol and inflation, 2026</title>\n'
      '<meta name="description" content="What a litre of petrol in Gauteng was made of on 2 December 2026, how its regulated price moved through 2026, and what fuel contributed to measured inflation, from official records.">\n'
      '</head>\n<body class="module">\n<header class="top">\n  <h1><a href="index.html"><picture><source media="(max-width:480px)" srcset="assets/brand/eot-mark-small.svg"><img class="brand-mark" src="assets/brand/eot-mark.svg" width="32" height="32" alt=""></picture>The Economics of Things</a></h1>\n'
      '  <div class="promise">Petrol and inflation, 2026</div>\n  <nav aria-label="Pages">\n    <a href="index.html">Home</a>\n    <a href="petrol.html" aria-current="page">Petrol</a>\n    <a href="fuel/index.html">Fuel</a>\n    <a href="sources.html">Sources</a>\n  </nav>\n</header>\n<main>\n')
    a('<p class="kicker">Historical snapshot · data covers to 2 Dec 2026 (pump price) and Oct 2026 (CPI) · last verified %s</p>\n' % LAST_VERIFIED)
    a('<h2 class="pagetitle">Petrol and inflation in 2026</h2>\n')
    a('<p>What a litre of Petrol 95 in Gauteng was made of on 2 December 2026, how its regulated price moved through 2026, how the official accounts split that change, and what fuel did to measured inflation. Every figure comes from official records and carries a label saying what kind of number it is.</p>\n')
    a('<ul class="legend"><li><b>Official</b> a published price structure, schedule or index</li><li><b>Our calculation</b> arithmetic on official figures</li><li><b>CEF accounting</b> the Central Energy Fund\'s own split, not an explanation of causes</li></ul>\n')
    a('<div class="card"><h3>Two windows</h3><p><b>Pump price:</b> one grade (Petrol 95) in one zone (Gauteng): the price from 3 Dec 2025 plus all twelve 2026 adjustments, up to 2 Dec 2026.</p><p><b>CPI:</b> the national all-urban index, Dec 2025 to Oct 2026, the last published month. November CPI is due 15 Dec 2026.</p></div>\n')
    a('<details class="explain"><summary>Price level versus inflation rate</summary><p>The price level is what something costs now (R26.72 a litre). The inflation rate is how fast the basket\'s cost is rising, usually against a year earlier (5.2% in October). When inflation falls from 5.2% to 3%, the basket still costs more than a year earlier; it\'s just rising more slowly. A petrol-price fall can pull measured inflation down even while headline inflation stays positive, and whether a given cut lowers the annual rate also depends on what prices were a year earlier.</p></details>\n')

    # A
    a('<section id="litre" aria-labelledby="h-litre"><h2 id="h-litre">A. What was in a litre on 2 Dec 2026</h2>\n')
    a('<p>Petrol 95 in Gauteng cost <b>R26.72 a litre</b> from 2 December 2026. The official components add up to that price exactly. <span class="tag">Official price structure (CEF); shares are our calculation</span></p>\n')
    a('<figure>%s<figcaption>Components of the regulated pump price, cents per litre. Pump rounding is −0.20 c/l, drawn left of zero.</figcaption></figure>\n' % chart_litre(m))
    a('<table><caption>Components of the price, 2 Dec 2026</caption><thead><tr><th scope="col">Component</th><th scope="col" class="n">c/l</th><th scope="col" class="n">Share</th></tr></thead><tbody>\n')
    for lab, v in m["groups"]:
        sh = v / m["litre_total"] * 100
        a('<tr><th scope="row">%s</th><td class="n">%s</td><td class="n">%s%%</td></tr>\n' % (esc(lab), num(v, 2), num(sh, 1) if abs(sh) >= D("0.05") else num(sh, 3)))
    a('<tr class="total"><th scope="row">Pump price</th><td class="n">%s</td><td class="n">100%%</td></tr></tbody></table>\n' % num(m["litre_total"], 2))
    a('<ul class="notes"><li>The Basic Fuel Price is a regulated import-parity benchmark for what imported product would cost. It isn\'t an invoice for an imported litre.</li>'
      '<li>Industry margins (wholesale, retail, storage, distribution) are regulated allowances that include operating costs. They aren\'t a profit measure.</li>'
      '<li>State levies are the fuel levy (329 c/l, including the carbon fuel levy), the Road Accident Fund levy (225), customs and excise (4) and the petroleum products levy (0.33).</li>'
      '<li>Shares are rounded to 0.1% (pump rounding to 0.001%) and need not add to exactly 100%.</li></ul>\n')
    a('<p class="conflict"><b>Unresolved here:</b> CEF\'s price structure uses a 329 c/l fuel levy, which is what adds up to the published price; the government statement for 2 Dec says 379 c/l (%s). The official records also disagree on the sign of the slate balance, and label its units R-million where the figures are consistent with R-thousand. Arithmetic alone doesn\'t settle the legal rate.</p>\n' % cite(reg["SRC-035"]["source_url"], "gov.za"))
    a('<p class="src">Source: %s, Annexure price structure for Gauteng.</p></section>\n' % cite(cef_dec, "CEF price adjustment effective 2 Dec 2026"))

    # B
    a('<section id="path" aria-labelledby="h-path"><h2 id="h-path">B. How the price moved through 2026</h2>\n')
    a('<p>From R%s (3 Dec 2025) to R%s (2 Dec 2026): <b>%s c/l, %s%%</b> over the twelve adjustments. The path was much bigger than the net: six rises totalling %s c/l and six falls totalling %s c/l. The peak was R%s from %s. <span class="tag">Regulated price schedule (official, effective dates)</span></p>\n'
      % (num(p[0]["price_cl"] / 100, 2), num(p[-1]["price_cl"] / 100, 2), num(p[-1]["price_cl"] - p[0]["price_cl"], 0, True), num(s["pct"], 1, True),
         num(s["rises"], 0, True), num(s["falls"], 0), num(peak["price_cl"] / 100, 2), human_date(peak["effective"])))
    a('<figure>%s<figcaption>The regulated price changes only on effective dates, so it is drawn as steps, not a daily line. Dots mark each adjustment.</figcaption></figure>\n' % chart_path(m))
    a('<table><caption>Pump price of Petrol 95, Gauteng, by effective date</caption><thead><tr><th scope="col">Effective</th><th scope="col" class="n">Price (c/l)</th><th scope="col" class="n">Change (c/l)</th><th scope="col">Source</th></tr></thead><tbody>\n')
    for x in p:
        a('<tr><th scope="row">%s</th><td class="n">%s</td><td class="n">%s</td><td>%s</td></tr>\n' % (human_date(x["effective"]), num(x["price_cl"], 0), "baseline" if x["change_cl"] is None else num(x["change_cl"], 0, True), cite(x["url"], "CEF")))
    a('</tbody></table>\n')
    a('<p class="conflict"><b>Unresolved here:</b> the averaging-window labels conflict within the January release (three different windows) and the December release (a different end date). The DMPR-hosted copy of the July release was not retained (%s); the CEF copy was.</p></section>\n' % cite(reg["SRC-034"]["source_url"], "DMPR link"))

    # C
    a('<section id="split" aria-labelledby="h-split"><h2 id="h-split">C. How CEF\'s accounts split the +531 c/l</h2>\n')
    a('<p>Each monthly release splits that month\'s change into lines. Added up over the year, they total exactly +531.000 c/l. <span class="tag">CEF accounting, not an explanation of causes</span> International product prices were by far the largest line. The exchange-rate line was small this year, on this measure; that isn\'t a general verdict on how much the rand matters. This split doesn\'t say why product prices or the rand moved.</p>\n')
    a('<figure>%s<figcaption>Signed waterfall, cents per litre. Falls are drawn downward and marked with a minus sign.</figcaption></figure>\n' % chart_split(m))
    a('<table><caption>CEF\'s split of the 2026 net change, summed over the twelve releases</caption><thead><tr><th scope="col">Line</th><th scope="col" class="n">c/l</th></tr></thead><tbody>\n')
    for lab, v, pl in m["split"]:
        a('<tr><th scope="row">%s</th><td class="n">%s</td></tr>\n' % (esc(lab), num(v, pl, True)))
    a('<tr class="total"><th scope="row">Net change</th><td class="n">%s</td></tr></tbody></table>\n' % num(m["split_total"], 3, True))
    r1, r2 = m["rounding_parts"]
    a('<ul class="notes"><li>Grouped rounding is %s c/l: %s from rounding the monthly over- and under-recoveries to whole cents, and %s from pump rounding in the adjustment tables.</li>'
      '<li>The slate levy, which recovers past under-recoveries, was zero through April and first became positive in May (122.70 c/l from 6 May).</li>'
      '<li>State levies net −79 c/l: temporary fuel-levy relief was granted, withdrawn and partly re-granted during the year.</li></ul>\n' % (num(r1 + r2, 3, True), num(r1, 3, True), num(r2, 2, True)))
    a('<p class="conflict"><b>Unresolved here:</b> in April a 0.10 c/l classification difference between the price-structure lines and the adjustment table offsets to zero in total; it is kept visible, not explained away, and is not part of the split above. November repeats one recovery figure with a 0.001 c/l difference, a separate issue from the window labels.</p></section>\n')

    # D
    a('<section id="cpi" aria-labelledby="h-cpi"><h2 id="h-cpi">D. What fuel did to measured inflation</h2>\n')
    a('<p>Stats SA\'s fuel index (petrol and diesel) is 3.80%% of the all-urban CPI basket. Using Stats SA\'s own method, fuel <b>held inflation down early in the year</b> (%s pp in February) and <b>pushed it up by October: %s pp</b> of the %s%% headline (rounding range %s to %s). That\'s about %s%% of measured inflation as an accounting share. <span class="tag">Published Stats SA indices (all urban) / our calculation using Stats SA\'s method</span></p>\n'
      % (num(feb["contrib"], 2), num(oct_["contrib"], 2, True), num(oct_["headline"], 1), num(oct_["lo"], 3), num(oct_["hi"], 3), num(oct_["contrib"] / oct_["headline"] * 100, 0)))
    a('<figure>%s<figcaption>Fuel\'s direct contribution to the annual all-urban CPI rate, in percentage points (pp). Annual rates compare each month with the same month a year earlier.</figcaption></figure>\n' % chart_fuel(m))
    a('<div class="scroll" role="region" aria-label="CPI table, scrolls sideways" tabindex="0"><table><caption>All-urban CPI and fuel, annual rates and contributions</caption><thead><tr><th scope="col">Month</th><th scope="col" class="n">CPI annual %</th><th scope="col" class="n">Fuel index annual %</th><th scope="col" class="n">Fuel contribution (pp)</th><th scope="col" class="n">Rounding range (pp)</th><th scope="col">Source</th></tr></thead><tbody>\n')
    for x in f:
        a('<tr><th scope="row">%s</th><td class="n">%s</td><td class="n">%s</td><td class="n">%s</td><td class="n">%s to %s</td><td>%s</td></tr>\n'
          % (mlabel(x["month"]), num(x["headline"], 1), num(x["fuel_yoy"], 1, True), num(x["contrib"], 2, True), num(x["lo"], 3), num(x["hi"], 3), cite(x["url"], "Stats SA")))
    a('</tbody></table></div>\n')
    a('<ul class="notes"><li>CPI and fuel-index annual rates are published by Stats SA. Contributions and rounding ranges are our calculation.</li>'
      '<li>In October petrol contributed %s pp and diesel %s pp. Together that\'s %s, not the separately rounded %s: the source indices and the displayed values are both rounded. Diesel prices rose more, but petrol is far more of the basket.</li>'
      '<li>Rounding ranges cover the rounding of the published inputs only. They are not confidence intervals.</li>'
      '<li>These are direct effects only. Fuel\'s knock-on effects on freight, food and fares are not estimated.</li></ul>\n'
      % (num(oct_["petrol"], 2), num(oct_["diesel"], 2), num(oct_["petrol"] + oct_["diesel"], 2), num(oct_["contrib"], 2)))
    a('<p class="conflict"><b>Unresolved here:</b> the byte sizes of the weights and concordance spreadsheets differ from an earlier fetch whose copies weren\'t kept; the weight cells used here agree.</p></section>\n')

    # E
    a('<section id="deciles" aria-labelledby="h-dec"><h2 id="h-dec">E. Inflation by spending decile</h2>\n')
    first, last = dd[0], dd[-1]
    top10 = sum(1 for x in dd if x["highest"] == [10])
    need(top10 == 10 and next(x for x in dd if x["month"] == "202602")["highest"] == [8], "text claim: D10 highest in 10 of 11 months, D8 in Feb")
    need(all(set(x["lowest"]) <= {1, 2} for x in dd), "text claim: lowest always D1 or D2")
    a('<p>Stats SA publishes CPI for ten household <b>expenditure</b> deciles: decile 1 spends least, decile 10 most. These are spending groups, not income or wealth groups. From Dec 2025 to Oct 2026 the highest-spending decile had the highest annual rate in %d of the 11 months, and the lowest rate was always decile 1 or 2. <span class="tag">Published Stats SA rates; rankings and gaps are our comparison</span></p>\n' % top10)
    a('<figure>%s<figcaption>Annual CPI inflation, %%. Decile 10 is a solid line, the all-urban headline dashed, decile 1 dotted.</figcaption></figure>\n' % chart_deciles(m))
    a('<div class="scroll" role="region" aria-label="Decile table, scrolls sideways" tabindex="0"><table class="wide"><caption>Annual CPI inflation (%) by expenditure decile, all urban. The Highest and Lowest rows list every highest and lowest decile, ties included.</caption><thead><tr><th scope="col">Decile</th>')
    for x in dd:
        a('<th scope="col" class="n">%s</th>' % mlabel(x["month"]).replace(" 20", "&nbsp;\u2019"))
    a('</tr></thead><tbody>\n')
    for i in range(10):
        a('<tr><th scope="row">D%d</th>%s</tr>\n' % (i + 1, "".join('<td class="n">%s</td>' % num(x["rates"][i], 1) for x in dd)))
    a('<tr class="total"><th scope="row">All urban</th>%s</tr>\n' % "".join('<td class="n">%s</td>' % num(x["headline"], 1) for x in dd))
    a('<tr><th scope="row">Highest</th>%s</tr>\n' % "".join('<td class="n">%s</td>' % "&nbsp;".join("D%d" % i for i in x["highest"]) for x in dd))
    a('<tr><th scope="row">Lowest</th>%s</tr>\n' % "".join('<td class="n">%s</td>' % "&nbsp;".join("D%d" % i for i in x["lowest"]) for x in dd))
    a('<tr><th scope="row">D10\u2212D1 (pp)</th>%s</tr>\n' % "".join('<td class="n">%s</td>' % num(x["gap"], 1, True) for x in dd))
    a('</tbody></table></div>\n')
    a('<ul class="notes"><li>Transport is a much bigger part of higher-spending households\' baskets (18.07% for decile 10 against 5.35% for decile 1, 2023 weights), and food a much smaller one.</li>'
      '<li>The data can\'t say how much of the gap was fuel. The timing lines up with the fuel rise, but that\'s an association; lower food inflation could act in the same direction.</li>'
      '<li>Basket inflation by decile isn\'t a hardship measure: it says how fast basket prices rose, not whether households could afford them.</li></ul>\n')
    a('<p class="conflict"><b>Unresolved here:</b> the period that the decile thresholds refer to isn\'t established in the inspected text.</p>\n<p class="src">Decile weights: %s.</p></section>\n' % cite(reg["SRC-033"]["source_url"], "Stats SA P0141.5, CPI 2023 weights"))

    # F, G
    a('<section id="open" aria-labelledby="h-open"><h2 id="h-open">F. What\'s unresolved</h2>\n<ul>'
      '<li><b>Fuel levy:</b> 329 c/l in CEF\'s price structure (which reconciles) against 379 c/l in the government statement for 2 Dec. Not settled by arithmetic, and no institution has been contacted.</li>'
      '<li><b>Slate balance:</b> the government statement calls it positive, CEF negative; balances are labelled R-million but are consistent with R-thousand.</li>'
      '<li><b>April:</b> a 0.10 c/l classification residual between price-structure lines, offsetting in total.</li>'
      '<li><b>Averaging windows:</b> three incompatible window labels in January; a conflicting end date in December.</li>'
      '<li><b>November:</b> a 0.001 c/l difference in a repeated recovery figure (separate from the window labels).</li>'
      '<li><b>Spreadsheet provenance:</b> weights and concordance file sizes differ from an earlier fetch whose copies weren\'t kept.</li>'
      '<li><b>Unretained web originals:</b> two gov.za statements (%s, %s) and the DMPR-hosted July release.</li>'
      '<li><b>Decile thresholds:</b> the period they refer to isn\'t established.</li>'
      '<li><b>Coverage:</b> not every page and cell of every source was audited; the checks covered the figures used here.</li></ul></section>\n'
      % (cite(reg["SRC-035"]["source_url"], "2 Dec"), cite(reg["SRC-036"]["source_url"], "1 Apr")))
    a('<section id="limits" aria-labelledby="h-limits"><h2 id="h-limits">G. What this page doesn\'t show</h2>\n<ul>'
      '<li>Why international product prices or the rand moved.</li><li>Fuel\'s indirect effects on freight, food and fares.</li>'
      '<li>Purchasing power or hardship: that needs incomes, spending levels and quantities.</li><li>Fuel\'s contribution by decile.</li>'
      '<li>Other fuel grades or zones.</li><li>CPI after October 2026.</li></ul></section>\n')

    a('<section id="credits" aria-labelledby="h-cred"><h2 id="h-cred">Sources and credits</h2>\n'
      '<p><b>Basic data: Statistics South Africa. Calculations and presentation: The Economics of Things; our own processing.</b> Stats SA allows its information to be applied with that acknowledgement (%s).</p>'
      '<p>Pump prices and price structures: the Central Energy Fund\'s monthly price-adjustment releases, linked in table B. We cite selected numbers and present our own calculations and charts; we don\'t host or copy CEF\'s documents. No reuse licence was found in the locations we checked, so that status is recorded as unknown.</p>'
      '<p>Method: %s, %s. Built from independently reviewed research notes by a build script that checks every pinned input. Source identities and check scopes: %s.</p>'
      '<p>Data keeps its publishers\' terms. The site\'s code is licensed AGPL-3.0.</p></section>\n'
      % (cite(STATSSA_POLICY, "Stats SA copyright and disclaimer"), cite(reg[METHOD["source"]]["source_url"], "Stats SA CPI Sources and Methods 2026"), METHOD["sections"].split(";")[0], '<a href="provenance.html">provenance</a>'))
    a('</main>\n<footer>The Economics of Things · sister site of <a href="https://theonetheonlythechad.github.io/mother-earth/">Mother Earth</a> · code under AGPL-3.0</footer>\n</body>\n</html>\n')
    return "".join(H)


def route(sid, r):
    if r["retained_bytes"] != "yes":
        return "not retained"
    if "cefgroup" in r["source_url"]:
        return "browser download via Chad's Chrome"
    if r["retrieval_record_sast"] >= "2026-12-04 09:35":
        return "manual browser download by Chad"
    return "not recorded"


def provenance(m):
    reg = m["reg"]
    H = []
    a = H.append
    a('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
      '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&amp;family=IBM+Plex+Mono:wght@400;500&amp;display=swap">\n'
      '<link rel="stylesheet" href="style.css?v=202612041321">\n<link rel="icon" href="assets/brand/favicon.ico" sizes="16x16 32x32 48x48">\n'
      '<link rel="icon" href="assets/brand/eot-mark-small.svg" type="image/svg+xml">\n<link rel="apple-touch-icon" href="assets/brand/apple-touch-icon.png">\n'
      '<title>The Economics of Things — Source provenance, petrol module</title>\n'
      '<meta name="description" content="Identity, retrieval and check scope of every source behind the petrol and inflation page.">\n'
      '</head>\n<body class="module">\n<header class="top">\n  <h1><a href="index.html"><picture><source media="(max-width:480px)" srcset="assets/brand/eot-mark-small.svg"><img class="brand-mark" src="assets/brand/eot-mark.svg" width="32" height="32" alt=""></picture>The Economics of Things</a></h1>\n'
      '  <div class="promise">Source provenance</div>\n  <nav aria-label="Pages">\n    <a href="index.html">Home</a>\n    <a href="petrol.html">Petrol</a>\n    <a href="fuel/index.html">Fuel</a>\n    <a href="sources.html">Sources</a>\n  </nav>\n</header>\n<main>\n')
    a('<h2 class="pagetitle">Source provenance: petrol and inflation, 2026</h2>\n')
    a('<p>The sources behind the <a href="petrol.html">petrol page</a>, extracted from the project\'s source register. For each: the official link, whether we kept a private copy and its size and SHA-256 fingerprint, when and how it was retrieved, what it was used for, and what was actually checked. Copies are kept privately and are not published here. This page records identities and earlier check scopes; it isn\'t a fresh audit of the sources.</p>\n')
    a('<ul class="notes"><li><b>Retained:</b> %d sources, each with a recorded fingerprint.</li><li><b>Not retained:</b> %d web originals (marked below); their content checks are historical and their bytes can\'t be re-verified.</li><li><b>Method:</b> %s (%s), %s.</li></ul>\n'
      % (sum(1 for s in USED_SOURCES if reg[s]["retained_bytes"] == "yes"), sum(1 for s in USED_SOURCES if reg[s]["retained_bytes"] != "yes"),
         esc(METHOD["title"]), cite(reg[METHOD["source"]]["source_url"], "link"), esc(METHOD["sections"])))
    for sid in USED_SOURCES:
        r = reg[sid]
        kept = r["retained_bytes"] == "yes"
        name = os.path.basename(r["relative_path"]) if r["relative_path"] else "web original"
        a('<section class="prov" id="%s"><h3>%s · %s%s</h3><dl>' % (sid.lower(), sid, esc(name), "" if kept else " · not retained"))
        a('<dt>Official link</dt><dd>%s</dd>' % cite(r["source_url"], r["source_url"].split("/")[2]))
        a('<dt>Copy</dt><dd>%s</dd>' % ("%s bytes · SHA-256 <code>%s</code>" % ("{:,}".format(int(r["bytes"])), r["sha256"]) if kept else "not retained; no fingerprint"))
        when = r["retrieval_record_sast"]
        when = (when + " SAST") if len(when) > 10 else (when + " (no time recorded)")
        a('<dt>Retrieved</dt><dd>%s · %s</dd>' % (esc(when), esc(route(sid, r))))
        a('<dt>Used for</dt><dd>%s</dd>' % esc(r["current_use"]))
        a('<dt>Checked</dt><dd>%s%s</dd>' % (esc(r["gpt_check_scope"]), (" (" + esc(r["locator"]) + ")") if r["locator"] else ""))
        if r["open_note"] and r["open_note"] != "no":
            a('<dt>Note</dt><dd>%s</dd>' % esc(r["open_note"]))
        a('</dl></section>\n')
    a('<p class="src">Extracted by <code>tools/build_petrol_module.py</code> from the pinned source register (23,681 bytes, SHA-256 <code>%s</code>). Retrieval routes come from Claude\'s status log; "not recorded" means the route wasn\'t logged.</p>\n' % PINS["GPT-CURRENT-SOURCE-REGISTER-2026-12-04.csv"][1])
    a('</main>\n<footer>The Economics of Things · sister site of <a href="https://theonetheonlythechad.github.io/mother-earth/">Mother Earth</a> · code under AGPL-3.0</footer>\n</body>\n</html>\n')
    return "".join(H)


def display_json(m):
    j = {"schema": SCHEMA, "units": {"price": "SA cents per litre (c/l)", "rates": "annual % change", "contributions": "percentage points (pp)"},
         "scope": {"pump": "Petrol 95, Gauteng (inland zone); 3 Dec 2025 baseline plus twelve 2026 adjustments", "cpi": "Stats SA all-urban CPI, Dec 2024=100, 2023 weights; Dec 2025 to Oct 2026"},
         "labels": {"litre": "official price structure (CEF); shares our calculation", "path": "regulated price schedule (official)",
                    "split": "CEF accounting attribution, not causes", "cpi": "published Stats SA indices; contributions our calculation",
                    "deciles": "published Stats SA rates; ties recomputed"},
         "litre_2026_12_02": [{"component": l, "cl": str(q(v, 2))} for l, v in m["groups"]],
         "path": [{"effective": x["effective"], "price_cl": str(q(x["price_cl"], 0)), "change_cl": None if x["change_cl"] is None else str(q(x["change_cl"], 0)), "source": x["url"]} for x in m["path"]],
         "cef_split_2026": {"lines": [{"line": l, "cl": str(v)} for l, v, _ in m["split"]], "total_cl": str(m["split_total"]),
                            "note": "additive list only; April bridge diagnostics are separate and not included"},
         "cpi_fuel": [{"month": x["month"], "cpi_annual_pct": str(x["headline"]), "fuel_index_annual_pct": str(x["fuel_yoy"]), "fuel_contrib_pp": str(x["contrib"]),
                       "rounding_range_pp": [str(x["lo"]), str(x["hi"])], "petrol_pp": str(x["petrol"]), "diesel_pp": str(x["diesel"]), "source": x["url"]} for x in m["fuel"]],
         "deciles_annual_pct": [{"month": x["month"], "d1_to_d10": [str(v) for v in x["rates"]], "highest": x["highest"], "lowest": x["lowest"]} for x in m["deciles"]]}
    return json.dumps(j, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def catalogue_json(outputs, method_url):
    c = {"schema": SCHEMA, "module": "petrol", "last_verified": LAST_VERIFIED,
         "inputs": [{"path": k, "bytes": v[0], "sha256": v[1]} for k, v in PINS.items()],
         "reviews": [{"topic": k, "note": a, "review": b} for k, (a, b) in REVIEWS.items()],
         "sources": {"cef": "Central Energy Fund monthly price-adjustment releases (links per row in the page and in petrol-module.json); reuse licence not found, recorded as unknown",
                     "statssa": "Stats SA P0141 monthly CPI releases and P0141.5 2023 weights; policy " + STATSSA_POLICY},
         "units": {"price": "c/l", "rates": "annual % change", "contributions": "pp"},
         "grade_geography": "Petrol 95, Gauteng (inland zone); CPI national all urban",
         "dates": {"pump": "3 Dec 2025 to 2 Dec 2026 (effective dates)", "cpi": "Dec 2025 to Oct 2026", "index_base": "Dec 2024=100", "weights": "2023"},
         "rounding": {"rounding_range": "input-rounding bounds, not confidence intervals", "shares": "rounded to 0.1%, except pump rounding shown to 0.001% (its share is about -0.0075%)", "cef_rounding_line": "0.680 over/under-recovery rounding + 0.22 adjustment-table pump rounding"},
         "method": dict(METHOD, url=method_url),
         "research_code": [{"path": k, "bytes": v[0], "sha256": v[1]} for k, v in CODE_PINS.items()],
         "builder": {"path": "tools/build_petrol_module.py", "sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()},
         "provenance": "provenance.html (public extract of the source register for the sources used)",
         "outputs": [{"path": k, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} for k, b in outputs]}
    return json.dumps(c, indent=1, ensure_ascii=False) + "\n"


def render(root):
    m = model(read_inputs(root))
    html_b = page(m).encode("utf-8")
    prov_b = provenance(m).encode("utf-8")
    data_b = display_json(m).encode("utf-8")
    cat_b = catalogue_json([("petrol.html", html_b), ("provenance.html", prov_b), ("assets/petrol/petrol-module.json", data_b)],
                           m["reg"][METHOD["source"]]["source_url"]).encode("utf-8")
    return dict(zip(OUTPUTS, [html_b, prov_b, data_b, cat_b]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True, help="research root containing petrol-case/ and the source register")
    ap.add_argument("--out", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), help="repository root")
    ap.add_argument("--check", action="store_true", help="read-only comparison with committed files")
    a = ap.parse_args()
    try:
        files = render(a.inputs)
    except Fail as e:
        print("FAIL: " + str(e), file=sys.stderr)
        return 1
    if a.check:
        bad = []
        with tempfile.TemporaryDirectory() as t:
            for rel, b in files.items():
                tp = os.path.join(t, rel)
                os.makedirs(os.path.dirname(tp), exist_ok=True)
                open(tp, "wb").write(b)
                cp = os.path.join(a.out, rel)
                if not os.path.isfile(cp) or open(cp, "rb").read() != open(tp, "rb").read():
                    bad.append(rel)
        if bad:
            print("FAIL: committed files differ from a fresh build: " + ", ".join(bad), file=sys.stderr)
            return 1
        print("CHECK OK: %d inputs and %d research scripts verified, %d outputs byte-identical" % (len(PINS), len(CODE_PINS), len(files)))
        return 0
    for rel, b in files.items():
        op = os.path.join(a.out, rel)
        os.makedirs(os.path.dirname(op), exist_ok=True)
        open(op, "wb").write(b)
    print("BUILT: " + ", ".join("%s (%d bytes)" % (k, len(v)) for k, v in files.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
