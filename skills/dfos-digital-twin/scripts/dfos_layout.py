"""Plan positions, leg pairs, peak matching and the ADJUSTED position version.

Generalized from a field slab project (2026-09-17). A bottom leg and a top leg on one grid line are a PAIR. Under a
point load the bottom peaks in tension and the top in compression over the same plan position. When the two peaks sit at
different plan positions in the design layout, the top leg is shifted along its line until they coincide. The shift is a
property of the installed fiber, so it is fitted per TOP LEG over every record that crosses it, and it drifts along a
long leg, so it is PIECEWISE between plate positions when they disagree (F7_2 row F read +85.6 mm at 2.3 m and -32.7 mm
at 14.3 m). Design and as-built stay unchanged, adjusted is one more version.

A shift fitted on a record and then used to read that record is circular. Say so wherever the adjusted version is quoted.

Use
    rows = dc.read_rows("segment_coordinates.csv"); legs = dc.legs_from_rows(rows)
    pairs = pair_legs([l for ls in legs.values() for l in ls], rows)
    sc = score_record(pb, b, pt, t, p0)                 # one record at one plate
    fit = fit_top_leg([dict(p0=p0, sc=sc), ...])        # knots, status
    rows_adj = adjusted_segments(rows, legs, {top_key: fit["knots"]})
"""
import numpy as np

AXIS = {"along row": "Y", "along column": "X"}


def leg_plan(leg, seg_rows, version="design"):
    """The design rows of a leg and its plan axis. None for a diagonal or a leg that is not straight."""
    axis = AXIS.get(leg["run"])
    if axis is None:
        return None
    other = "X" if axis == "Y" else "Y"
    rows = sorted((r for r in seg_rows if r["version"] == version and r["cable"] == leg["cable"] and int(r["seq"]) in leg["seqs"]),
                  key=lambda r: int(r["seq"]))
    const = [float(r[other + "0_site_m"]) for r in rows] + [float(r[other + "1_site_m"]) for r in rows]
    if not rows or max(const) - min(const) > 0.01:
        return None
    knots = [(float(r["s0_m"]), float(r[axis + "0_site_m"]), float(r["s1_m"]), float(r[axis + "1_site_m"])) for r in rows]
    return dict(axis=axis, site=sum(const) / len(const), knots=knots, plan0=knots[0][1], plan1=knots[-1][3])


def plan_of(knots, s):
    out = np.full(np.shape(s), np.nan)
    for s0, p0, s1, p1 in knots:
        m = (s >= s0) & (s <= s1) & np.isnan(out)
        out[m] = p0 + (p1 - p0) * (s[m] - s0) / (s1 - s0)
    return out


def pair_legs(legs, seg_rows, min_overlap=0.5, top_z=0.01):
    """Bottom (Z below top_z) and top legs on one line within 0.01 m whose plan ranges overlap by min_overlap."""
    groups = {}
    for leg in legs:
        p = leg_plan(leg, seg_rows)
        if p is None:
            continue
        leg = dict(leg, plan=p)
        groups.setdefault((leg.get("slab", ""), leg["run"], round(p["site"], 2)), []).append(leg)
    pairs = []
    for (slab, run, site), members in sorted(groups.items()):
        for b in (l for l in members if l["z0_m"] < top_z):
            for t in (l for l in members if l["z0_m"] >= top_z):
                blo, bhi = sorted((b["plan"]["plan0"], b["plan"]["plan1"]))
                tlo, thi = sorted((t["plan"]["plan0"], t["plan"]["plan1"]))
                overlap = min(bhi, thi) - max(blo, tlo)
                if overlap >= min_overlap:
                    pairs.append(dict(pair_id="%s %s %.2f, %s %s to %s / %s %s to %s" % (slab, run, site, b["cable"], b["from_label"],
                                                                                        b["to_label"], t["cable"], t["from_label"], t["to_label"]),
                                      slab=slab, run=run, line_site_m=site, bottom=b, top=t, overlap_m=overlap,
                                      top_key="%s %s to %s" % (t["cable"], t["from_label"], t["to_label"])))
    return pairs


def _covered(p, lo, hi, gap=0.03):
    if p.size < 2 or p[0] > lo or p[-1] < hi:
        return False
    inside = p[(p >= lo - gap) & (p <= hi + gap)]
    return inside.size > 1 and np.max(np.diff(inside)) <= gap


def score_record(pb, b, pt, t, p0, half=0.30, max_shift=0.30, step=0.0026, b_prom=10.0, t_prom=5.0):
    """Pearson r of the bottom strain against the NEGATED top strain moved by d, for d in +-max_shift, near a plate at p0.
    pb, b and pt, t are plan positions (sorted) and CLEAN strain of the bottom and top leg. None when not covered."""
    grid = p0 + np.arange(-half, half + step / 2, step)
    shifts = np.arange(-max_shift, max_shift + step / 2, step)
    if not _covered(pb, grid[0], grid[-1]) or not _covered(pt, grid[0] - max_shift, grid[-1] + max_shift):
        return None
    bg = np.interp(grid, pb, b)
    r = np.array([np.corrcoef(bg, -np.interp(grid - d, pt, t))[0, 1] for d in shifts])
    wide = (pt >= grid[0] - max_shift) & (pt <= grid[-1] + max_shift)
    bp, tp = float(bg.max() - np.median(b)), float(np.median(t) - t[wide].min())
    i = int(np.nanargmax(r))
    return dict(r=r, shifts=shifts, best=float(shifts[i]), r_best=float(r[i]), r_zero=float(r[np.argmin(np.abs(shifts))]),
                b_prom=bp, t_prom=tp, clear=bp >= b_prom and tp >= t_prom, step=step)


def refine(shifts, r, step):
    i = int(np.nanargmax(r))
    if 0 < i < len(r) - 1:
        y0, y1, y2 = r[i - 1], r[i], r[i + 1]
        den = y0 - 2 * y1 + y2
        if den < 0:
            off = 0.5 * (y0 - y2) / den
            return float(shifts[i] + off * step), float(y1 - 0.25 * (y0 - y2) * off), i
    return float(shifts[i]), float(r[i]), i


def fit_top_leg(records, r_min=0.5, spread=0.026, gradient=0.02, pos_bin=0.05):
    """records, [dict(p0, sc)] of one top leg. Knots per plate position, ONE SHIFT when they agree within `spread`,
    PIECEWISE otherwise. status matched, needs a second look, no clear peak or not matched."""
    clear = [rc for rc in records if rc["sc"] and rc["sc"]["clear"]]
    if not records:
        return dict(status="not matched", shape="one shift", knots=[], shift=0.0, note="no record crosses this top leg")
    if not clear:
        return dict(status="no clear peak", shape="one shift", knots=[], shift=0.0, note="no record has a clear peak")
    shifts = clear[0]["sc"]["shifts"]
    step = clear[0]["sc"]["step"]
    groups, knots, within = {}, [], []
    for rc in clear:
        groups.setdefault(round(rc["p0"] / pos_bin) * pos_bin, []).append(rc)
    for pos in sorted(groups):
        g = groups[pos]
        d, rk, i = refine(shifts, np.nanmean(np.vstack([rc["sc"]["r"] for rc in g]), axis=0), step)
        singles = [rc["sc"]["best"] for rc in g if rc["sc"]["r_best"] >= r_min]
        if len(singles) > 1:
            within.append(max(singles) - min(singles))
        if rk >= r_min and 2 < i < len(shifts) - 3:
            knots.append((float(np.mean([rc["p0"] for rc in g])), d, rk, len(g)))
    if not knots:
        return dict(status="no clear peak", shape="one shift", knots=[], shift=0.0, note="no plate position forms a knot")
    ks = [k[1] for k in knots]
    if len(knots) > 1 and max(ks) - min(ks) > spread:
        shape, shift = "piecewise", float(np.median(ks))
    else:
        d_all, r_all, i_all = refine(shifts, np.nanmean(np.vstack([rc["sc"]["r"] for rc in clear]), axis=0), step)
        shape = "one shift"
        shift = d_all if (r_all >= r_min and 2 < i_all < len(shifts) - 3) else float(np.mean(ks))
        knots = [(float(np.mean([k[0] for k in knots])), shift, r_all, sum(k[3] for k in knots))]
    reasons = []
    if within and max(within) > spread:
        reasons.append("single records at one position spread by %.0f mm" % (1000 * max(within)))
    steep = [(a, b) for a, b in zip(knots, knots[1:]) if abs(b[1] - a[1]) > gradient * max(abs(b[0] - a[0]), 1e-6)]
    if steep:
        reasons.append("adjacent knots differ by more than %.0f%% of their distance" % (100 * gradient))
    return dict(status="needs a second look" if reasons else "matched", shape=shape, knots=knots, shift=shift,
                note="; ".join(reasons))


def _interp(p, P, S):
    return float(np.interp(p, P, S))


def adjusted_segments(seg_rows, legs, fits, version_in="design", version_out="adjusted"):
    """New segment rows of version_out. fits maps a top key 'cable from to' to knots [(plan position, shift m, ...)].
    Every node of a fitted top leg moves along the leg axis by the shift at its plan position (constant beyond the end
    knots), a node that ends two fitted legs takes both, and a knot inside a segment splits it into two rows."""
    base = [r for r in seg_rows if r["version"] == version_in]
    by_leg = {"%s %s to %s" % (l["cable"], l["from_label"], l["to_label"]): l for ls in legs.values() for l in ls}
    node_xy = {}
    for r in base:
        node_xy[(r["cable"], r["from_label"])] = (float(r["X0_site_m"]), float(r["Y0_site_m"]))
        node_xy[(r["cable"], r["to_label"])] = (float(r["X1_site_m"]), float(r["Y1_site_m"]))
    disp, splits = {}, {}
    for key, knots in fits.items():
        leg = by_leg.get(key)
        if leg is None or not knots:
            continue
        axis = AXIS[leg["run"]]
        K = sorted((k[0], k[1]) for k in knots)
        P, S = [k[0] for k in K], [k[1] for k in K]
        rows = [r for r in base if r["cable"] == leg["cable"] and int(r["seq"]) in leg["seqs"]]
        seen = set()
        for r in rows:
            for lab in (r["from_label"], r["to_label"]):
                if lab in seen:
                    continue
                seen.add(lab)
                x, y = node_xy[(leg["cable"], lab)]
                d = disp.setdefault((leg["cable"], lab), [0.0, 0.0])
                d[1 if axis == "Y" else 0] += _interp(y if axis == "Y" else x, P, S)
        if len(K) > 1:
            for pk, sk in K:
                for r in rows:
                    p0, p1 = float(r[axis + "0_site_m"]), float(r[axis + "1_site_m"])
                    if min(p0, p1) + 1e-4 < pk < max(p0, p1) - 1e-4:
                        splits.setdefault(id(r), []).append((pk, sk, axis))
                        break
    out = []
    for cable in sorted({r["cable"] for r in base}):
        seq = 0
        for r in sorted((r for r in base if r["cable"] == cable), key=lambda r: int(r["seq"])):
            a = (float(r["X0_site_m"]), float(r["Y0_site_m"]), float(r["Z0_m"]), float(r["s0_m"]))
            b = (float(r["X1_site_m"]), float(r["Y1_site_m"]), float(r["Z1_m"]), float(r["s1_m"]))
            da, db = disp.get((cable, r["from_label"]), [0.0, 0.0]), disp.get((cable, r["to_label"]), [0.0, 0.0])
            chain = [(r["from_label"], a[0] + da[0], a[1] + da[1], a[2], a[3])]
            # knots go in order ALONG THE FIBER, a leg can run toward smaller plan positions (found by selftest.py)
            ordered = sorted(splits.get(id(r), []), key=lambda k: (k[0] - ((a[1], b[1]) if k[2] == "Y" else (a[0], b[0]))[0])
                             / (((a[1], b[1]) if k[2] == "Y" else (a[0], b[0]))[1] - ((a[1], b[1]) if k[2] == "Y" else (a[0], b[0]))[0]))
            for pk, sk, axis in ordered:
                p0, p1 = (a[1], b[1]) if axis == "Y" else (a[0], b[0])
                t = (pk - p0) / (p1 - p0)
                x, y, z, s = (a[i] + (b[i] - a[i]) * t for i in range(4))
                chain.append(("knot %.3f" % pk, x + (sk if axis == "X" else 0.0), y + (sk if axis == "Y" else 0.0), z, s))
            chain.append((r["to_label"], b[0] + db[0], b[1] + db[1], b[2], b[3]))
            for (la, xa, ya, za, sa), (lb, xb, yb, zb, sb) in zip(chain, chain[1:]):
                seq += 1
                out.append(dict(r, version=version_out, seq=seq, from_label=la, to_label=lb, s0_m="%.4f" % sa, s1_m="%.4f" % sb,
                                X0_site_m="%.4f" % xa, Y0_site_m="%.4f" % ya, Z0_m="%.4f" % za,
                                X1_site_m="%.4f" % xb, Y1_site_m="%.4f" % yb, Z1_m="%.4f" % zb))
    return out
