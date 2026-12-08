"""Reading ODiSI records and keeping raw and clean records apart.

Generalized from a field slab project (2026-09-17). Covers the ODiSI full TSV reader, the cable read from the
HEADER, one record per distinct file (MD5), tare groups by the hash of the tare ROW, bursts of scans, the per burst
binary format and the Windows long path form. Raw records are never changed, a builder hashes them before and after.

ODISI FULL TSV (LUNA ODiSI 6104 export)
    header lines "Key:<tab>Value" until a line starting with "----", then rows whose first cell is x-axis, Tare or a
    timestamp, three cells, then one value per gage. An empty cell is a dropped gage.

BURST FILE (little endian), raw median f32 n, clean median f32 n, scans f32 (n_scans x n), flags u8 n. Flags last, so
the three float blocks stay aligned for Float32Array views in a browser.
"""
import hashlib
import io
import os
import re
import warnings
from datetime import datetime

import numpy as np

HEADER_KEYS = {"Test Name": "test_name", "Notes": "notes", "Date": "header_date", "Measurement Rate per Channel": "rate",
               "Standoff Cable Length (m)": "standoff_m", "Channel": "channel", "Sensor Name": "sensor_name",
               "Length (m)": "length_m", "Tare Name": "tare_name", "Gage Pitch (mm)": "gage_pitch_mm",
               "Temperature Offset": "temperature_offset"}


def lp(path):
    """The Windows long path form. A Dropbox project path passes 260 characters quickly."""
    path = os.path.abspath(path)
    prefix = chr(92) * 2 + "?" + chr(92)
    if os.name == "nt" and not path.startswith(prefix):
        return prefix + path
    return path


def md5_of(path):
    h = hashlib.md5()
    with open(lp(path), "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_of(path):
    h = hashlib.sha256()
    with open(lp(path), "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _trim(parts):
    while parts and not parts[-1].strip():
        parts = parts[:-1]
    return parts


def read_odisi_tsv(path):
    """Header dict, x (m), tare row text md5, times (str), data (scans x gages, NaN for a dropped gage)."""
    hdr, x, tare_md5, times, rows = {}, None, "", [], []
    with io.open(lp(path), encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("----"):
                break
            key, _, val = line.rstrip("\r\n").partition(":")
            if key.strip() in HEADER_KEYS:
                hdr[HEADER_KEYS[key.strip()]] = val.strip()
        for line in fh:
            parts = line.rstrip("\r\n").split("\t")
            label = parts[0].strip()
            if label == "x-axis":
                x = np.array([float(v) for v in _trim(parts[3:])])
            elif label == "Tare":
                tare_md5 = hashlib.md5("|".join(_trim(parts[3:])).encode()).hexdigest()
            elif label:
                times.append(label)
                rows.append(parts[3:])
    if x is None:
        raise ValueError("no x-axis row in %s" % path)
    data = np.full((len(rows), x.size), np.nan)
    for i, p in enumerate(rows):
        vals = np.array([v if v.strip() else "nan" for v in p[:x.size]], dtype=float)
        data[i, :vals.size] = vals
    return hdr, x, tare_md5, times, data


def cable_from_header(sensor_name, length_m, aliases=None):
    """The cable of a record from its header. aliases maps a (regex on the sensor name, length range) to a cable id, for
    cables whose file names or codes collide, for example a 55 m sensor named like a 75 m one. Never use the file name."""
    for pattern, lo, hi, cable in (aliases or []):
        if re.search(pattern, sensor_name) and lo <= float(length_m) <= hi:
            return cable
    m = re.search(r"(F\d+_\d)", sensor_name)
    if not m:
        raise ValueError("no cable code in the sensor name %r, add an alias" % sensor_name)
    return m.group(1)


def when(stamp):
    return datetime.fromisoformat(stamp.strip())


def bursts_of(times, gap_s=60.0):
    """(start, stop) index pairs of scans closer than gap_s seconds. The ODiSI row step is not the header rate."""
    t = [when(s) for s in times]
    out, start = [], 0
    for i in range(1, len(t) + 1):
        if i == len(t) or (t[i] - t[i - 1]).total_seconds() > gap_s:
            out.append((start, i))
            start = i
    return out


def burst_median(scans):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return np.nanmedian(scans, axis=0)


def group_records(paths, reader=read_odisi_tsv):
    """One record per distinct MD5, sources kept, tare groups numbered by first appearance of the tare row hash."""
    records, tare_ids = {}, {}
    for p in paths:
        md5 = md5_of(p)
        if md5 in records:
            records[md5]["sources"].append(p)
            continue
        hdr, x, tare_md5, times, data = reader(p)
        tare_ids.setdefault(tare_md5, "T%d" % (len(tare_ids) + 1))
        records[md5] = dict(md5=md5, sources=[p], hdr=hdr, x=x, tare_md5=tare_md5, tare_group=tare_ids[tare_md5],
                            times=times, data=data, bursts=bursts_of(times))
    return list(records.values())


def write_burst(path, raw_median, clean, scans, flags):
    with open(lp(path), "wb") as fh:
        fh.write(np.asarray(raw_median, "<f4").tobytes())
        fh.write(np.asarray(clean, "<f4").tobytes())
        fh.write(np.asarray(scans, "<f4").tobytes())
        fh.write(np.asarray(flags, "u1").tobytes())


def read_burst(path, n, n_scans):
    buf = np.fromfile(lp(path), dtype=np.uint8)
    need = 8 * n + 4 * n * n_scans + n
    if buf.size != need:
        raise ValueError("burst file holds %d bytes, %d expected" % (buf.size, need))
    raw = np.frombuffer(buf[:4 * n].tobytes(), "<f4")
    clean = np.frombuffer(buf[4 * n:8 * n].tobytes(), "<f4")
    scans = np.frombuffer(buf[8 * n:8 * n + 4 * n * n_scans].tobytes(), "<f4").reshape(n_scans, n)
    flags = buf[8 * n + 4 * n * n_scans:]
    return raw, clean, scans, flags


def write_odisi_tsv(path, sensor_name, length_m, x, tare, times, data, tare_name="tare", extra=None):
    """A minimal ODiSI style full TSV, for tests and synthetic studies. NaN writes an empty cell."""
    lines = ["Test Name:\tsynthetic", "Sensor Name:\t%s" % sensor_name, "Length (m):\t%.3f" % length_m,
             "Tare Name:\t%s" % tare_name, "Gage Pitch (mm):\t2.6", "Temperature Offset:\t0.0"]
    for k, v in (extra or {}).items():
        lines.append("%s:\t%s" % (k, v))
    lines.append("----------------------------------------")
    fmt = lambda arr: "\t".join("" if not np.isfinite(v) else "%.1f" % v for v in arr)
    lines.append("x-axis\t\t\t" + "\t".join("%.4f" % v for v in x))
    lines.append("Tare\t\t\t" + fmt(tare))
    for t, row in zip(times, data):
        lines.append("%s\t\t\t%s" % (t, fmt(row)))
    with io.open(lp(path), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
