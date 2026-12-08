"""One cleaning function for every DFOS record, raw in, clean out.

Generalized from a field slab project (2026-09-17), where it cleaned 179 point load files and 162 no-load bursts.
Call it from every builder, page export and figure. Never write the cleaning a second time.

FOR ONE PROFILE (one scan, one time step or one burst median of one cable)
    1  LEGS. Straight legs from the segment table, consecutive non-turn segments with the same run, the same sensor
       heights and contiguous sensor length. A reading off every leg (turn, lead, unplaced stretch) gets no clean value.
       A cable with no legs is UNPLACED and is cleaned as one span.
    2  PIECES. A run of dropped readings longer than N splits a leg, no clean value is written across it. Dropped
       readings at a span end are trimmed (one good side only). A piece shorter than min_piece_m gets no clean value.
    3  SPIKES, two rules, chosen by spike_rule.
       "port_v1" (default, the field project c100_v1 records), on every reading with the flagged ones interpolated, central
       gradient (np.gradient) over grad_limit at the readings on BOTH sides, or more than local_tol from a
       local_window median that INCLUDES the reading (scipy median_filter). Up to max_iter passes.
       "active4", NOVO Fiber_Coor_Active4.m section 4.2 line for line (checked against MATLAB R2024b, fixture
       active4_reference.json). On the GOOD readings only, one sided gradient between neighboring good readings over
       grad_limit on both sides (an end reading on its one side), or more than local_tol from the median of up to
       local_window - 1 good neighbors EXCLUDING the reading. Flagged readings leave the good set, until no new flag.
       Dropped readings start outside the good set. Final replacement linear with extrapolation, as interp1 'extrap'.
    4  GAP REFILL. After the spike loop, every dropped and every replaced reading is refilled from the final good
       readings only. Filling first and never refilling leaves a false dip where a spike sits inside a gap.
    5  LOW PASS. Butterworth, second order sections, forward then backward, odd padding 3 x order, keeping waves longer
       than cutoff_m, on each piece, along the SENSOR LENGTH (never time).
    6  FLAGS per reading (bit mask) and a LOG per piece and per long gap.
    Optional protect, within protect_half_m of given sensor lengths (plate crossings) the median test is off.

SEGMENT TABLE (CSV or list of dicts), one row per segment per position version
    version, cable, source, seq, from_label, to_label, s0_m, s1_m, X0_site_m, Y0_site_m, Z0_m, X1_site_m, Y1_site_m,
    Z1_m, run (along row | along column | diagonal | turn), suspect ('' | turn | mislabel | stretch)

Use
    import dfos_clean as dc
    legs = dc.load_legs("segment_coordinates.csv")            # {cable: [leg, ...]}
    out = dc.clean_profile(s, raw, legs=legs.get(cable), st=dc.C100_V1, cable=cable)
    out["clean"], out["despiked"], out["flags"], out["pieces"], out["settings"]
Self test of the whole skill pipeline:  python selftest.py
"""
import csv
import io
import statistics
from dataclasses import asdict, dataclass, replace  # noqa: F401  (replace re-exported for callers)

import numpy as np
from scipy import signal
from scipy.ndimage import median_filter

FLAG_FILLED = 1        # the reading was dropped, its value is drawn from the good readings beside it
FLAG_REPLACED = 2      # a finite reading the spike rule replaced
FLAG_EDGE = 4          # within edge_m of a piece end, where the filter sees its padding
FLAG_NO_CLEAN = 8      # no clean value, off every leg, in a gap longer than N, or on a piece too short
FLAG_UNPLACED = 16     # the cable has no legs and was cleaned as one span
FLAG_NAMES = {FLAG_FILLED: "filled", FLAG_REPLACED: "replaced", FLAG_EDGE: "edge", FLAG_NO_CLEAN: "no clean value",
              FLAG_UNPLACED: "unplaced"}


@dataclass(frozen=True)
class Settings:
    version: str = "c100_v1"
    cutoff_m: float = 0.100         # keep waves longer than this
    order: int = 8
    grad_limit: float = 5000.0      # microstrain per m, on both sides
    local_window: int = 21          # readings in the median
    local_tol: float = 25.0         # microstrain from the median
    max_iter: int = 10
    gap_refill: bool = True
    gap_limit_n: int | None = 19    # None never splits
    min_piece_m: float = 0.6        # twice the filter reach at 100 mm
    edge_m: float = 0.3             # the 100 mm filter response falls under 1% beyond 0.286 m
    trim_end_gaps: bool = True
    protect_half_m: float = 0.0     # 0 is off
    spike_rule: str = "port_v1"     # "port_v1" or "active4", see step 3 above


C100_V1 = Settings()
# The NOVO MATLAB spike rule line for line, then the gap refill and the low pass of c100_v1.
C100_A4 = Settings(version="c100a4_v1", spike_rule="active4")
C100P_V1 = Settings(version="c100p_v1", protect_half_m=0.15)
# The NOVO rule as it was coded before the refill fix, one span, no split. Only to reproduce old results.
LEGACY_NOVO = Settings(version="legacy_novo_clean", gap_refill=False, gap_limit_n=None, min_piece_m=0.0, trim_end_gaps=False)


def settings_record(st, rulings=None):
    """The settings a clean record is stamped with. rulings maps a setting to who ruled it, default 'not ruled'."""
    values = asdict(st)
    return dict(version=st.version, function="dfos_clean.py (dfos-digital-twin skill)", values=values,
                rulings={k: (rulings or {}).get(k, "not ruled") for k in values if k != "version"})


# ------------------------------------------------------------------ legs
def read_rows(path):
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def load_legs(path, version="design", sources=("odisi", "guess")):
    return legs_from_rows(read_rows(path), version=version, sources=sources)


def legs_from_rows(rows, version="design", sources=("odisi", "guess")):
    """Straight legs per cable. Refused when another position version disagrees on s0 or s1 of a segment."""
    rows = [r for r in rows if r["source"] in sources]
    mine = [r for r in rows if r["version"] == version]
    others = {}
    for r in rows:
        if r["version"] != version:
            others.setdefault((r["version"], r["cable"], str(r["seq"])), (str(r["s0_m"]), str(r["s1_m"])))
    for (v, cab, seq), s01 in others.items():
        mate = next((r for r in mine if r["cable"] == cab and str(r["seq"]) == seq), None)
        if mate is not None and (str(mate["s0_m"]), str(mate["s1_m"])) != s01 and v in ("design", "asbuilt"):
            raise ValueError("versions %s and %s disagree on s0 or s1 at %s seq %s" % (version, v, cab, seq))
    legs = {}
    for cable in sorted({r["cable"] for r in mine}):
        out, cur = [], None
        for r in sorted((r for r in mine if r["cable"] == cable), key=lambda r: int(r["seq"])):
            if r["run"] == "turn" or r.get("suspect", "") in ("turn", "mislabel"):
                cur = None
                continue
            key = (r["run"], str(r["Z0_m"]), str(r["Z1_m"]))
            s0, s1 = float(r["s0_m"]), float(r["s1_m"])
            if cur and cur["key"] == key and abs(cur["s1"] - s0) < 1e-6:
                cur["s1"], cur["to_label"] = s1, r["to_label"]
                cur["seqs"].append(int(r["seq"]))
            else:
                cur = dict(cable=cable, key=key, run=r["run"], z0_m=float(r["Z0_m"]), z1_m=float(r["Z1_m"]), s0=s0, s1=s1,
                           from_label=r["from_label"], to_label=r["to_label"], seqs=[int(r["seq"])], slab=r.get("slab", ""))
                out.append(cur)
        for i, leg in enumerate(out):
            leg["leg"] = i + 1
            del leg["key"]
        legs[cable] = out
    return legs


def leg_summary(legs):
    lens = [l["s1"] - l["s0"] for ls in legs.values() for l in ls]
    return dict(legs=len(lens), cables=len(legs), median_m=round(statistics.median(lens), 2) if lens else None,
                longest_m=round(max(lens), 2) if lens else None, under_0p5_m=sum(x < 0.5 for x in lens))


# ------------------------------------------------------------------ filter
def lowpass(v, dx, cutoff_m, order=8):
    wn = (1.0 / cutoff_m) / (0.5 / dx)
    if not 0.0 < wn < 1.0:
        raise ValueError("cutoff %.4f m at a pitch of %.4f m gives wn = %.4f, outside (0, 1)" % (cutoff_m, dx, wn))
    sos = signal.butter(order, wn, "low", output="sos")
    return signal.sosfiltfilt(sos, v, padtype="odd", padlen=3 * order)


# ------------------------------------------------------------------ spikes and gaps
def runs(mask):
    m = np.concatenate(([False], np.asarray(mask, dtype=bool), [False]))
    d = np.flatnonzero(np.diff(m.astype(np.int8)))
    return list(zip(d[0::2].tolist(), d[1::2].tolist()))


def interp_extrap(xq, x, y):
    """Linear interpolation with linear extrapolation beyond both ends, as MATLAB interp1(..., 'linear', 'extrap')."""
    xq, x, y = np.asarray(xq, dtype=float), np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    out = np.interp(xq, x, y)
    lo, hi = xq < x[0], xq > x[-1]
    if lo.any():
        out[lo] = y[0] + (xq[lo] - x[0]) * (y[1] - y[0]) / (x[1] - x[0])
    if hi.any():
        out[hi] = y[-1] + (xq[hi] - x[-1]) * (y[-1] - y[-2]) / (x[-1] - x[-2])
    return out


def active4_outliers(pos, strain, grad_limit=5000.0, local_window=21, local_tol=25.0, max_iter=10, start=None,
                     protect=None):
    """Outlier mask of Fiber_Coor_Active4.m section 4.2, line for line. Returns (mask, iterations run).

    start marks readings outside the good set from the first pass (dropped). protect switches the median test off.
    """
    pos, strain = np.asarray(pos, dtype=float), np.asarray(strain, dtype=float)
    n = strain.size
    outlier = np.zeros(n, dtype=bool) if start is None else np.asarray(start, dtype=bool).copy()
    prot = np.zeros(n, dtype=bool) if protect is None else np.asarray(protect, dtype=bool)
    half = local_window // 2
    it = 0
    for it in range(1, max_iter + 1):
        good_idx = np.flatnonzero(~outlier)
        ng = good_idx.size
        if ng < local_window:
            break
        pg, sg = pos[good_idx], strain[good_idx]
        dpos = np.diff(pg)
        dpos[dpos < 1e-10] = 1e-10
        grad = np.abs(np.diff(sg) / dpos)
        gflag = np.zeros(ng, dtype=bool)
        gflag[1:-1] = (grad[:-1] > grad_limit) & (grad[1:] > grad_limit)
        gflag[0] |= grad[0] > grad_limit
        gflag[-1] |= grad[-1] > grad_limit
        med = np.full(ng, np.nan)
        if ng >= local_window:          # interior, the full window less the reading itself
            win = np.lib.stride_tricks.sliding_window_view(sg, local_window)
            med[half:ng - half] = np.median(np.delete(win, half, axis=1), axis=1)
        for k in list(range(0, min(half, ng))) + list(range(max(half, ng - half), ng)):
            idx = np.r_[max(0, k - half):k, k + 1:min(ng - 1, k + half) + 1]
            if idx.size >= 3:
                med[k] = np.median(sg[idx])
        lflag = np.isfinite(med) & (np.abs(sg - np.where(np.isfinite(med), med, 0.0)) > local_tol) & ~prot[good_idx]
        new = np.zeros(n, dtype=bool)
        new[good_idx[gflag | lflag]] = True
        if not (new & ~outlier).any():
            break
        outlier |= new
    return outlier, it


def _remove_spikes_active4(s, raw, dropped, st, prot):
    out, _ = active4_outliers(s, raw, st.grad_limit, st.local_window, st.local_tol, st.max_iter, start=dropped,
                              protect=prot)
    replaced = out & ~dropped
    good = np.flatnonzero(~out)
    if good.size < 2:
        return None, dropped, replaced, int(replaced.sum())
    w = raw.copy()
    w[out] = interp_extrap(np.asarray(s, dtype=float)[out], np.asarray(s, dtype=float)[good], raw[good])
    return w, dropped, replaced, int(replaced.sum())


def remove_spikes(s, v, st=C100_V1, protect=None):
    """Spike loop then gap refill on one piece. Returns values (None if too few readings), dropped, replaced, events."""
    raw = np.asarray(v, dtype=float)
    prot = np.zeros(raw.size, dtype=bool) if protect is None else np.asarray(protect, dtype=bool)
    dropped = ~np.isfinite(raw)
    ok = np.flatnonzero(~dropped)
    if ok.size < st.local_window:
        return None, dropped, np.zeros(raw.size, dtype=bool), 0
    if st.spike_rule == "active4":
        return _remove_spikes_active4(s, raw, dropped, st, prot)
    if st.spike_rule != "port_v1":
        raise ValueError("spike_rule %r is not port_v1 or active4" % st.spike_rule)
    idx = np.arange(raw.size)
    w = np.interp(idx, ok, raw[ok])
    hit = np.zeros(raw.size, dtype=bool)
    events = 0
    for _ in range(st.max_iter):
        g = np.gradient(w, s)
        both = np.zeros(w.size, dtype=bool)
        both[1:-1] = (np.abs(g[:-2]) > st.grad_limit) & (np.abs(g[2:]) > st.grad_limit)
        med = median_filter(w, size=st.local_window, mode="nearest")
        bad = both | ((np.abs(w - med) > st.local_tol) & ~prot)
        n = int(bad.sum())
        if n == 0:
            break
        events += n
        good = np.flatnonzero(~bad)
        if good.size < 2:
            break
        w[bad] = np.interp(np.flatnonzero(bad), good, w[good])
        hit |= bad
    replaced = hit & ~dropped
    if st.gap_refill:
        fix = dropped | replaced
        good = np.flatnonzero(~fix)
        if good.size < 2:
            return None, dropped, replaced, events
        w = raw.copy()
        w[fix] = np.interp(np.flatnonzero(fix), good, raw[good])
    return w, dropped, replaced, events


def _pieces(dropped, st):
    n = dropped.size
    lo, hi = 0, n
    if st.trim_end_gaps:
        ok = np.flatnonzero(~dropped)
        if ok.size == 0:
            return [], []
        lo, hi = int(ok[0]), int(ok[-1]) + 1
    long_gaps = []
    if st.gap_limit_n is not None:
        long_gaps = [(a, b) for a, b in runs(dropped) if b - a > st.gap_limit_n and a >= lo and b <= hi]
    pieces, start = [], lo
    for a, b in long_gaps:
        if a > start:
            pieces.append((start, a))
        start = b
    if hi > start:
        pieces.append((start, hi))
    return pieces, long_gaps


def clean_span(s, v, st=C100_V1, label=None, protect=None):
    s = np.asarray(s, dtype=float)
    raw = np.asarray(v, dtype=float)
    clean = np.full(raw.size, np.nan)
    despiked = np.full(raw.size, np.nan)
    flags = np.zeros(raw.size, dtype=np.uint8)
    label = dict(label or {})
    dropped_all = ~np.isfinite(raw)
    pieces, long_gaps = _pieces(dropped_all, st)
    covered = np.zeros(raw.size, dtype=bool)
    log = [dict(label, kind="gap longer than N", s0=float(s[a]), s1=float(s[b - 1]), readings=b - a) for a, b in long_gaps]
    for k, (a, b) in enumerate(pieces):
        covered[a:b] = True
        ss, vv = s[a:b], raw[a:b]
        entry = dict(label, kind="piece", piece=k + 1, s0=float(ss[0]), s1=float(ss[-1]), readings=int(b - a),
                     dropped=int(dropped_all[a:b].sum()), split_gaps=len(long_gaps))
        length = float(ss[-1] - ss[0])
        if length < st.min_piece_m or b - a <= 3 * st.order:
            flags[a:b] |= FLAG_NO_CLEAN
            entry.update(status="no clean value, piece of %.3f m is shorter than %.3f m" % (length, st.min_piece_m))
            log.append(entry)
            continue
        w, dropped, replaced, events = remove_spikes(ss, vv, st, None if protect is None else protect[a:b])
        if w is None:
            flags[a:b] |= FLAG_NO_CLEAN
            entry.update(status="no clean value, too few good readings")
            log.append(entry)
            continue
        dx = float(np.median(np.diff(ss)))
        despiked[a:b] = w
        clean[a:b] = lowpass(w, dx, st.cutoff_m, st.order)
        edge = ((ss - ss[0]) < st.edge_m) | ((ss[-1] - ss) < st.edge_m)
        flags[a:b] |= (np.where(dropped, FLAG_FILLED, 0) | np.where(replaced, FLAG_REPLACED, 0)
                       | np.where(edge, FLAG_EDGE, 0)).astype(np.uint8)
        entry.update(status="clean", filled=int(dropped.sum()), replaced=int(replaced.sum()), spike_events=events,
                     edge=int(edge.sum()), pitch_m=dx)
        log.append(entry)
    flags[~covered] |= FLAG_NO_CLEAN
    return clean, despiked, flags, log


def clean_profile(s, v, legs=None, st=C100_V1, cable=None, crossings=None, rulings=None):
    """Clean one profile. legs = the straight legs of its cable, or None for an unplaced cable. Inputs never change."""
    s = np.asarray(s, dtype=float)
    raw = np.asarray(v, dtype=float)
    if s.shape != raw.shape or s.ndim != 1:
        raise ValueError("sensor length and strain must be 1-D arrays of one length")
    if s.size > 1 and not np.all(np.diff(s) > 0):
        raise ValueError("sensor length must rise from reading to reading")
    clean = np.full(raw.size, np.nan)
    despiked = np.full(raw.size, np.nan)
    flags = np.zeros(raw.size, dtype=np.uint8)
    pieces = []
    prot = np.zeros(raw.size, dtype=bool)
    if crossings is not None and st.protect_half_m > 0:
        for c0 in crossings:
            prot |= np.abs(s - c0) <= st.protect_half_m
    if not legs:
        clean, despiked, f, pieces = clean_span(s, raw, st, label=dict(cable=cable, leg=None, placed=False), protect=prot)
        flags = f | FLAG_UNPLACED
    else:
        span_hi = max(l["s1"] for l in legs)
        if s.size and span_hi > s[-1] + 0.5:
            raise ValueError("the legs of %s reach %.3f m but the record ends at %.3f m, check the cable in the header"
                             % (cable, span_hi, s[-1]))
        on_leg = np.zeros(raw.size, dtype=bool)
        for leg in legs:
            m = np.flatnonzero((s >= leg["s0"]) & (s < leg["s1"]))
            if m.size == 0:
                continue
            on_leg[m] = True
            lab = dict(cable=cable, leg=leg["leg"], from_label=leg["from_label"], to_label=leg["to_label"], run=leg["run"],
                       z_m=leg["z0_m"], placed=True)
            c, d, f, log = clean_span(s[m], raw[m], st, label=lab, protect=prot[m])
            clean[m], despiked[m], flags[m] = c, d, f
            pieces.extend(log)
        flags[~on_leg] |= FLAG_NO_CLEAN
    return dict(clean=clean, despiked=despiked, flags=flags, pieces=pieces, settings=settings_record(st, rulings),
                cable=cable, placed=bool(legs))


def flag_counts(flags):
    return {name: int(np.count_nonzero(np.asarray(flags) & bit)) for bit, name in FLAG_NAMES.items()}
