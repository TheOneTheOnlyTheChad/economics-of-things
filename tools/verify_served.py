#!/usr/bin/env python3
"""Served-files manifest and verifier for The Economics of Things site.

  python3 tools/verify_served.py --write            # (re)write release/served-files.json from the working tree
  python3 tools/verify_served.py --dir .            # check a local tree against the manifest
  python3 tools/verify_served.py --base https://theonetheonlythechad.github.io/economics-of-things/

The manifest lists every file a visitor's browser is meant to load (pages, stylesheet, assets), with
size and SHA-256. --base fetches each one over HTTP (decoded body, no cache) and compares bytes.
Exit 0 only if every file matches; nothing is ever written except by --write. Standard library only.
"""
import argparse, hashlib, json, os, sys, urllib.request

MANIFEST = "release/served-files.json"
SERVED_ROOT_FILES = ["index.html", "sources.html", "petrol.html", "provenance.html", "style.css"]
SERVED_DIRS = ["assets", "fuel", "rand"]


def served_paths(root):
    paths = [p for p in SERVED_ROOT_FILES if os.path.isfile(os.path.join(root, p))]
    for d in SERVED_DIRS:
        for dp, dn, fn in os.walk(os.path.join(root, d)):
            dn.sort()
            for f in sorted(fn):
                if f.startswith("."):
                    continue
                paths.append(os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/"))
    return sorted(paths)


def ident(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def load(root):
    with open(os.path.join(root, MANIFEST), encoding="utf-8") as f:
        m = json.load(f)
    return m["files"]


def fetch(url):
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    a = argparse.ArgumentParser()
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--dir")
    g.add_argument("--base")
    a.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    o = a.parse_args()
    root = os.path.abspath(o.root)
    if o.write:
        files = [dict(path=p, **ident(open(os.path.join(root, p), "rb").read())) for p in served_paths(root)]
        out = json.dumps({"description": "Files a visitor's browser loads from this site, with size and SHA-256. Check with tools/verify_served.py.",
                          "files": files}, indent=1, ensure_ascii=False) + "\n"
        os.makedirs(os.path.join(root, "release"), exist_ok=True)
        open(os.path.join(root, MANIFEST), "w", encoding="utf-8", newline="\n").write(out)
        print("WROTE %s: %d files" % (MANIFEST, len(files)))
        return 0
    files = load(root)
    bad = 0
    if o.dir:
        listed = set(f["path"] for f in files)
        extra = [p for p in served_paths(os.path.abspath(o.dir)) if p not in listed]
        for p in extra:
            print("EXTRA (served but not in manifest): " + p); bad += 1
    for f in files:
        try:
            b = open(os.path.join(os.path.abspath(o.dir), f["path"]), "rb").read() if o.dir else fetch(o.base.rstrip("/") + "/" + f["path"])
        except Exception as e:
            print("MISSING %s (%s)" % (f["path"], e)); bad += 1; continue
        got = ident(b)
        if got != {"bytes": f["bytes"], "sha256": f["sha256"]}:
            print("DIFF %s: %d bytes %s… (expected %d %s…)" % (f["path"], got["bytes"], got["sha256"][:12], f["bytes"], f["sha256"][:12])); bad += 1
    if bad:
        print("FAIL: %d of %d files differ or are missing" % (bad, len(files)))
        return 1
    print("OK: %d of %d served files byte-identical" % (len(files), len(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
