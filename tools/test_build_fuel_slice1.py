#!/usr/bin/env python3
"""Tests for build_fuel_slice1.py (standard library only).

python3 tools/test_build_fuel_slice1.py --inputs RESEARCH_ROOT

1. Clean build equals the committed files (--check).
2. FX rule tests FX-1..FX-10 (spec 01.1 §4.5 and corrections 01.2 R3), each naming its layer:
   identity (pins), completeness (calendar), conversion (rules).
3. Corruption cases on temporary copies of the inputs. Each runs twice:
     pinned   - corrupted bytes keep the original pin, so the pin check must reject them;
     repinned - the pin is updated to the corrupted bytes, so content validation must reject them
                (and the message must not be a pin failure).
4. A changed research script is rejected by its recorded identity; tampered output fails --check.
Never touches the real inputs or the committed files.
"""
import argparse, hashlib, importlib.util, os, re, shutil, subprocess, sys, tempfile
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("b", os.path.join(HERE, "build_fuel_slice1.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
OBS, COMP, EV, FXF, REC = ("fuel-programme/data/slice1_observations.csv", "fuel-programme/data/slice1_components.csv",
                           "fuel-programme/data/slice1_events.csv", "fuel-programme/data/slice1_fx.csv", "petrol-case/data/monthly_reconciliation_2026.csv")
results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))


def lines(t, fn):
    return "\n".join(fn(t.split("\n")))


CASES = [
    ("UK week removed (gap not permitted)", OBS, lambda t: lines(t, lambda ls: [l for l in ls if not l.startswith("UK-ULSP,UK,petrol,average pump price,point (Monday),2026-06-15")]), "gaps"),
    ("duplicated observation", OBS, lambda t: lines(t, lambda ls: ls[:5] + [ls[4]] + ls[5:]), "duplicate observation"),
    ("non-finite value", OBS, lambda t: re.sub(r"(US-regular,US,petrol,retail \(taxes included\),point \(Monday 8:00 local\),2026-03-02,,,)[0-9.]+", r"\1nan", t, count=1), "non-finite"),
    ("mixed units in one series", OBS, lambda t: t.replace("1487.0,EUR/1000 l,", "1487.0,EUR/l,", 1), "mixed units"),
    ("EU ex-tax above with-tax price", COMP, lambda t: t.replace("EU-AT-petrol,2026-06-01,price excluding taxes,", "EU-AT-petrol,2026-06-01,price excluding taxes,9", 1), "EU split"),
    ("NZ component altered", COMP, lambda t: t.replace("NZ-diesel,2026-05-01,GST,", "NZ-diesel,2026-05-01,GST,1", 1), "NZ identity"),
    ("UK VAT altered", COMP, lambda t: t.replace("UK-ULSD,2026-11-30,VAT,", "UK-ULSD,2026-11-30,VAT,1", 1), "UK split"),
    ("FX-8: one in-period NZD fixing removed (mean still computable)", FXF, lambda t: lines(t, lambda ls: [l for l in ls if l != [x for x in ls if x.startswith("2025-12-30,NZD,")][0]]), "FX incomplete"),
    ("FX-9: Monday USD fixing removed (look-back would hide it)", FXF, lambda t: lines(t, lambda ls: [l for l in ls if not l.startswith("2026-06-01,USD,")]), "FX incomplete"),
    ("value on a TARGET closing day", FXF, lambda t: t.rstrip("\n") + "\n2026-04-06,USD,1.1\n", "TARGET closing"),
    ("unknown event type", EV, lambda t: t.replace(",external_event,", ",rumour,", 1), "event type"),
    ("SA attribution altered", REC, lambda t: t.replace("CEF-2026-03-Change-04-Mar-2026,2010.0,2030.0,20.0,37.527,", "CEF-2026-03-Change-04-Mar-2026,2010.0,2030.0,20.0,37.627,", 1), "SA bridge identity"),
]


def run_case(root, rel, fn, expect, repin):
    tmp = tempfile.mkdtemp()
    try:
        for r in list(b.PINS) + list(b.CODE_PINS):
            os.makedirs(os.path.dirname(os.path.join(tmp, r)), exist_ok=True)
            shutil.copyfile(os.path.join(root, r), os.path.join(tmp, r))
        src = open(os.path.join(tmp, rel), encoding="utf-8").read()
        new = fn(src)
        if new == src:
            return False, "fixture did not change the file"
        open(os.path.join(tmp, rel), "w", encoding="utf-8").write(new)
        saved = dict(b.PINS)
        if repin:
            nb = new.encode("utf-8")
            b.PINS[rel] = (len(nb), hashlib.sha256(nb).hexdigest())
        try:
            b.render(tmp)
            return False, "accepted"
        except b.Fail as e:
            msg = str(e)
            if repin:
                return ("does not match its pin" not in msg and (expect is None or expect in msg)), msg
            return "does not match its pin" in msg, msg
        finally:
            b.PINS.clear()
            b.PINS.update(saved)
    finally:
        shutil.rmtree(tmp)


def preview_r_tests(root, m):
    """Closures for GPT preview review 5d5f14d, R1-R5."""
    import csv as _csv, html as _html, json as _json
    S, F = m["series"], os.path.join(REPO, "fuel")
    rd = lambda rel: open(os.path.join(F, rel), encoding="utf-8").read()
    meta = _json.loads(rd("data/meta.json"))
    env = {}
    bad = []
    for name, info in meta["files"].items():
        raw = open(os.path.join(F, "data", name), "rb").read()
        j = _json.loads(raw)
        if len(raw) != info["bytes"] or hashlib.sha256(raw).hexdigest() != info["sha256"] or j["file"] != name or j["vintage"] != b.VINTAGE or j["schema"] != b.SCHEMA:
            bad.append(name)
        env[name] = j["data"]
    ok("R3 every data file is enveloped and matches meta.json (bytes, SHA-256, file, vintage, schema)", not bad and len(meta["files"]) == 8, str(bad))
    # R1: every explorer value string equals the static table cell (local and EUR), every week, every series
    cell = re.compile(r'<tr><th scope="row">([^<]+)</th>(.*?)</tr>')
    num = re.compile(r'<td class="n">([^<]*)</td>')
    mism, n = [], 0
    for fuel in ("petrol", "diesel"):
        for sid, ws in env[f"prices-{fuel}.json"]["w"].items():
            rows = {h: num.findall(body) for h, body in cell.findall(rd(f"t/{sid}.html"))}
            u = b.unit_disp(S[sid])[0]
            for i, r in enumerate(ws):
                h = b.human(b.MONDAYS[i])
                if not r:
                    continue
                cells = rows[h]
                n += 1
                loc, eur = cells[0].replace(",", "").replace(" " + u, ""), cells[-1].replace(" EUR/l", "")
                if loc != r[0] or eur != (r[1] if r[1] is not None else "—"):
                    mism.append((sid, h, cells[0], r[0], cells[-1], r[1]))
            tx = env[f"taxes-{fuel}.json"].get(sid)
            if tx:
                for i, wk in enumerate(tx["w"]):
                    if wk:
                        vals = wk.split(" ")[:len(tx["n"])]
                        cells = rows[b.human(b.MONDAYS[i])][1:1 + len(tx["n"])]
                        if [c.replace(",", "") for c in cells] != vals:
                            mism.append((sid, "components", b.human(b.MONDAYS[i]), cells, vals))
    ok(f"R1 explorer value strings equal the static tables ({n} weeks, local, EUR and components)", not mism, str(mism[:3]))
    P = {f: env[f"prices-{f}.json"]["w"] for f in ("petrol", "diesel")}
    ix = lambda d: b.MONDAYS.index(d)
    ok("R1 golden: UK ULSP 19 Oct 2026 = 174.57 p/l", P["petrol"]["UK-ULSP"][ix(date(2026, 10, 19))][0] == "174.57")
    ok("R1 golden: UK ULSD 9 Mar 2026 = 149.01 p/l", P["diesel"]["UK-ULSD"][ix(date(2026, 3, 9))][0] == "149.01")
    ok("R1 golden: Japan regular 23 Mar 2026 = 0.966 EUR/l", P["petrol"]["JP-regular"][ix(date(2026, 3, 23))][1] == "0.966")
    ok("R1 golden: US diesel 23 Mar 2026 = 1.224 EUR/l", P["diesel"]["US-diesel"][ix(date(2026, 3, 23))][1] == "1.224")
    # R1: NZ bridge arithmetic in the browser (exact decimal difference, one rounding) equals Python Decimal, all pairs
    src = open(os.path.join(HERE, "fuel_explorer.src.js"), encoding="utf-8").read()
    fns = "\n".join(re.search(r"(  function %s\(.*?\n  }\n)" % f, src, re.S).group(1) for f in ("rnd", "dsub"))
    nz = env["bridge.json"]["nz"]
    js = fns + "const nz=%s;const out=[];for(const k in nz){const w=nz[k];for(let a=0;a<w.length;a++)for(let c=0;c<w.length;c++){if(!w[a]||!w[c])continue;for(let j=1;j<w[a].length;j++)out.push(rnd(dsub(w[c][j],w[a][j]),1)+'|'+rnd(w[a][j],1))}}console.log(JSON.stringify(out))" % _json.dumps(nz)
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    exp = []
    for k, w in nz.items():
        for a in range(len(w)):
            for c in range(len(w)):
                if not w[a] or not w[c]:
                    continue
                for j in range(1, len(w[a])):
                    exp.append(b.fmt(b.D(w[c][j]) - b.D(w[a][j]), b.D("0.1")) + "|" + b.fmt(b.D(w[a][j]), b.D("0.1")))
    got = _json.loads(r.stdout) if r.returncode == 0 else []
    ok(f"R1 NZ bridge: browser differences equal Python Decimal half-up for all week pairs ({len(exp)} values, node)", got == exp, r.stderr[:200])
    # R2: every statutory interval in the chart data, the final steps included
    I = env["prices-petrol.json"]["i"]["ZA-petrol95"]
    sd = env["sa-diesel.json"]
    ok("R2 SA petrol chart data: every interval, opening 5 Nov 2025 and final 2 Dec 2026 = 2672.00",
       len(I) == len(S["ZA-petrol95"]["intervals"]) and I[0][0] == "2025-11-05" and I[-1] == ["2026-12-02", I[-1][1], "2672.00"])
    ok("R2 SA diesel chart data: final steps 3037.48 and 3065.88 from 2 Dec 2026; 0.005% S starts after the opening gap",
       sd["ZA-diesel005"][-1][0] == "2026-12-02" and sd["ZA-diesel005"][-1][2] == "3037.480" and sd["ZA-diesel0005"][-1][2] == "3065.880"
       and sd["ZA-diesel005"][0][0] == "2025-11-05" and sd["ZA-diesel0005"][0][0] > "2025-12-02")
    rows_ = list(_csv.reader(io_(rd("t/ZA-intervals.csv"))))
    ok("R2 interval table: every interval of the three series, each with source file and SHA-256",
       len(rows_) - 1 == sum(len(S[s]["intervals"]) for s in ("ZA-petrol95", "ZA-diesel005", "ZA-diesel0005")) and all(r[5] and len(r[6]) == 64 for r in rows_[1:])
       and "absent in this vintage" in rd("t/ZA-intervals.html"))
    dp3 = re.compile(r"^[0-9,]+\.[0-9]{3}$")
    vals = [x[2] for s in sd.values() for x in s]
    cells = [c.split(" ")[0] for s in ("ZA-diesel005", "ZA-diesel0005") for c in re.findall(r'<td class="n">([^<]*c/l)</td>', rd(f"t/{s}.html"))]
    ok("SA diesel shown to 3 dp (corrections 01.2 display table) in chart data, weekly tables and interval table",
       vals and all(dp3.match(v) for v in vals) and cells and all(dp3.match(c) for c in cells)
       and all(dp3.match(v) for v in re.findall(r'<td class="n">([0-9,.]+)</td>', rd("t/ZA-intervals.html").split("0.005% S")[0].split("0.05% S", 1)[1])), str(cells[:3]))
    ok("R2 last selected week still matched to the 4 Nov interval (all three SA series)", all(S[s]["weeks"][-1]["ia"] == date(2026, 11, 4) for s in ("ZA-petrol95", "ZA-diesel005", "ZA-diesel0005")))
    # R4: CSV width and typed gap rows; HTML gap rows span the full header
    badw, gapok, n = [], True, 0
    for fn in sorted(os.listdir(os.path.join(F, "t"))):
        if fn.endswith(".csv"):
            rr = list(_csv.reader(io_(rd("t/" + fn))))
            if any(len(x) != len(rr[0]) for x in rr) or rr[0][0].startswith("#"):
                badw.append(fn)
            if fn[:-4] in b.GAP_STATE:
                gs = [x for x in rr[1:] if x[5] == ""]
                gapok &= len(gs) == len(b.PERMITTED_GAPS[fn[:-4]]) and all(x[11] == b.GAP_STATE[fn[:-4]] for x in gs)
            n += 1
    for fn in ("t/ZA-diesel0005.html", "t/JP-regular.html", "t/NZ-diesel.html"):
        h = rd(fn)
        ncol = len(re.findall(r'<th scope="col">', h.split("<tbody>")[0]))
        for tr in re.findall(r"<tr>(.*?)</tr>", h.split("<tbody>")[1]):
            span = sum(int(x) for x in re.findall(r'colspan="(\d+)"', tr)) + len(re.findall(r"<t[dh][ >]", tr)) - len(re.findall(r"colspan", tr))
            gapok &= span == ncol
    ok(f"R4 every CSV ({n}) has one header row and rows of the header's width (no metadata rows)", not badw, str(badw))
    ok("R4 gap rows: empty value, state in the status column; HTML gap rows span the full header", gapok)
    # R5: row-level sources, FX pages, provenance, event sources
    prov = rd("provenance.html")
    ids = set(re.findall(r'class="prov" id="(S\d\d)"', prov))
    miss = []
    for fn in os.listdir(os.path.join(F, "t")):
        if fn.endswith(".html"):
            miss += [x for x in re.findall(r'provenance\.html#(S\d\d)', rd("t/" + fn)) if x not in ids]
    anchors = {c: set(re.findall(r'id="(d[0-9-]+)"', rd(f"fx/{c}.html"))) for c in ("GBP", "USD", "NZD", "ZAR", "JPY")}
    fxmiss = [(c, a) for fn in os.listdir(os.path.join(F, "t")) if fn.endswith(".html") for c, a in re.findall(r'fx/([A-Z]{3})\.html#(d[0-9-]+)', rd("t/" + fn)) if a not in anchors[c]]
    ok("R5 provenance page lists all 24 source identities; every row source link resolves", len(ids) == 24 and not miss, str(miss[:3]))
    ok("R5 FX pages: 257 fixings each; every fixing-date link in a weekly table resolves", all(len(v) == 257 for v in anchors.values()) and not fxmiss, str(fxmiss[:3]))
    w = S["NZ-regular"]["weeks"][b.MONDAYS.index(date(2026, 6, 8))]
    ok("R5 NZ row shows every fixing used and the mean (6 dp, our calculation)",
       all(x in rd("t/NZ-regular.html") for x in w["fx"]["raw"]) and b.fmt(w["fx"]["rate"], b.D("0.000001")) + " NZD/EUR (our calculation)" in rd("t/NZ-regular.html"))
    ev = env["events.json"]
    ok("R5 every event carries source id, SHA-256, locator and statement class", len(ev) == 149 and all(e["s"] in ids and len(e["h"]) == 64 and e["k"] and e["c"] for e in ev))


def io_(s):
    import io
    return io.StringIO(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    root = ap.parse_args().inputs
    r = subprocess.run([sys.executable, os.path.join(HERE, "build_fuel_slice1.py"), "--inputs", root, "--check"], capture_output=True, text=True)
    ok("clean build equals committed files (--check)", r.returncode == 0, r.stdout + r.stderr)

    m = b.model(b.read_inputs(root))
    S, MON = m["series"], b.MONDAYS
    i = MON.index(date(2026, 11, 2))
    w = S["ZA-petrol95"]["weeks"][i]
    ok("FX-1 midweek SA change: week of 2 Nov 2026 uses the Oct interval and the Monday fixing [conversion]",
       w["ia"] == date(2026, 10, 7) and w["ib"] == date(2026, 11, 3) and w["fx"]["dates"] == [date(2026, 11, 2)] and str(w["v"]) == "3025.0")
    i = MON.index(date(2026, 4, 6))
    w = S["UK-ULSP"]["weeks"][i]
    ok("FX-2 holiday Monday 6 Apr 2026: previous fixing Thu 2 Apr, 4 days [conversion]", w["fx"]["dates"] == [date(2026, 4, 2)] and w["fx"]["age"] == 4)
    w = S["ZA-petrol95"]["weeks"][i]
    ok("FX-2 (SA statutory, same Monday) uses 2 Apr [conversion]", w["fx"]["dates"] == [date(2026, 4, 2)])
    i = MON.index(date(2025, 12, 29))
    w = S["NZ-regular"]["weeks"][i]
    ok("FX-3 NZ week 29 Dec 2025 – 4 Jan 2026: mean of 4 fixings, 1 Jan absent by design [conversion]",
       w["fx"]["dates"] == [date(2025, 12, 29), date(2025, 12, 30), date(2025, 12, 31), date(2026, 1, 2)])
    fx = b.FX.__new__(b.FX)
    fx.r = {date(2026, 4, 1): {"USD": (b.D("1.1"), "1.1")}}
    ok("FX-4 stale: previous fixing 5 days back gives no conversion [conversion, synthetic calendar]", fx.point(date(2026, 4, 6), "USD") is None)
    try:
        m["fx"].point(date(2026, 12, 2), "USD")
        ok("FX-5 date beyond the ECB vintage is refused [conversion]", False)
    except b.Fail as e:
        ok("FX-5 date beyond the ECB vintage is refused [conversion]", "does not cover" in str(e))
    i = MON.index(date(2026, 1, 12))
    w = S["JP-regular"]["weeks"][i]
    ok("FX-6 Japan Tuesday survey 13 Jan 2026 uses the 13 Jan fixing [conversion]", w["d"] == date(2026, 1, 13) and w["fx"]["dates"] == [date(2026, 1, 13)])
    i = MON.index(date(2025, 12, 29))
    w = S["UK-ULSP"]["weeks"][i]
    ok("FX-7 Christmas week: 29 Dec 2025 fixing, not stale [conversion]", w["fx"]["dates"] == [date(2025, 12, 29)] and w["fx"]["age"] == 0)
    ok("SA opening week: 1 Dec 2025 = 5 Nov interval, 2,112.00 c/l; 0.005% S absent",
       str(S["ZA-petrol95"]["weeks"][0]["v"]) == "2112.0" and S["ZA-diesel0005"]["weeks"][0] is None and str(S["ZA-diesel005"]["weeks"][0]["v"]) == "1913.35")
    ok("SA last week 30 Nov 2026 = 4 Nov interval (the 2 Dec interval is never matched)", S["ZA-petrol95"]["weeks"][-1]["ia"] == date(2026, 11, 4))
    ok("SA annual CEF attribution = 531.000 c/l", sum(sum(a["parts"].values()) for a in m["adj"]) == b.D("531.000"))
    preview_r_tests(root, m)
    ok("events: 149, four types only", len(m["events"]) == 149 and {e["type"] for e in m["events"]} == {"policy", "publication", "methodology", "external_event"})

    for name, rel, fn, expect in CASES:
        for repin in (False, True):
            good, msg = run_case(root, rel, fn, expect, repin)
            layer = "content" if repin else "identity"
            tag = " (FX-10 identity)" if name.startswith("FX-8") and not repin else ""
            ok(f"{name} [{'repinned' if repin else 'pinned'}: rejected by {layer}]{tag}", good, msg)
    # research script identity
    tmp = tempfile.mkdtemp()
    try:
        for r in list(b.PINS) + list(b.CODE_PINS):
            os.makedirs(os.path.dirname(os.path.join(tmp, r)), exist_ok=True)
            shutil.copyfile(os.path.join(root, r), os.path.join(tmp, r))
        sp = os.path.join(tmp, "fuel-programme/code/extract_slice1_v1.py")
        open(sp, "a").write("\n# changed\n")
        try:
            b.render(tmp)
            ok("changed research script rejected", False)
        except b.Fail as e:
            ok("changed research script rejected", "does not match its pin" in str(e))
    finally:
        shutil.rmtree(tmp)
    # output tampering
    tmp = tempfile.mkdtemp()
    try:
        shutil.copytree(os.path.join(REPO, "fuel"), os.path.join(tmp, "fuel"))
        p = os.path.join(tmp, "fuel", "t", "UK-ULSD.html")
        open(p, "a").write("<!-- tampered -->")
        before = open(p, "rb").read()
        r = subprocess.run([sys.executable, os.path.join(HERE, "build_fuel_slice1.py"), "--inputs", root, "--out", tmp, "--check"], capture_output=True, text=True)
        ok("tampered output fails --check and is not rewritten", r.returncode == 1 and open(p, "rb").read() == before)
    finally:
        shutil.rmtree(tmp)
    n_fail = sum(1 for x in results if not x[1])
    print(f"\n{'ALL PASS' if not n_fail else f'{n_fail} FAILED'}: {len(results)} lines")
    return 0 if not n_fail else 1


if __name__ == "__main__":
    sys.exit(main())
