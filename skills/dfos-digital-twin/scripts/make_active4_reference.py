"""Build active4_reference.json, the MATLAB answer that dfos_clean.active4_outliers must reproduce.

The loop is CUT from the NOVO source Fiber_Coor_Active4.m by line number (461 to 589, section 4.2), never retyped, and
run in MATLAB on a synthetic profile that reaches every branch (single spikes, a cluster, both end readings, a step, a
narrow real peak, noise). The self test reads the fixture, so it runs without MATLAB.

    py -3.13 make_active4_reference.py "<path>/Fiber_Coor_Active4.m"      (needs matlab on the PATH)
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST, LAST = 461, 589
EXPECT_MD5 = "0564da1da759b53e07ca58c4a5b20023"


def synthetic_profile():
    rng = np.random.default_rng(20260917)
    n, dx = 1200, 0.0026
    s = 10.0 + dx * np.arange(n)
    v = 60.0 * np.exp(-0.5 * ((s - 11.2) / 0.05) ** 2) + 2.0 * rng.standard_normal(n)
    v += 40.0 * np.exp(-0.5 * ((s - 12.0) / 0.004) ** 2)       # a narrow real peak, 8 mm wide
    v[900:] += 40.0                                           # a step
    v[100] += 300.0
    v[400] -= 1817.0
    v[700:703] += (150.0, 180.0, 160.0)                       # a cluster
    v[0] += 500.0
    v[-1] -= 400.0
    v[1000] += 30.0                                           # median test only
    return s, v


def main(src):
    body = open(src, encoding="utf-8").read().splitlines()
    md5 = hashlib.md5(open(src, "rb").read()).hexdigest()
    if md5 != EXPECT_MD5:
        print("WARNING, source MD5 %s differs from %s, check the line range" % (md5, EXPECT_MD5))
    loop = body[FIRST - 1:LAST]
    assert loop[0].strip().startswith("outlier_mask = false(n_pts, 1);"), loop[0]
    s, v = synthetic_profile()
    with tempfile.TemporaryDirectory() as tmp:
        np.savetxt(os.path.join(tmp, "in.csv"), np.column_stack([s, v]), delimiter=",", fmt="%.17g")
        fn = ["function active4_ref(folder)", "d = readmatrix(fullfile(folder, 'in.csv'));",
              "pos_raw = d(:, 1); strain_raw = d(:, 2); n_pts = length(strain_raw);",
              "gradient_limit = 5000; local_window = 21; local_tolerance = 25; max_iterations = 10;"]
        fn += loop
        fn += ["writematrix([outlier_idx(:) - 1], fullfile(folder, 'idx.csv'));",
               "writematrix(strain_cleaned(:), fullfile(folder, 'clean.csv'));",
               "writematrix(iter, fullfile(folder, 'iter.csv'));",
               "writematrix(version, fullfile(folder, 'ver.csv'));", "end"]
        with open(os.path.join(tmp, "active4_ref.m"), "w", encoding="utf-8") as fh:
            fh.write(chr(10).join(fn) + chr(10))
        cmd = ["matlab", "-batch", "cd('%s'); active4_ref('%s')" % (tmp.replace(chr(92), "/"), tmp.replace(chr(92), "/"))]
        subprocess.run(cmd, check=True)
        idx = np.atleast_1d(np.loadtxt(os.path.join(tmp, "idx.csv"), delimiter=",")).astype(int).tolist()
        clean = np.loadtxt(os.path.join(tmp, "clean.csv"), delimiter=",").tolist()
        it = int(np.loadtxt(os.path.join(tmp, "iter.csv")))
        ver = open(os.path.join(tmp, "ver.csv"), encoding="utf-8").read().strip()
    out = dict(source="Fiber_Coor_Active4.m section 4.2, lines %d to %d" % (FIRST, LAST), source_md5=md5,
               matlab_version=ver, settings=dict(gradient_limit=5000, local_window=21, local_tolerance=25,
                                                  max_iterations=10),
               s=s.tolist(), v=v.tolist(), outlier_idx=idx, strain_cleaned=clean, iterations=it)
    with open(os.path.join(HERE, "active4_reference.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    print("MATLAB %s, %d outliers in %d passes, written active4_reference.json" % (ver, len(idx), it))


if __name__ == "__main__":
    main(sys.argv[1])
