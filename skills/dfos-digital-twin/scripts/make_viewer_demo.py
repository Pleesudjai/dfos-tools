"""make_viewer_demo.py - a synthetic slab with two fibers and two records, to try dfos_viewer3d.py before real data.

    py -3.13 make_viewer_demo.py <demo folder>
    py -3.13 dfos_viewer3d.py --segments <demo>/segments.csv --slabs <demo>/slabs.csv --grid <demo>/grid.csv --records <demo>/records --out <demo>/site

The slab is 6.0 x 4.0 m and 150 mm thick. Grid columns 1 to 6 at x = 0.5 to 5.5 m, rows A to E at y = 0.5 to 3.5 m. Cable F1_1 runs along
row C on the bottom, turns up and comes back on the top. Cable F2_1 does the same along column 3. Test 1 is a point load ramp at node C3 to 150 kN in 12 scans,
one file per cable as the ODiSI exports it. Test 2 is a no-load record of three bursts. Spikes and dropped gages are
planted so raw and clean differ. Every value here is invented, it is a demo and never a result.
"""
import io
import os
import sys
from datetime import datetime, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dfos_records as rec  # noqa: E402

PITCH = 0.0026
ZB, ZT = 0.025, 0.125
LOAD = (2.5, 2.0)        # node C3
COLUMNS = [(str(k + 1), 0.5 + k) for k in range(6)]                       # x = 0.5 to 5.5 m
ROWS = [(r, 0.5 + 0.75 * k) for k, r in enumerate("ABCDE")]              # y = 0.5 to 3.5 m

SEGMENTS = [
    # cable, seq, from, to, s0, s1, X0, Y0, Z0, X1, Y1, Z1, run
    ("F1_1", 1, "C1B", "C6B", 1.0, 6.0, 0.5, 2.0, ZB, 5.5, 2.0, ZB, "along x"),
    ("F1_1", 2, "C6B", "C6T", 6.0, 6.2, 5.5, 2.0, ZB, 5.5, 2.0, ZT, "turn"),
    ("F1_1", 3, "C6T", "C1T", 6.2, 11.2, 5.5, 2.0, ZT, 0.5, 2.0, ZT, "along x"),
    ("F2_1", 1, "A3B", "E3B", 1.0, 4.0, 2.5, 0.5, ZB, 2.5, 3.5, ZB, "along y"),
    ("F2_1", 2, "E3B", "E3T", 4.0, 4.2, 2.5, 3.5, ZB, 2.5, 3.5, ZT, "turn"),
    ("F2_1", 3, "E3T", "A3T", 4.2, 7.2, 2.5, 3.5, ZT, 2.5, 0.5, ZT, "along y"),
]
LENGTH = {"F1_1": 12.0, "F2_1": 8.0}


def place(cable, s):
    X = np.full(s.size, np.nan); Y = X.copy(); Z = X.copy()
    for c, _, _, _, s0, s1, x0, y0, z0, x1, y1, z1, run in SEGMENTS:
        if c != cable or run == "turn":
            continue
        m = (s >= s0) & (s <= s1)
        t = (s[m] - s0) / (s1 - s0)
        X[m], Y[m], Z[m] = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t
    return X, Y, Z


def main(out):
    os.makedirs(os.path.join(out, "records", "test 1 point load 150 kN"), exist_ok=True)
    os.makedirs(os.path.join(out, "records", "test 2 no load"), exist_ok=True)
    with io.open(os.path.join(out, "segments.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("version,cable,source,slab,seq,from_label,to_label,s0_m,s1_m,X0_site_m,Y0_site_m,Z0_m,X1_site_m,Y1_site_m,Z1_m,run\n")
        for c, q, a, b, s0, s1, x0, y0, z0, x1, y1, z1, run in SEGMENTS:
            fh.write("design,%s,odisi,DEMO,%d,%s,%s,%.4f,%.4f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%s\n"
                     % (c, q, a, b, s0, s1, x0, y0, z0, x1, y1, z1, run))
    with io.open(os.path.join(out, "slabs.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("slab,thickness_m,outline\nDEMO,0.150,0 0; 6 0; 6 4; 0 4\n")
    with io.open(os.path.join(out, "grid.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("axis,name,pos_m,kind\n")
        fh.writelines("x,%s,%.3f,column\n" % c for c in COLUMNS)
        fh.writelines("y,%s,%.3f,row\n" % r for r in ROWS)
    with io.open(os.path.join(out, "aliases.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("pattern,lo_m,hi_m,cable\n")   # header only, the demo sensor names carry F1_1 and F2_1

    rng = np.random.default_rng(7)
    t0 = datetime(2026, 12, 8, 9, 0, 0)
    for cable, L in LENGTH.items():
        s = 0.05 + np.arange(int(round((L - 0.05) / PITCH))) * PITCH
        X, Y, Z = place(cable, s)
        r = np.hypot(X - LOAD[0], Y - LOAD[1])
        bowl = np.where(np.isfinite(r), np.exp(-(r / 0.45) ** 2) - 0.25 * np.exp(-(r / 1.6) ** 2), 0.0)
        sign = np.where(Z < 0.075, 1.0, -0.6)                         # bottom in tension, top in compression
        # test 1, a load ramp, 12 scans 5 s apart, one burst
        times, rows = [], []
        for k in range(12):
            P = 150.0 * k / 11
            row = sign * bowl * 0.75 * P + rng.normal(0, 1.5, s.size)
            row[np.isnan(X)] = rng.normal(0, 250, np.isnan(X).sum())     # lead and turn read noise
            spikes = rng.random(s.size) < 0.002
            row[spikes] += rng.choice([-1, 1], spikes.sum()) * rng.uniform(150, 900, spikes.sum())
            row[rng.random(s.size) < 0.004] = np.nan
            rows.append(row); times.append((t0 + timedelta(seconds=5 * k)).isoformat(" ", "microseconds"))
        rec.write_odisi_tsv(os.path.join(out, "records", "test 1 point load 150 kN", "DEMO_%s_full.tsv" % cable),
                            "DEMO DT black %dm %s" % (L, cable), L, s, np.zeros(s.size), times, np.vstack(rows),
                            tare_name="before load")
        # test 2, no load, three bursts of 4 scans one hour apart, a slow change along the fiber
        times, rows = [], []
        for b in range(3):
            drift = (b * 12.0) * np.where(np.isfinite(X), np.cos((np.nan_to_num(X) + np.nan_to_num(Y)) / 2.5), 0)
            for k in range(4):
                row = drift + rng.normal(0, 1.5, s.size)
                row[np.isnan(X)] = rng.normal(0, 250, np.isnan(X).sum())
                row[rng.random(s.size) < 0.003] = np.nan
                rows.append(row)
                times.append((t0 + timedelta(hours=2 + b, seconds=5 * k)).isoformat(" ", "microseconds"))
        rec.write_odisi_tsv(os.path.join(out, "records", "test 2 no load", "DEMO_%s_noload_full.tsv" % cable),
                            "DEMO DT black %dm %s" % (L, cable), L, s, np.zeros(s.size), times, np.vstack(rows),
                            tare_name="after casting")
    print("demo inputs written to %s" % os.path.abspath(out))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "viewer_demo")
