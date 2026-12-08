"""Curvature from a bottom and a top fiber, and moment through a section moment-curvature curve.

Generalized from a field slab project (2026-09-17). At each bottom reading of a leg pair the top strain is taken at
the SAME PLAN POSITION along the line in the chosen position version, never at the same sensor length. No value where the
top leg does not cover the position or leaves a gap over max_gap (a gap in the line, not an interpolation across it).

    phi = (bottom strain - top strain) / separation, 1e-6 per m, sagging positive
    M   = section moment at |phi|, the origin added below the first stored point, the sign of phi, NaN beyond the curve

Every moment carries its section basis. A moment on an assumed section is not a measured moment.
Gate, a curvature of phi_cr must return M_cr within 1% (Section.gate).
"""
import numpy as np


class Paths:
    """Segment rows per cable and version, the linear map of a sensor length to the plan, first segment in seq order wins."""

    def __init__(self, seg_rows, lifted=()):
        self.rows = {}
        for r in seg_rows:
            if r["source"] == "workbook" and r["cable"] not in lifted:
                continue
            self.rows.setdefault((r["cable"], r["version"]), []).append(r)
        for k in self.rows:
            self.rows[k].sort(key=lambda r: int(r["seq"]))

    def place(self, cable, version, s, key):
        """key X, Y or Z, the site coordinate of each sensor length."""
        s = np.asarray(s, dtype=float)
        out = np.full(s.shape, np.nan)
        k0, k1 = (key + "0_site_m", key + "1_site_m") if key in "XY" else ("Z0_m", "Z1_m")
        for r in self.rows.get((cable, version), []):
            s0, s1 = float(r["s0_m"]), float(r["s1_m"])
            m = (s >= s0) & (s <= s1) & np.isnan(out)
            if m.any():
                t = (s[m] - s0) / (s1 - s0) if s1 > s0 else 0.0
                out[m] = float(r[k0]) + (float(r[k1]) - float(r[k0])) * t
        return out


def interp_covered(p_top, e_top, p_at, max_gap=0.03):
    o = np.argsort(p_top)
    p, e = p_top[o], e_top[o]
    out = np.full(np.shape(p_at), np.nan)
    if p.size < 2:
        return out
    idx = np.searchsorted(p, p_at)
    ok = (idx > 0) & (idx < p.size)
    i1 = np.clip(idx, 1, p.size - 1)
    ok &= (p[i1] - p[i1 - 1]) <= max_gap
    w = np.where(ok, (p_at - p[i1 - 1]) / np.maximum(p[i1] - p[i1 - 1], 1e-12), 0.0)
    out[ok] = (e[i1 - 1] + (e[i1] - e[i1 - 1]) * w)[ok]
    return out


def pair_curvature(bottom, top, b_range, t_range, run, paths, version, sep_m, b_cable, t_cable, decimate=4, max_gap=0.03):
    """bottom and top, dict(x, clean, raw) of the whole record. b_range and t_range, (s0, s1) of the two legs.
    Returns dict(s, phi, phiRaw), s the bottom sensor length, or None when nothing is covered."""
    key = "Y" if run == "along row" else "X"
    mb = (bottom["x"] >= b_range[0]) & (bottom["x"] < b_range[1]) & np.isfinite(bottom["clean"])
    ib = np.flatnonzero(mb)[::decimate]
    mt = (top["x"] >= t_range[0]) & (top["x"] < t_range[1]) & np.isfinite(top["clean"])
    mtr = (top["x"] >= t_range[0]) & (top["x"] < t_range[1]) & np.isfinite(top["raw"])
    if ib.size == 0 or not mt.any():
        return None
    pb = paths.place(b_cable, version, bottom["x"][ib], key)
    pt = paths.place(t_cable, version, top["x"][mt], key)
    ptr = paths.place(t_cable, version, top["x"][mtr], key)
    et = np.full(ib.size, np.nan)
    etr = np.full(ib.size, np.nan)
    okp = np.isfinite(pb)
    okt, oktr = np.isfinite(pt), np.isfinite(ptr)
    et[okp] = interp_covered(pt[okt], top["clean"][mt][okt], pb[okp], max_gap)
    etr[okp] = interp_covered(ptr[oktr], top["raw"][mtr][oktr], pb[okp], max_gap)
    keep = np.isfinite(et)
    if not keep.any():
        return None
    return dict(s=bottom["x"][ib][keep], plan=pb[keep], phi=(bottom["clean"][ib][keep] - et[keep]) / sep_m,
                phiRaw=(bottom["raw"][ib][keep] - etr[keep]) / sep_m)


class Section:
    """Moment-curvature cases, {case_id: (phi per m, M)}, phi rising along each curve."""

    def __init__(self, cases, cracking=None):
        self.curves = {}
        for k, (phi, M) in cases.items():
            phi, M = np.asarray(phi, float), np.asarray(M, float)
            if phi[0] > 0:
                phi, M = np.concatenate([[0.0], phi]), np.concatenate([[0.0], M])
            if np.any(np.diff(phi) <= 0):
                raise ValueError("curvature does not rise along the curve of %s" % k)
            self.curves[k] = (phi, M)
        self.cracking = cracking or {}          # {case_id: (phi_cr per m, M_cr)}

    def moment(self, phi_micro, pos_case, neg_case):
        phi = np.asarray(phi_micro, dtype=float) * 1e-6
        out = np.full(phi.shape, np.nan)
        for sign, case in ((1, pos_case), (-1, neg_case)):
            m = np.isfinite(phi) & ((phi >= 0) if sign > 0 else (phi < 0))
            cp, cm = self.curves[case]
            a = np.abs(phi[m])
            val = np.full(a.shape, np.nan)
            inside = a <= cp[-1]
            val[inside] = np.interp(a[inside], cp, cm)
            out[m] = sign * val
        return out

    def gate(self, tol=0.01):
        """A curvature of phi_cr returns M_cr within tol for every case with a cracking point. Raises on failure."""
        res = {}
        for case, (phi_cr, m_cr) in self.cracking.items():
            got = float(self.moment([phi_cr * 1e6], case, case)[0])
            err = abs(got - m_cr) / abs(m_cr)
            res[case] = err
            if err > tol:
                raise AssertionError("moment at phi_cr of %s is %.4f against M_cr %.4f" % (case, got, m_cr))
        return res
