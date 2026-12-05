#!/usr/bin/env python3
"""Measure the fuel slice-1 preview against its delivery budgets (spec 01.1 §5.4/§9, corrections 01.2).

python3 tools/measure_fuel_preview.py OUT_JSON [FIRST_ACTIVATION_REQUESTS_JSON]

Decoded bytes, gzip -9 and brotli q11 for every file, reported separately. The first-activation
request list comes from the browser check (what the page actually fetched when the explorer opened:
the default view V2 with SA, UK, US, NZ plus the V5 dot plot of all eligible places).
Fonts are reported as excluded (not measurable here; the house fonts are not added by this module).
"""
import glob, gzip, json, os, sys
import brotli

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1]
REQ = json.load(open(sys.argv[2]))["explorer"]["first_activation_requests"] if len(sys.argv) > 2 else None


def size(rel):
    b = open(os.path.join(REPO, rel), "rb").read()
    return {"decoded": len(b), "gzip9": len(gzip.compress(b, 9, mtime=0)), "brotli11": len(brotli.compress(b, quality=11))}


base_files = ["fuel/index.html", "style.css", "fuel/fuel.css", "assets/brand/eot-mark.svg", "assets/brand/favicon.ico", "assets/brand/eot-mark-small.svg"]
res = {"budgets": {"base_page_html_decoded": 40000, "static_page_decoded": 40000, "script_decoded": 30000, "data_file_decoded": 60000,
                   "first_activated_view_compressed_non_font": 40000},
       "base_page": {f: size(f) for f in base_files}}
res["base_page_total"] = {k: sum(v[k] for v in res["base_page"].values()) for k in ("decoded", "gzip9", "brotli11")}
pages = sorted(os.path.relpath(p, REPO) for p in glob.glob(os.path.join(REPO, "fuel", "**", "*.html"), recursive=True) if not p.endswith("fuel/index.html"))
res["static_pages"] = {p: size(p) for p in pages}
res["static_pages_max_decoded"] = max(v["decoded"] for v in res["static_pages"].values())
res["script"] = size("fuel/explorer.js")
res["data_files"] = {os.path.relpath(p, REPO): size(os.path.relpath(p, REPO)) for p in sorted(glob.glob(os.path.join(REPO, "fuel", "data", "*.json")))}
res["csv_files"] = {"count": len(glob.glob(os.path.join(REPO, "fuel", "t", "*.csv"))),
                    "max_decoded": max(os.path.getsize(p) for p in glob.glob(os.path.join(REPO, "fuel", "t", "*.csv")))}
if REQ is not None:
    fa = []
    for u in REQ:
        rel = u.split("?")[0].lstrip("/")
        if rel.startswith("assets/brand/"):
            continue            # already part of the base page (cached image)
        fa.append(rel)
    uniq = sorted(set(fa))
    res["first_activation_requests_observed"] = REQ
    res["first_activation_files"] = {f: size(f) for f in uniq}
    res["first_activation_total"] = {k: sum(v[k] for v in res["first_activation_files"].values()) for k in ("decoded", "gzip9", "brotli11")}
    res["cold_first_use_total"] = {k: res["base_page_total"][k] + res["first_activation_total"][k] for k in ("decoded", "gzip9", "brotli11")}
res["fonts"] = "excluded from the non-font budgets; the module adds no fonts (it links the same house font CSS as the released pages). Not measurable here: this environment cannot reach Google Fonts."
B = res["budgets"]
res["verdict"] = {
    "base_page_html": res["base_page"]["fuel/index.html"]["decoded"] <= B["base_page_html_decoded"],
    "static_pages": res["static_pages_max_decoded"] <= B["static_page_decoded"],
    "script": res["script"]["decoded"] <= B["script_decoded"],
    "data_files": all(v["decoded"] <= B["data_file_decoded"] for v in res["data_files"].values()),
    "first_activated_view": (res["first_activation_total"]["gzip9"] <= B["first_activated_view_compressed_non_font"]) if REQ is not None else None,
}
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps({"base_page_html": res["base_page"]["fuel/index.html"], "base_page_total": res["base_page_total"],
                  "static_max_decoded": res["static_pages_max_decoded"], "n_static_pages": len(pages), "script": res["script"],
                  "data_max_decoded": max(v["decoded"] for v in res["data_files"].values()),
                  "first_activation": res.get("first_activation_total"), "first_activation_files": list(res.get("first_activation_files", {})),
                  "cold_first_use": res.get("cold_first_use_total"), "verdict": res["verdict"]}, indent=1))
