#!/usr/bin/env python3
"""Focused corruption checks for build_petrol_module.py (standard library only).

python3 tools/test_build_petrol_module.py --inputs RESEARCH_ROOT

Each case corrupts a temporary copy of the inputs or outputs and must be
rejected. Two kinds of input case:
  pinned   - the corrupted file keeps its original pin, so the pin check must fail
  repinned - the pin is updated to the corrupted bytes, so the content
             validation itself must fail
Never touches the real inputs or the repository's committed files.
"""
import argparse, hashlib, importlib.util, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("b", os.path.join(HERE, "build_petrol_module.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

CPI = "petrol-case/data/cpi_fuel_series_2026-v1.1.csv"
DEC = "petrol-case/data/cpi_deciles_2026.csv"
REC = "petrol-case/data/monthly_reconciliation_2026.csv"
SUM = "petrol-case/data/monthly_summary_2026.json"
COMP = "petrol-case/data/composition_petrol95_gauteng.csv"


def lines_edit(text, fn):
    ls = text.split("\n")
    return "\n".join(fn(ls))


CASES = [
    ("missing CPI period (Jun 2026 removed)", CPI, lambda t: lines_edit(t, lambda ls: [l for l in ls if not l.startswith("202606,")])),
    ("duplicated decile period", DEC, lambda t: lines_edit(t, lambda ls: ls[:3] + [ls[2]] + ls[3:])),
    ("changed CPI period label", CPI, lambda t: t.replace("\n202603,", "\n202613,")),
    ("non-finite fuel contribution", CPI, lambda t: t.replace(",1.59,1.588 to 1.598,", ",nan,1.588 to 1.598,")),
    ("contribution outside its rounding range", CPI, lambda t: t.replace(",1.59,1.588 to 1.598,", ",1.61,1.588 to 1.598,")),
    ("decile export disagrees with ties (Feb highest set to D10)", DEC, lambda t: t.replace(",0.6,8,1\n", ",0.6,10,1\n")),
    ("adjustment chain broken", REC, lambda t: t.replace("CEF-2026-03-Change-04-Mar-2026,2010.0,", "CEF-2026-03-Change-04-Mar-2026,2011.0,")),
    ("release missing", REC, lambda t: lines_edit(t, lambda ls: [l for l in ls if not l.startswith("CEF-2026-08")])),
    ("split no longer sums to 531", SUM, lambda t: t.replace('"cef_exchange_rate": "18.061"', '"cef_exchange_rate": "18.062"')),
    ("April diagnostics leak (extra bridge month)", SUM, lambda t: t.replace('"CEF-2026-04-Change-01-Apr-2026"\n    ]', '"CEF-2026-04-Change-01-Apr-2026",\n      "CEF-2026-05-Change-06-May-2026"\n    ]')),
    ("composition no longer sums to the price", COMP, lambda t: t.replace("Secondary storage,Regulated industry margin,39.000,39.000,37.100", "Secondary storage,Regulated industry margin,39.000,39.000,37.200")),
    ("wrong unit/scope: fuel levy changed", COMP, lambda t: t.replace(",429.000,279.000,329.000", ",429.000,279.000,379.000")),
]


def run_case(src, rel, fn, repin):
    with tempfile.TemporaryDirectory() as t:
        for k in list(b.PINS) + list(b.CODE_PINS):
            os.makedirs(os.path.dirname(os.path.join(t, k)) or t, exist_ok=True)
            shutil.copy2(os.path.join(src, k), os.path.join(t, k))
        p = os.path.join(t, rel)
        new = fn(open(p, encoding="utf-8").read())
        assert new != open(p, encoding="utf-8").read(), "case did not change the file"
        open(p, "w", encoding="utf-8").write(new)
        saved = dict(b.PINS)
        if repin:
            nb = new.encode("utf-8")
            b.PINS[rel] = (len(nb), hashlib.sha256(nb).hexdigest())
        try:
            b.render(t)
            return False, "accepted"
        except b.Fail as e:
            return True, str(e)
        finally:
            b.PINS.clear(); b.PINS.update(saved)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    a = ap.parse_args()
    ok = True
    # clean build must succeed and match committed outputs
    files = b.render(a.inputs)
    for rel, data in files.items():
        same = open(os.path.join(REPO, rel), "rb").read() == data
        print("%-6s clean output matches committed: %s" % ("PASS" if same else "FAIL", rel)); ok &= same
    # ties: recomputed sets
    j = json.loads(files["assets/petrol/petrol-module.json"])
    t = {x["month"]: (x["highest"], x["lowest"]) for x in j["deciles_annual_pct"]}
    for m, exp in (("202512", ([10], [1, 2])), ("202602", ([8], [1])), ("202604", ([10], [1, 2]))):
        good = t[m] == exp
        print("%-6s ties %s: highest %s lowest %s" % ("PASS" if good else "FAIL", m, t[m][0], t[m][1])); ok &= good
    for name, rel, fn in CASES:
        for repin in (False, True):
            rej, msg = run_case(a.inputs, rel, fn, repin)
            if not repin:
                rej = rej and "pin" in msg
            else:
                rej = rej and "pin" not in msg and "research code" not in msg
            print("%-6s %s [%s]: %s" % ("PASS" if rej else "FAIL", name, "repinned" if repin else "pinned", msg)); ok &= rej
    # a changed research script must be rejected by its recorded identity
    with tempfile.TemporaryDirectory() as td:
        for k in list(b.PINS) + list(b.CODE_PINS):
            os.makedirs(os.path.dirname(os.path.join(td, k)), exist_ok=True)
            shutil.copy2(os.path.join(a.inputs, k), os.path.join(td, k))
        open(os.path.join(td, "petrol-case/code/cpi_deciles.py"), "a").write("\n# changed\n")
        try:
            b.render(td); good = False; msg = "accepted"
        except b.Fail as e:
            good = "research code" in str(e); msg = str(e)
        print("%-6s changed research script rejected: %s" % ("PASS" if good else "FAIL", msg)); ok &= good
    # output tampering must fail --check, without writing tracked files
    with tempfile.TemporaryDirectory() as t:
        for rel in b.OUTPUTS:
            os.makedirs(os.path.dirname(os.path.join(t, rel)) or t, exist_ok=True)
            shutil.copy2(os.path.join(REPO, rel), os.path.join(t, rel))
        before = {rel: open(os.path.join(REPO, rel), "rb").read() for rel in b.OUTPUTS}
        tp = os.path.join(t, "petrol.html")
        open(tp, "ab").write(b" ")
        r = subprocess.run([sys.executable, os.path.join(HERE, "build_petrol_module.py"), "--inputs", a.inputs, "--out", t, "--check"], capture_output=True, text=True)
        after_tmp = open(tp, "rb").read()
        good = r.returncode == 1 and after_tmp.endswith(b" ") and all(open(os.path.join(REPO, rel), "rb").read() == before[rel] for rel in b.OUTPUTS)
        print("%-6s tampered output rejected by --check, nothing rewritten: %s" % ("PASS" if good else "FAIL", r.stderr.strip())); ok &= good
    print("ALL PASS" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
