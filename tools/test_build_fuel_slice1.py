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
