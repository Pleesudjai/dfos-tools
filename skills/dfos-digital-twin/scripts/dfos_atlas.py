"""A standalone HTML atlas of DFOS records, every record of every cable side by side, raw beside clean, what is missing.

Generalized from a field project no-load atlas (2026-09-17). One file, no server, no internet, the drawing code and
the binned data inside it. Use it when the author asks to SEE everything that exists, for example "plot what we have so I
see what we are missing". Show the records with their basis stated, never withhold a plot because a label is not allowed.

BINNING. bin_gages readings per bin (10 at a 2.6 mm pitch is 26 mm). Raw keeps the minimum, maximum and median of the bin,
so a one gage spike still shows in the band. Clean keeps the bin mean. Every chart scales on the CLEAN values, a raw spike
runs off the chart and stays readable on hover.

INPUT, a list of cables
    dict(cable, slab, sensor, route, legs=[dict(leg, a, b, s0, s1, face 'bottom'|'top', run)],
         series=[dict(rec, tare, k, age, leg, a, b, face, run, v)]   # optional leg medians against age
         records=[dict(id, test, notes, tare, tareGroup, status, sources=[dict(folder, file, status)],
                       x0, dx, n,                                     # the gage axis of the record
                       bursts=[dict(k, t0, ns, age, raw, clean)])])  # raw and clean, arrays of n readings
Optional coverage=[dict(cable, slab, campaignFiles, noload, cells=[dict(window, records, bursts, dates)], placed)],
windows=[labels], window_label, sheet_only=[dict(cable, route)], missing=[text], notes=[text], warning, age_label.

Use
    write_atlas("atlas.html", cables, title="No-load strain atlas", warning="Temperature not removed.")
"""
import base64
import io
import json
import os
import warnings
from datetime import datetime

import numpy as np

TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "atlas_page.html")


def _b64(a):
    return base64.b64encode(np.asarray(a, dtype="<f4").tobytes()).decode("ascii")


def _binned(v, n_bin, stat):
    v = np.asarray(v, dtype=float)
    n = v.size // n_bin * n_bin
    m = v[:n].reshape(-1, n_bin)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return {"min": np.nanmin, "max": np.nanmax, "median": np.nanmedian, "mean": np.nanmean}[stat](m, axis=1)


def write_atlas(out_path, cables, title, warning="", notes=(), missing=(), coverage=None, windows=None, window_label="",
                sheet_only=None, age_label="age, days", bin_gages=10, clean_label="clean"):
    """Write the atlas. Returns dict(cables, records, bursts, size_mb)."""
    data_cables = []
    for c in cables:
        recs = []
        for r in c["records"]:
            nb = r["n"] // bin_gages
            recs.append(dict({k: r.get(k, "") for k in ("id", "test", "notes", "tare", "tareGroup", "status")},
                             sources=r.get("sources", []), x0=r["x0"] + (bin_gages - 1) / 2.0 * r["dx"], dx=bin_gages * r["dx"], n=nb,
                             bursts=[dict(k=b["k"], t0=str(b["t0"])[:19], ns=b.get("ns", 1), age=float(b["age"]),
                                          rmin=_b64(_binned(b["raw"], bin_gages, "min")), rmax=_b64(_binned(b["raw"], bin_gages, "max")),
                                          rmed=_b64(_binned(b["raw"], bin_gages, "median")),
                                          clean=_b64(_binned(b["clean"], bin_gages, "mean"))) for b in r["bursts"]]))
        data_cables.append(dict(cable=c["cable"], slab=c.get("slab", ""), sensor=c.get("sensor", ""), route=c.get("route", ""),
                                placed=bool(c.get("legs")), legs=c.get("legs", []), series=c.get("series", []), records=recs))
    step = cables[0]["records"][0]["dx"] if cables and cables[0]["records"] else 0.0026
    data = dict(title=title, built=datetime.now().isoformat(timespec="seconds"), warning=warning, notes=list(notes),
                missing=list(missing), coverage=coverage, windows=windows or [], windowLabel=window_label,
                sheetOnly=sheet_only or [], ageLabel=age_label, binMm=round(bin_gages * step * 1000, 1), cleanLabel=clean_label,
                cables=data_cables)
    with io.open(TEMPLATE, encoding="utf-8") as fh:
        page = fh.read()
    html = page.replace("__TITLE__", title).replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    with io.open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    return dict(cables=len(data_cables), records=sum(len(c["records"]) for c in data_cables),
                bursts=sum(len(r["bursts"]) for c in data_cables for r in c["records"]), size_mb=round(len(html.encode()) / 1e6, 2))
