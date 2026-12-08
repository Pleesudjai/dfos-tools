"""dfos_viewer3d.py - build a 3D viewer of DFOS strain along the fiber path, from a segment table and ODiSI files.

One command, no code to write. The page shows the slab, every fiber walking through it in plan and depth, and the strain
of the chosen record drawn gage by gage along the path, raw or clean, filtered by direction (x, y) and face (top,
bottom). Click a fiber for its strain against sensor length. Generalized from a field project review page (2026-12).

    py -3.13 dfos_viewer3d.py --segments segments.csv --records <folder of ODiSI *_full.tsv> --out <site folder>
        [--slabs slabs.csv] [--grid grid.csv] [--aliases aliases.csv] [--clean c100a4_v1|c100_v1|c100p_v1|none]
        [--group-by folder|test_name|file] [--max-steps 20] [--title "..."]

Then double click <site folder>/index.html. No server, no install, works offline. Record files load on demand.

INPUTS (examples in templates/viewer3d_inputs/)
    segments.csv  the segment table of the skill (references/records-and-frames.md), one row per straight run of a cable.
                  Required: cable, seq, s0_m, s1_m, X0_site_m, Y0_site_m, Z0_m, X1_site_m, Y1_site_m, Z1_m.
                  Optional: version (default design), slab, run (turn rows are drawn dashed and never cleaned), source
                  (default odisi), from_label, to_label, suspect. X, Y in plan (m), Z height above the slab bottom (m).
    slabs.csv     optional. slab, thickness_m, outline as "x y; x y; ..." in the same X, Y frame. Without it each slab is
                  the box around its fibers plus 0.3 m, and the page says the outline is not surveyed.
    grid.csv      optional. axis (x or y), name, pos_m, and optional slab and kind (column, row). Grid lines drawn on the
                  top and bottom face with their names, and named in the axis card (x, column 1 to 23).
    aliases.csv   optional. pattern, lo_m, hi_m, cable. A regex on the ODiSI Sensor Name and a sensor length range that
                  name a cable, when the header does not carry a code such as F12_1. The cable is never read from a file name.

RULES KEPT (SKILL.md). Raw files are hashed before and after, a change stops the build. Raw and clean are both shipped.
The clean settings are written on the page as not ruled. A value is a change since the tare, not shrinkage or expansion.
"""
import argparse
import base64
import csv
import glob
import html
import io
import json
import os
import re
import shutil
import sys
from datetime import datetime

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dfos_clean as dc  # noqa: E402
import dfos_records as rec  # noqa: E402

ASSETS = os.path.join(os.path.dirname(HERE), "assets")
VIEWER = os.path.join(ASSETS, "viewer3d")
REQUIRED = ["cable", "seq", "s0_m", "s1_m", "X0_site_m", "Y0_site_m", "Z0_m", "X1_site_m", "Y1_site_m", "Z1_m"]
SETTINGS = {"c100a4_v1": dc.C100_A4, "c100_v1": dc.C100_V1, "c100p_v1": dc.C100P_V1, "none": None}


def b64(a):
    return base64.b64encode(np.asarray(a, dtype="<f4").tobytes()).decode("ascii")


def read_csv(path):
    with io.open(rec.lp(path), encoding="utf-8-sig", newline="") as fh:
        return [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(fh)]


# ------------------------------------------------------------------ geometry
def load_segments(path):
    rows = read_csv(path)
    if not rows:
        raise SystemExit("segments file %s is empty" % path)
    missing = [c for c in REQUIRED if c not in rows[0]]
    if missing:
        raise SystemExit("segments file lacks columns %s, see templates/viewer3d_inputs/segments.csv" % missing)
    out = []
    for r in rows:
        r.setdefault("version", "design"); r["version"] = r["version"] or "design"
        r.setdefault("source", "odisi"); r["source"] = r["source"] or "odisi"
        r.setdefault("slab", "slab"); r["slab"] = r["slab"] or "slab"
        for k in ("from_label", "to_label", "suspect", "run"):
            r.setdefault(k, "")
        f = {k: float(r[k]) for k in REQUIRED[2:]}
        dx, dy = f["X1_site_m"] - f["X0_site_m"], f["Y1_site_m"] - f["Y0_site_m"]
        plan = (dx * dx + dy * dy) ** 0.5
        if r["run"] == "turn" or plan < 1e-6:
            r["run"], d = "turn", "turn"
        else:
            ang = abs(np.degrees(np.arctan2(dy, dx))) % 180
            d = "x" if (ang < 20 or ang > 160) else ("y" if 70 < ang < 110 else "diagonal")
            r["run"] = r["run"] or ("along x" if d == "x" else "along y" if d == "y" else "diagonal")
        if f["s1_m"] < f["s0_m"]:
            raise SystemExit("segment %s seq %s has s1 < s0" % (r["cable"], r["seq"]))
        r.update({k: "%.6f" % v for k, v in f.items()})
        r["_dir"], r["_f"] = d, f
        out.append(r)
    return out


def load_slabs(path, segs):
    slabs = {}
    if path:
        for r in read_csv(path):
            pts = [[float(v) for v in p.split()] for p in r["outline"].split(";") if p.strip()]
            if len(pts) < 3:
                raise SystemExit("slab %s outline needs three points or more" % r["slab"])
            slabs[r["slab"]] = dict(slab=r["slab"], thickness=float(r["thickness_m"]), outline=pts,
                                    basis="slabs.csv")
    for name in sorted({s["slab"] for s in segs}):
        if name in slabs:
            continue
        mine = [s["_f"] for s in segs if s["slab"] == name]
        xs = [v for f in mine for v in (f["X0_site_m"], f["X1_site_m"])]
        ys = [v for f in mine for v in (f["Y0_site_m"], f["Y1_site_m"])]
        zs = [v for f in mine for v in (f["Z0_m"], f["Z1_m"])]
        m = 0.3
        slabs[name] = dict(slab=name, thickness=max(max(zs) + 0.025, 0.05),
                           outline=[[min(xs) - m, min(ys) - m], [max(xs) + m, min(ys) - m], [max(xs) + m, max(ys) + m],
                                    [min(xs) - m, max(ys) + m]],
                           basis="box around the fibers plus 0.3 m, NOT a surveyed outline, give slabs.csv")
    for s in segs:
        t = slabs[s["slab"]]["thickness"]
        z = 0.5 * (s["_f"]["Z0_m"] + s["_f"]["Z1_m"])
        s["_face"] = "turn" if s["_dir"] == "turn" else ("bottom" if z <= 0.5 * t else "top")
    return slabs


# ------------------------------------------------------------------ records
def find_files(root):
    if os.path.isfile(root):
        return [root]
    pats = [os.path.join(root, "**", "*.tsv"), os.path.join(root, "**", "*.txt")]
    files = sorted({p for pat in pats for p in glob.glob(pat, recursive=True)})
    return [p for p in files if "gages" not in os.path.basename(p).lower()]


def load_grid(path):
    if not path:
        return []
    out = []
    for r in read_csv(path):
        if r.get("axis") not in ("x", "y"):
            raise SystemExit("grid.csv axis must be x or y, got %r" % r.get("axis"))
        out.append(dict(axis=r["axis"], name=r["name"], pos=float(r["pos_m"]), slab=r.get("slab", ""), kind=r.get("kind", "")))
    return out


def load_aliases(path):
    if not path:
        return []
    return [(r["pattern"], float(r["lo_m"]), float(r["hi_m"]), r["cable"]) for r in read_csv(path)]


def steps_of(r, max_steps):
    """Burst medians when the file holds bursts, else scans spread evenly over the record (a load ramp)."""
    data, times, bursts = r["data"], r["times"], r["bursts"]
    if len(bursts) > 1:
        idx = bursts if len(bursts) <= max_steps else [bursts[int(i)] for i in np.linspace(0, len(bursts) - 1, max_steps)]
        return [("burst median, %d scans" % (b - a), times[a], rec.burst_median(data[a:b])) for a, b in idx]
    n = len(times)
    pick = sorted(set(int(round(i)) for i in np.linspace(0, n - 1, min(n, max_steps))))
    return [("scan %d of %d" % (i + 1, n), times[i], data[i]) for i in pick]


def build(a):
    segs = load_segments(a.segments)
    slabs = load_slabs(a.slabs, segs)
    st = SETTINGS[a.clean]
    legs = {}
    if st is not None:
        rows = [{k: v for k, v in s.items() if not k.startswith("_")} for s in segs]
        version0 = "design" if any(s["version"] == "design" for s in segs) else segs[0]["version"]
        legs = dc.legs_from_rows(rows, version=version0, sources=("odisi", "guess"))
    cables = {s["cable"] for s in segs}
    aliases = load_aliases(a.aliases)

    files = find_files(a.records)
    if not files:
        raise SystemExit("no ODiSI .tsv or .txt file under %s" % a.records)
    before = {p: rec.sha256_of(p) for p in files}
    groups, skipped = [], []
    good = []
    for p in files:
        try:
            rec.read_odisi_tsv(p)
            good.append(p)
        except Exception as e:  # not an ODiSI full file
            skipped.append(dict(file=p, why="not an ODiSI full export, %s" % e))
    records = rec.group_records(good)

    os.makedirs(os.path.join(a.out, "data"), exist_ok=True)
    tests = {}
    for r in records:
        src = r["sources"][0]
        hdr = r["hdr"]
        try:
            cable = rec.cable_from_header(hdr.get("sensor_name", ""), hdr.get("length_m", "0") or 0, aliases=aliases)
        except ValueError as e:
            skipped.append(dict(file=src, why=str(e)))
            continue
        key = {"folder": os.path.basename(os.path.dirname(src)), "test_name": hdr.get("test_name", "") or "no test name",
               "file": os.path.splitext(os.path.basename(src))[0]}[a.group_by]
        x = np.asarray(r["x"], dtype=float)
        dx = float(np.median(np.diff(x))) if x.size > 1 else 0.0026
        uniform = x.size < 2 or np.max(np.abs(x - (x[0] + dx * np.arange(x.size)))) <= dx
        steps = []
        for label, t, raw in steps_of(r, a.max_steps):
            row = dict(label=label, t=t, r=b64(raw))
            if st is not None and cable in cables:
                try:
                    out = dc.clean_profile(x, raw, legs=legs.get(cable), st=st, cable=cable)
                    row["c"] = b64(out["clean"])
                except ValueError as e:
                    row["cerr"] = str(e)
            steps.append(row)
        f = dict(cable=cable, file=os.path.relpath(src, a.records) if os.path.isdir(a.records) else os.path.basename(src),
                 sensor=hdr.get("sensor_name", ""), tare=r["tare_group"], tare_name=hdr.get("tare_name", ""),
                 n=int(x.size), x0=float(x[0]), dx=dx, placed=cable in cables, duplicates=len(r["sources"]) - 1,
                 steps=steps)
        if not uniform:
            f["x"] = b64(x)
        tests.setdefault(key, []).append(f)

    manifest_tests = []
    for k, (name, fl) in enumerate(sorted(tests.items())):
        rid = "rec_%03d" % (k + 1)
        payload = "DFOS_REC(%s, %s);\n" % (json.dumps(rid), json.dumps(dict(files=fl), separators=(",", ":")))
        with io.open(os.path.join(a.out, "data", rid + ".js"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
        manifest_tests.append(dict(id=rid, name=name, nsteps=max(len(f["steps"]) for f in fl),
                                   files=[dict(cable=f["cable"], placed=f["placed"], tare=f["tare"]) for f in fl]))

    after = {p: rec.sha256_of(p) for p in files}
    changed = [p for p in files if before[p] != after[p]]
    if changed:
        raise SystemExit("RAW FILES CHANGED during the build, stop: %s" % changed)

    seg_out = [dict(v=s["version"], c=s["cable"], seq=int(float(s["seq"])), s0=s["_f"]["s0_m"], s1=s["_f"]["s1_m"],
                    X0=s["_f"]["X0_site_m"], Y0=s["_f"]["Y0_site_m"], Z0=s["_f"]["Z0_m"], X1=s["_f"]["X1_site_m"],
                    Y1=s["_f"]["Y1_site_m"], Z1=s["_f"]["Z1_m"], run=s["run"], dir=s["_dir"], face=s["_face"],
                    slab=s["slab"], a=s["from_label"], b=s["to_label"], src=s["source"]) for s in segs]
    manifest = dict(title=a.title, built=datetime.now().strftime("%Y-%m-%d %H:%M"),
                    clean=(dict(dc.settings_record(st)) if st is not None else None), clean_name=a.clean,
                    group_by=a.group_by, slabs=list(slabs.values()), segs=seg_out, grid=load_grid(getattr(a, "grid", "")),
                    versions=sorted({s["version"] for s in segs}, key=lambda v: (v != "design", v)),
                    tests=manifest_tests, skipped=skipped)
    write_page(a.out, manifest)
    return manifest


def write_page(out, manifest):
    vend = os.path.join(out, "vendor")
    os.makedirs(vend, exist_ok=True)
    for name in ("three.min.js", "OrbitControls.js", "CSS2DRenderer.js", "LICENSE"):
        shutil.copyfile(os.path.join(VIEWER, "vendor", name), os.path.join(vend, name))
    shutil.copyfile(os.path.join(ASSETS, "strain_core.js"), os.path.join(out, "strain_core.js"))
    shutil.copyfile(os.path.join(VIEWER, "viewer3d.js"), os.path.join(out, "viewer3d.js"))
    tpl = io.open(os.path.join(VIEWER, "viewer.html"), encoding="utf-8").read()
    data = json.dumps(manifest, separators=(",", ":")).replace("</", "<\\/")
    page = tpl.replace("{{TITLE}}", html.escape(manifest["title"])).replace("{{MANIFEST}}", data)
    with io.open(os.path.join(out, "index.html"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--segments", required=True)
    ap.add_argument("--records", required=True, help="a folder of ODiSI full exports, searched recursively, or one file")
    ap.add_argument("--out", required=True)
    ap.add_argument("--slabs", default="")
    ap.add_argument("--grid", default="")
    ap.add_argument("--aliases", default="")
    ap.add_argument("--clean", default="c100a4_v1", choices=sorted(SETTINGS))
    ap.add_argument("--group-by", dest="group_by", default="folder", choices=["folder", "test_name", "file"])
    ap.add_argument("--max-steps", dest="max_steps", type=int, default=20)
    ap.add_argument("--title", default="DFOS strain along the fiber path")
    a = ap.parse_args(argv)
    m = build(a)
    nf = sum(len(t["files"]) for t in m["tests"])
    unplaced = sorted({f["cable"] for t in m["tests"] for f in t["files"] if not f["placed"]})
    print("viewer written to %s" % os.path.abspath(os.path.join(a.out, "index.html")))
    print("%d records in %d groups, %d segments, versions %s, clean %s (not ruled)"
          % (nf, len(m["tests"]), len(m["segs"]), ", ".join(m["versions"]), a.clean))
    if unplaced:
        print("NOT PLACED, no segment rows for cable(s) %s, shown in the chart only" % ", ".join(unplaced))
    for s in m["skipped"]:
        print("SKIPPED %s, %s" % (s["file"], s["why"]))
    for sl in m["slabs"]:
        if sl["basis"] != "slabs.csv":
            print("slab %s outline is a %s" % (sl["slab"], sl["basis"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
