"""dfos_rulings.py - the AUTHOR RULINGS registry of a DFOS digital twin, as CSV source and DuckDB table (learned on a field
slab project, 2026-10).

Why. On one evening an agent rule (a 3l zone threshold) and an agent rule line were quoted as the author's rulings, and a
material change by a second session silently moved the author's committed zones. The cure is ONE registry of committed
values, read by every consumer, and a check that fails on drift before any rebuild, deck build or deploy.

The registry, two CSV files in the twin folder, loaded as tables by the twin builder (all VARCHAR, like every twin CSV):
    rulings.csv        one row per committed value or rule (RULINGS_FIELDS)
    <topic>_rulings.csv  a per item table when one ruling covers many items, e.g. zone_rulings.csv (slab, node, zone, ...)

Use in a project:
    import dfos_rulings as dr
    R = dr.load("03_Digital_Twin/rulings.csv")                  # dict ruling_id -> row, schema validated
    dr.value(R, "R-001")                                         # float value of a ruled number
    res = dr.Checker()
    res.equal("R-001 zone k", twin_k, dr.value(R, "R-001"), tol=5e-4)
    res.true("R-007 page 5 not public", 'id="p5"' not in html)
    sys.exit(res.report())                                       # prints PASS / FAIL lines, RULINGS GREEN or RED

Self test, py -3.13 dfos_rulings.py
"""
import csv, io, sys

RULINGS_FIELDS = ["ruling_id", "topic", "scope", "value", "unit", "value_text", "author_words", "date", "status",
                  "supersedes", "source", "consumers"]
STATUS = {"ruled", "proposed", "superseded"}


def load(path, author_words_field="author_words"):
    """Read and validate rulings.csv. A `ruled` row must carry the author words, an agent choice is `proposed`.
    An older registry with the column `fen_words` is read as `author_words`."""
    rows = list(csv.DictReader(io.open(path, encoding="utf-8-sig")))
    for r in rows:
        if "author_words" not in r and "fen_words" in r:
            r["author_words"] = r.pop("fen_words")
    if not rows:
        raise ValueError("empty rulings file " + path)
    missing = [f for f in RULINGS_FIELDS if f not in rows[0]]
    if missing:
        raise ValueError("rulings.csv lacks columns %s" % missing)
    out = {}
    for r in rows:
        if r["ruling_id"] in out:
            raise ValueError("duplicate ruling_id " + r["ruling_id"])
        if r["status"] not in STATUS:
            raise ValueError("%s status %r not in %s" % (r["ruling_id"], r["status"], sorted(STATUS)))
        if r["status"] == "ruled" and not r[author_words_field].strip():
            raise ValueError("%s is ruled without the author words, write it proposed" % r["ruling_id"])
        out[r["ruling_id"]] = r
    return out


def current(R):
    """Only the rows in force."""
    return {k: v for k, v in R.items() if v["status"] == "ruled"}


def value(R, rid):
    r = R[rid]
    if r["status"] != "ruled":
        raise ValueError("%s is %s, not in force" % (rid, r["status"]))
    return float(r["value"])


class Checker:
    """Collect PASS / FAIL lines, one per consumer of a ruling."""
    def __init__(self):
        self.res = []

    def true(self, name, ok, detail=""):
        self.res.append((bool(ok), name, detail))

    def equal(self, name, got, want, tol=0.0):
        ok = (abs(float(got) - float(want)) <= tol) if isinstance(want, (int, float)) else got == want
        self.res.append((ok, name, "%r vs ruled %r" % (got, want)))

    def report(self, out=sys.stdout):
        for ok, n, d in self.res:
            out.write(("PASS " if ok else "FAIL ") + n + ("" if ok else "  " + str(d)) + "\n")
        nf = sum(not ok for ok, _, _ in self.res)
        out.write("RULINGS %s, %d checks, %d drift\n" % ("GREEN" if not nf else "RED", len(self.res), nf))
        return 1 if nf else 0


if __name__ == "__main__":                                       # self test on a synthetic registry
    import os, tempfile
    d = tempfile.mkdtemp()
    p = os.path.join(d, "rulings.csv")
    with io.open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(RULINGS_FIELDS)
        w.writerow(["R-001", "subgrade_k", "zones and model", "0.0387", "N/mm3", "mean", "Go with 0.0387", "2026-10-20",
                    "ruled", "0.026", "decisions", "zone, model"])
        w.writerow(["R-002", "cutoff", "cleaning", "0.1", "m", "low pass", "", "2026-10-20", "proposed", "", "agent", "clean"])
    R = load(p)
    assert value(R, "R-001") == 0.0387 and list(current(R)) == ["R-001"]
    try:
        value(R, "R-002"); raise SystemExit("FAIL a proposed row was read as in force")
    except ValueError:
        pass
    with io.open(p, "a", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerow(["R-003", "x", "y", "1", "", "", "", "2026-10-20", "ruled", "", "", ""])
    try:
        load(p); raise SystemExit("FAIL a ruled row without author words passed")
    except ValueError:
        pass
    c = Checker(); c.equal("k", 0.0387, 0.0387, 1e-6); c.true("flag", True)
    assert c.report(io.StringIO()) == 0
    c.equal("k drift", 0.026, 0.0387, 1e-6)
    assert c.report(io.StringIO()) == 1
    print("dfos_rulings self test PASS")
