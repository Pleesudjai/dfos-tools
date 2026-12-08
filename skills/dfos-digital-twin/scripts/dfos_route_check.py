"""Check a cable route whose sensor lengths are TYPED (a workbook) and not exported by ODiSI.

Generalized from a field slab project (2026-09-17), where the 55 m cable of P had no named node and its route came
from typed workbook lengths. Two independent signatures locate a turn from one face to the other on the record itself.

    MIRROR       the bottom and top legs of one grid line see the same slab scale profile, so the profile smoothed by a
                 0.25 m median mirrors about the turn. Do NOT high pass the profile first, that removes exactly the
                 mirrored signal (a first version found r = 0.08 to 0.12, the smoothed one r = 0.81 and 0.85).
    DISTURBANCE  a bend from one face to the other drops gages and scatters, the most disturbed 0.1 m near the turn.

Gate the turn the route names. Report the lead ends as evidence, they sit among lead features and gate poorly.
"""
import warnings

import numpy as np
from scipy.ndimage import median_filter


def _fill(x, v):
    ok = np.isfinite(v)
    return np.interp(x, x[ok], v[ok])


def mirror_center(x, v, lo, hi, centers, dmin=0.5, smooth=0.25):
    """Pearson r of v(c - d) against v(c + d), d from dmin to the nearer end, for each candidate center c."""
    vv = _fill(x, v)
    k = int(round(smooth / float(np.median(np.diff(x))))) | 1
    sm = median_filter(vv, size=k, mode="nearest")
    out = []
    for c in centers:
        d = np.arange(dmin, min(c - lo, hi - c) - dmin, 0.01)
        out.append(float(np.corrcoef(np.interp(c - d, x, sm), np.interp(c + d, x, sm))[0, 1]) if d.size > 10 else np.nan)
    return np.array(out)


def disturbance(x, scans, lo, hi, win=0.1):
    """(position, largest dropped share, score) of the most disturbed window between lo and hi."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        med = np.nanmedian(scans, axis=0)
    vv = _fill(x, med)
    k = int(round(win / float(np.median(np.diff(x))))) | 1
    resid = np.abs(vv - median_filter(vv, size=k, mode="nearest"))
    drop = np.mean(~np.isfinite(scans), axis=0)
    m = (x >= lo) & (x <= hi)
    kk = max(1, int(round(win / float(np.median(np.diff(x))))))
    sd = np.convolve(drop[m], np.ones(kk) / kk, mode="same")
    sr = np.convolve(resid[m], np.ones(kk) / kk, mode="same")
    score = sd / max(sd.max(), 1e-9) + sr / max(sr.max(), 1e-9)
    i = int(np.argmax(score))
    return float(x[m][i]), float(drop[m].max()), float(score[i])


def turn_check(x, profiles, scans, turn, ends, search=1.25, tol=0.2, r_min=0.8):
    """profiles, [(label, strain array)] to mirror, scans (n_scans x n) of one burst, turn (s_bottom_end, s_top_start),
    ends (s_first, s_last) of the pair. PASS when every mirror center lies within tol of the turn with r >= r_min and
    the most disturbed window near the turn lies within tol of it."""
    mid = (turn[0] + turn[1]) / 2
    centers = np.arange(mid - search, mid + search, float(np.median(np.diff(x))))
    cases = []
    for label, v in profiles:
        r = mirror_center(x, v, ends[0], ends[1], centers)
        i = int(np.nanargmax(r))
        cases.append(dict(profile=label, best_center_m=float(centers[i]), r=float(r[i])))
    at, dmax, _ = disturbance(x, scans, mid - search, mid + search)
    passed = (all(turn[0] - tol <= c["best_center_m"] <= turn[1] + tol and c["r"] >= r_min for c in cases)
              and turn[0] - tol <= at <= turn[1] + tol)
    return dict(passed=bool(passed), mirror=cases, most_disturbed_m=at, max_dropped_share=dmax, turn=turn, tol=tol, r_min=r_min)
