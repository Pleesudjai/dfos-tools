"""End to end self test of the dfos-digital-twin processing scripts on a synthetic slab, no project data needed.

It proves the scripts talk to each other. One cable S1 runs a bottom leg along a row at X 1.0 m from Y 0.5 to 9.5 m,
turns up 125 mm, and runs back on the top face. Every answer is planted and must be recovered.

    records     three ODiSI style TSV files, one a byte copy, two tare rows, bursts of 5 scans one hour apart
    cleaning    a spike inside a gap leaves no dip, a gap longer than N splits, nothing is written off the legs, and
                the active4 rule reproduces MATLAB R2024b on the verbatim Active4.m loop (active4_reference.json)
    matching    the top fiber is laid +40 mm off its design line at the plate at 4.0 m and -20 mm at 7.0 m, the matcher
                recovers both, piecewise, and the adjusted version moves only the top leg
    curvature   the adjusted curvature at the plate is larger and closer to the plate than the design one
    moment      a curvature of phi_cr returns M_cr, sign kept, no moment beyond the curve
    route check the slab scale profile mirrors about the turn at 10.1 m and the turn drops gages
    atlas       the HTML atlas is written and its script passes node --check
    viewer      the 3D viewer is built from the demo slab of make_viewer_demo.py, two records of two cables each, x, y,
                top and bottom classed, raw files unchanged, viewer3d.js passes node --check

Run:  python selftest.py            (python 3.10+, numpy, scipy, node optional)
      python selftest.py --keep DIR  (keep the synthetic files and the atlas in DIR)
Exit code 0 when every check passes.
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dfos_atlas as atlas  # noqa: E402
import dfos_clean as dc  # noqa: E402
import dfos_curvature as cv  # noqa: E402
import dfos_layout as lay  # noqa: E402
import dfos_records as rec  # noqa: E402
import dfos_route_check as route  # noqa: E402

PITCH = 0.0026
SEP = 0.125
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "   " + str(detail)))


def segment_rows():
    rows = []
    for version, dy in (("design", 0.0), ("asbuilt", 0.05)):
        base = dict(version=version, cable="S1", source="odisi", slab="SYN", suspect="")
        rows += [dict(base, seq=1, from_label="A1B", to_label="A9B", s0_m="1.0000", s1_m="10.0000", X0_site_m="1.0", Y0_site_m=str(0.5 + dy),
                      Z0_m="0.0", X1_site_m="1.0", Y1_site_m=str(9.5 + dy), Z1_m="0.0", run="along row"),
                 dict(base, seq=2, from_label="A9B", to_label="A9T", s0_m="10.0000", s1_m="10.2000", X0_site_m="1.0", Y0_site_m=str(9.5 + dy),
                      Z0_m="0.0", X1_site_m="1.0", Y1_site_m=str(9.5 + dy), Z1_m=str(SEP), run="turn"),
                 dict(base, seq=3, from_label="A9T", to_label="A1T", s0_m="10.2000", s1_m="19.2000", X0_site_m="1.0", Y0_site_m=str(9.5 + dy),
                      Z0_m=str(SEP), X1_site_m="1.0", Y1_site_m=str(0.5 + dy), Z1_m=str(SEP), run="along row")]
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", default="")
    a = ap.parse_args()
    work = a.keep or tempfile.mkdtemp(prefix="dfos_selftest_")
    os.makedirs(work, exist_ok=True)
    rng = np.random.default_rng(2026)
    s = 0.08 + np.arange(int(round((20.0 - 0.08) / PITCH))) * PITCH
    y_bottom = 0.5 + (s - 1.0)
    y_top_design = 9.5 - (s - 10.2)
    on_b, on_t = (s >= 1.0) & (s < 10.0), (s >= 10.2) & (s < 19.2)

    # ---------------------------------------------------------------- segment table and legs
    rows = segment_rows()
    legs = dc.legs_from_rows(rows)
    check("legs, one bottom and one top leg of 9 m on S1", [round(l["s1"] - l["s0"], 3) for l in legs["S1"]] == [9.0, 9.0], legs)
    bad = [dict(r) for r in rows]
    bad[3]["s1_m"] = "10.0500"
    try:
        dc.legs_from_rows(bad)
        check("legs are refused when design and as-built disagree on a sensor length", False)
    except ValueError:
        check("legs are refused when design and as-built disagree on a sensor length", True)

    # ---------------------------------------------------------------- a point load record with planted offsets
    def record(plate_y, top_offset):
        b = np.where(on_b, 80 * np.exp(-((y_bottom - plate_y) / 0.20) ** 2), np.nan)
        t = np.where(on_t, -60 * np.exp(-((y_top_design + top_offset - plate_y) / 0.15) ** 2), np.nan)
        v = np.where(on_b, b, np.where(on_t, t, rng.normal(0, 800, s.size))) + rng.normal(0, 1.5, s.size)
        return v
    raw4 = record(4.0, 0.04)
    i_spike = np.flatnonzero(on_b)[1200]
    raw4[i_spike - 4:i_spike + 6] = np.nan
    raw4[i_spike] = -65.4                                 # a spike inside a gap
    raw4[np.flatnonzero(on_b)[2000]] = 300.0
    j = np.flatnonzero(on_t & (y_top_design > 7.9) & (y_top_design < 8.1))[:30]
    raw4[j] = np.nan                                      # a gap longer than N on the top leg
    out = dc.clean_profile(s, raw4, legs=legs["S1"], cable="S1")
    gap = np.arange(i_spike - 4, i_spike + 6)
    check("clean, a spike inside a gap leaves no dip", np.max(np.abs(out["despiked"][gap])) < 4.0, out["despiked"][gap])
    check("clean, nothing is written off the legs", np.all(np.isnan(out["clean"][~(on_b | on_t)])))
    check("clean, a gap longer than N splits the top leg and stays empty", np.all(np.isnan(out["clean"][j])) and
          sum(p["kind"] == "gap longer than N" for p in out["pieces"]) == 1)
    pk = np.nanmax(out["clean"][on_b])
    check("clean, the bottom peak of 80 keeps at least 90 percent", 72 <= pk <= 82, pk)
    check("clean, every value carries its settings and not ruled by default",
          out["settings"]["version"] == "c100_v1" and out["settings"]["rulings"]["cutoff_m"] == "not ruled")

    # the NOVO MATLAB rule, against the answer MATLAB R2024b gave on the verbatim loop (make_active4_reference.py)
    ref = json.load(io.open(os.path.join(HERE, "active4_reference.json"), encoding="utf-8"))
    rs, rv = np.array(ref["s"]), np.array(ref["v"])
    mask, passes = dc.active4_outliers(rs, rv)
    check("clean, active4 flags the readings MATLAB flagged, in the same passes",
          np.flatnonzero(mask).tolist() == ref["outlier_idx"] and passes == ref["iterations"],
          (np.flatnonzero(mask).tolist(), passes))
    w4 = dc.remove_spikes(rs, rv, dc.C100_A4)[0]
    check("clean, active4 replaced values equal MATLAB interp1 extrap within 1e-9",
          float(np.max(np.abs(w4 - np.array(ref["strain_cleaned"])))) < 1e-9)
    rep_port = np.flatnonzero(dc.remove_spikes(rs, rv, dc.C100_V1)[2]).tolist()
    check("clean, port_v1 is NOT active4, it misses both end spikes of the reference profile",
          0 not in rep_port and 1199 not in rep_port and 0 in ref["outlier_idx"] and 1199 in ref["outlier_idx"], rep_port)

    # ---------------------------------------------------------------- leg pairs and peak matching
    pairs = lay.pair_legs([l for ls in legs.values() for l in ls], rows)
    check("pairs, one bottom and top pair on the row line", len(pairs) == 1, [p["pair_id"] for p in pairs])
    pr = pairs[0]
    kb, kt = pr["bottom"]["plan"]["knots"], pr["top"]["plan"]["knots"]

    def profile(v, leg, knots):
        o = dc.clean_profile(s, v, legs=legs["S1"], cable="S1")
        m = (s >= leg["s0"]) & (s < leg["s1"]) & np.isfinite(o["clean"]) & ((o["flags"] & dc.FLAG_EDGE) == 0)
        p = lay.plan_of(knots, s[m])
        order = np.argsort(p)
        return p[order], o["clean"][m][order], o
    recs, cleaned = [], {}
    for plate, off in ((4.0, 0.04), (7.0, -0.02)):
        v = raw4 if plate == 4.0 else record(plate, off)
        pb, b, ob = profile(v, pr["bottom"], kb)
        pt, t, _ = profile(v, pr["top"], kt)
        sc = lay.score_record(pb, b, pt, t, plate)
        recs.append(dict(p0=plate, sc=sc))
        cleaned[plate] = (v, ob)
        check("match, record at %.1f m recovers the planted top offset %+.0f mm" % (plate, off * 1000),
              sc is not None and abs(sc["best"] - off) <= 0.0053, None if sc is None else sc["best"])
    fit = lay.fit_top_leg(recs)
    ks = sorted(fit["knots"])
    check("match, the two plates disagree so the fit is piecewise with knots near +40 and -20 mm",
          fit["shape"] == "piecewise" and len(ks) == 2 and abs(ks[0][1] - 0.04) < 0.004 and abs(ks[1][1] + 0.02) < 0.004, fit)
    adj = lay.adjusted_segments(rows, legs, {pr["top_key"]: fit["knots"]})
    bottom_adj = [r for r in adj if r["from_label"] == "A1B"]
    knots_rows = [r for r in adj if r["from_label"].startswith("knot") or r["to_label"].startswith("knot")]
    top_end = next(r for r in adj if r["to_label"] == "A1T")
    check("adjusted, the bottom leg keeps its design position", bottom_adj and bottom_adj[0]["Y0_site_m"] == "0.5000")
    check("adjusted, two knots split the top leg and its end moves by the end knot shift",
          len(knots_rows) == 3 and abs(float(top_end["Y1_site_m"]) - (0.5 + ks[0][1])) < 1e-4 and
          [r["from_label"] for r in adj if r["cable"] == "S1"][3] == "knot 7.000", [(r["from_label"], r["to_label"]) for r in adj])

    # ---------------------------------------------------------------- curvature and moment
    paths = cv.Paths(rows + adj)
    v, ob = cleaned[4.0]
    rec_b = dict(x=s, clean=ob["clean"], raw=v)
    peaks = {}
    for version in ("design", "adjusted"):
        res = cv.pair_curvature(rec_b, rec_b, (pr["bottom"]["s0"], pr["bottom"]["s1"]), (pr["top"]["s0"], pr["top"]["s1"]),
                                pr["run"], paths, version, SEP, "S1", "S1")
        near = np.abs(res["plan"] - 4.0) <= 0.5
        i = np.flatnonzero(near)[np.argmax(res["phi"][near])]
        peaks[version] = (float(res["phi"][i]), float(res["plan"][i]))
    check("curvature, adjusted reads a larger sagging peak than design", peaks["adjusted"][0] > peaks["design"][0] > 0, peaks)
    check("curvature, the adjusted peak sits within 15 mm of the plate and near (80 + 60) / 0.125",
          abs(peaks["adjusted"][1] - 4.0) <= 0.015 and 900 <= peaks["adjusted"][0] <= 1150, peaks)
    phi = np.array([0.0005, 0.001, 0.005, 0.01])
    M = np.array([5.0, 10.0, 18.0, 20.0])
    sec = cv.Section({"S": (phi, M)}, cracking={"S": (0.001, 10.0)})
    check("moment, the gate at phi_cr returns M_cr", max(sec.gate().values()) < 1e-9)
    mm = sec.moment([-1000.0, 250.0, 50000.0], "S", "S")
    check("moment, sign kept, origin used below the first point, no moment beyond the curve",
          abs(mm[0] + 10.0) < 1e-9 and abs(mm[1] - 2.5) < 1e-9 and np.isnan(mm[2]), mm)

    # ---------------------------------------------------------------- no-load records, bursts, route check
    def y_of(ss):
        return np.where((ss >= 1.0) & (ss < 10.0), 0.5 + (ss - 1.0), np.where((ss >= 10.2) & (ss < 19.2), 9.5 - (ss - 10.2), np.nan))
    shape = 120 + 90 * np.cos(2 * np.pi * (y_of(s) - 5.0) / 9.0) + 25 * np.sin(2 * np.pi * y_of(s) / 1.3)
    turn = (s >= 10.0) & (s < 10.2)
    lead = ~(on_b | on_t | turn)
    t0 = ["2026-05-19 20:00:0%d.000000" % k for k in range(5)] + ["2026-05-19 21:00:0%d.000000" % k for k in range(5)]
    data = []
    for k in range(10):
        # the second burst adds a slab scale change, so the change profile mirrors about the turn as a real one does
        change = (30 + 40 * np.cos(2 * np.pi * (y_of(s) - 5.0) / 9.0)) if k >= 5 else 0.0
        row = np.where(on_b | on_t, shape + change + rng.normal(0, 2, s.size), rng.normal(0, 300, s.size))
        row[turn] = rng.normal(0, 400, turn.sum())
        row[turn & (rng.random(s.size) < 0.6)] = np.nan
        row[lead & (rng.random(s.size) < 0.02)] = np.nan
        data.append(row)
    data = np.vstack(data)
    fa, fb, fc = (os.path.join(work, n) for n in ("SYN_A_full.tsv", "SYN_A_copy_full.tsv", "SYN_C_full.tsv"))
    rec.write_odisi_tsv(fa, "SYN DT 20m S1", 20.0, s, np.zeros(s.size), t0, data, tare_name="after casting")
    shutil.copyfile(fa, fb)
    rec.write_odisi_tsv(fc, "SYN DT 20m S1", 20.0, s, np.ones(s.size), t0[:5], data[:5] - 5, tare_name="after casting")
    groups = rec.group_records([fa, fb, fc])
    check("records, three files are two records by MD5, the copy kept as a source",
          len(groups) == 2 and sorted(len(g["sources"]) for g in groups) == [1, 2])
    check("records, one tare NAME but two tare ROWS give two tare groups", sorted(g["tare_group"] for g in groups) == ["T1", "T2"])
    ga = next(g for g in groups if len(g["sources"]) == 2)
    check("records, bursts of 5 scans one hour apart", [b - a0 for a0, b in ga["bursts"]] == [5, 5], ga["bursts"])
    check("records, the cable comes from the header through an alias",
          rec.cable_from_header(ga["hdr"]["sensor_name"], ga["hdr"]["length_m"], aliases=[(r"20m S1", 19, 21, "S1")]) == "S1")
    try:
        rec.cable_from_header(ga["hdr"]["sensor_name"], ga["hdr"]["length_m"])
        check("records, a header with no cable code and no alias is refused", False)
    except ValueError:
        check("records, a header with no cable code and no alias is refused", True)
    scans = ga["data"][0:5]
    med = rec.burst_median(scans)
    cl = dc.clean_profile(s, med, legs=legs["S1"], cable="S1")
    bpath = os.path.join(work, "b0.bin")
    rec.write_burst(bpath, med, cl["clean"], scans, cl["flags"])
    r_raw, r_clean, r_scans, r_flags = rec.read_burst(bpath, s.size, 5)
    check("records, the burst binary reads back what was written", np.allclose(r_raw, med.astype("<f4"), equal_nan=True) and
          np.array_equal(r_flags, cl["flags"]) and np.allclose(r_scans, scans.astype("<f4"), equal_nan=True))
    tc = route.turn_check(s, [("burst median", med), ("change", rec.burst_median(ga["data"][5:10]) - med)], scans,
                          turn=(10.0, 10.2), ends=(1.0, 19.2))
    check("route check, the mirror center and the disturbed gages find the turn at 10.0 to 10.2 m", tc["passed"], tc)

    # ---------------------------------------------------------------- the atlas
    leg_rows = [dict(leg=l["leg"], a=l["from_label"], b=l["to_label"], s0=l["s0"], s1=l["s1"],
                     face="bottom" if l["z0_m"] < 0.01 else "top", run=l["run"]) for l in legs["S1"]]
    records = []
    for g in groups:
        bursts = []
        for k, (a0, b0) in enumerate(g["bursts"]):
            m = rec.burst_median(g["data"][a0:b0])
            bursts.append(dict(k=k, t0=g["times"][a0], ns=b0 - a0, age=0.8 + k / 24, raw=m,
                               clean=dc.clean_profile(s, m, legs=legs["S1"], cable="S1")["clean"]))
        records.append(dict(id="S1_" + g["tare_group"], test="synthetic", notes="", tare="after casting", tareGroup=g["tare_group"],
                            status="synthetic", sources=[dict(folder="selftest", file=os.path.basename(p), status="") for p in g["sources"]],
                            x0=float(s[0]), dx=PITCH, n=s.size, bursts=bursts))
    apath = os.path.join(work, "atlas.html")
    info = atlas.write_atlas(apath, [dict(cable="S1", slab="SYN", sensor="SYN DT 20m S1", route="synthetic", legs=leg_rows,
                                          records=records)], title="Synthetic atlas", warning="Synthetic records, temperature not removed.",
                             notes=["Self test of the dfos-digital-twin skill."], missing=["No temperature record."])
    html = io.open(apath, encoding="utf-8").read()
    check("atlas, one cable, two records, three bursts written", info["records"] == 2 and info["bursts"] == 3 and "Synthetic atlas" in html, info)
    if shutil.which("node"):
        js = os.path.join(work, "_atlas_script.js")
        io.open(js, "w", encoding="utf-8").write(re.findall(r"<script>(.*?)</script>", html, re.S)[-1])
        run = subprocess.run(["node", "--check", js], capture_output=True, text=True)
        check("atlas, the page script passes node --check", run.returncode == 0, run.stderr)
        test_js = os.path.join(HERE, "test_strain_core.js")
        run = subprocess.run(["node", "--test", test_js], capture_output=True, text=True)
        check("page core, node --test scripts/test_strain_core.js", run.returncode == 0, run.stdout[-600:])
    else:
        print("SKIP node is not installed, the page checks did not run")

    # ---------------------------------------------------------------- the 3D viewer, built from the demo slab
    import make_viewer_demo as demo  # noqa: E402
    import dfos_viewer3d as v3d  # noqa: E402
    dd = os.path.join(work, "viewer_demo")
    demo.main(dd)
    raw_before = {p: rec.sha256_of(p) for p in v3d.find_files(os.path.join(dd, "records"))}
    man = v3d.build(argparse.Namespace(segments=os.path.join(dd, "segments.csv"), slabs=os.path.join(dd, "slabs.csv"), grid=os.path.join(dd, "grid.csv"),
                                       records=os.path.join(dd, "records"), out=os.path.join(dd, "site"), aliases="",
                                       clean="c100a4_v1", group_by="folder", max_steps=20, title="Self test viewer"))
    check("viewer, two records of two cables each, both placed, none skipped",
          len(man["tests"]) == 2 and all(len(t["files"]) == 2 and all(f["placed"] for f in t["files"]) for t in man["tests"])
          and not man["skipped"], [(t["name"], t["files"]) for t in man["tests"]])
    check("viewer, the load ramp keeps 12 scans as steps, the no-load record 3 burst medians",
          sorted(t["nsteps"] for t in man["tests"]) == [3, 12], [t["nsteps"] for t in man["tests"]])
    check("viewer, segments classed x, y and turn, bottom and top",
          {(s["dir"], s["face"]) for s in man["segs"]} == {("x", "bottom"), ("x", "top"), ("y", "bottom"), ("y", "top"), ("turn", "turn")})
    check("viewer, grid of 6 columns and 5 rows read", sum(g["axis"] == "x" for g in man["grid"]) == 6 and sum(g["axis"] == "y" for g in man["grid"]) == 5)
    check("viewer, raw files unchanged by the build",
          all(rec.sha256_of(p) == h for p, h in raw_before.items()))
    site = os.path.join(dd, "site")
    check("viewer, index, viewer3d.js, strain_core.js, vendor and record files written",
          all(os.path.exists(os.path.join(site, f)) for f in ("index.html", "viewer3d.js", "strain_core.js",
                                                                "vendor/three.min.js", "data/rec_001.js", "data/rec_002.js")))
    if shutil.which("node"):
        run = subprocess.run(["node", "--check", os.path.join(site, "viewer3d.js")], capture_output=True, text=True)
        check("viewer, viewer3d.js passes node --check", run.returncode == 0, run.stderr)

    failed = [n for n, ok in RESULTS if not ok]
    print("%d checks, %d failed, files in %s" % (len(RESULTS), len(failed), work))
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
