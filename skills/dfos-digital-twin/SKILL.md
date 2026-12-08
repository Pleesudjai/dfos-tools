---
name: dfos-digital-twin
description: Process and view DFOS (Luna ODiSI) fiber optic strain on an instrumented slab, raw records to a clean, placed digital twin. Tested scripts ingest ODiSI TSV (MD5 dedupe, tare groups, bursts, cable from header), clean raw beside clean (spike rules incl. the NOVO MATLAB Active4 rule checked in MATLAB, gap refill, Butterworth low pass along sensor length, flags, versions), place in design, as-built and adjusted positions, match top and bottom peaks by algorithm, compute curvature and moment from a section M-phi, check typed routes, write an HTML atlas of no-load records, and build a 3D viewer of every fiber walking through the slab with its strain in ONE command (dfos_viewer3d.py, opens from a double click). Also the three.js viewer recipe with clickable fibers and a strain heatmap (NOVO pattern). Use for DFOS, ODiSI, fiber optic strain, cleaning or filtering strain profiles, spike removal, low pass cutoff, shrinkage or no-load records, curvature or moment from fiber strain, top and bottom peak matching, as-built fiber positions, a DFOS digital twin, a 3D view of fiber strain on a slab or heatmap viewer, new Luna data, author rulings and a drift check of committed values, or a NOVO style or field slab project.
---

# DFOS digital twin, processing and viewer

Two halves. PROCESSING turns raw ODiSI records into clean, placed, versioned strain, curvature and moment (tested scripts
in `scripts/`, learned on a field slab project, 2026-09). The VIEWER recipe builds the interactive page (NOVO
Industrial Floor, https://github.com/Pleesudjai/NOVO-industrial-floor). The `dfos-cleaning-analyst` agent runs the
processing half end to end.

## First command, every session that touches the scripts

```bash
py -3.13 <skill>/scripts/selftest.py        # 37 checks on a synthetic slab, exit 0 when all pass
```

It plants every answer (a spike inside a gap, top fiber +40 and -20 mm off its line, a turn at 10.1 m, the MATLAB
Active4 answer) and must recover them. Needs numpy, scipy, node optional. If a check fails, stop and fix before using
the scripts on project data.

## Processing pipeline

| Step | Script | Read first |
|---|---|---|
| Ingest ODiSI TSV, MD5 dedupe, tare groups by tare ROW hash, bursts, cable from header, burst binary | `scripts/dfos_records.py` | `references/records-and-frames.md` |
| Legs from the segment table, spikes, gap refill, low pass, flags, settings record | `scripts/dfos_clean.py` | `references/cleaning.md` |
| Leg pairs, peak matching per top leg (piecewise knots), adjusted segment rows | `scripts/dfos_layout.py` | `references/curvature-and-layout.md` |
| Curvature at plan position, moment from a section M-phi, cracking gate | `scripts/dfos_curvature.py` | `references/curvature-and-layout.md` |
| Route check of a cable placed on typed sensor lengths (mirror and disturbance) | `scripts/dfos_route_check.py` | `references/curvature-and-layout.md` |
| **3D viewer, one command**, slab, every fiber walking through it, strain along the path, raw or clean, by direction and face | `scripts/dfos_viewer3d.py`, `assets/viewer3d/` | the section 3D viewer below |
| Demo slab and records to try the viewer before real data | `scripts/make_viewer_demo.py` | the section 3D viewer below |
| Offline HTML atlas of every record, coverage, missing records | `scripts/dfos_atlas.py`, `assets/atlas_page.html` | `references/viewer-lessons.md` |
| Pure page functions (decode, place, color), node tests | `assets/strain_core.js`, `scripts/test_strain_core.js` | `references/viewer-lessons.md` |
| Author rulings registry (rulings.csv and per item tables as DuckDB tables), drift check | `scripts/dfos_rulings.py` | `references/rulings-registry.md` |
| MATLAB fixture of the Active4 spike rule | `scripts/make_active4_reference.py`, `scripts/active4_reference.json` | `references/cleaning.md` |

Import the scripts, never copy the cleaning into a project a second time and never re-implement it in JavaScript:

```python
import sys; sys.path.insert(0, r"<skill>/scripts")
import dfos_clean as dc
legs = dc.legs_from_rows(rows, version="design")                 # rows of segment_coordinates
out = dc.clean_profile(s, raw, legs=legs.get(cable), st=dc.C100_A4, cable=cable)
out["clean"], out["despiked"], out["flags"], out["pieces"], out["settings"]
```

## Rules that carry every project

1. **Raw is immutable.** Hash it before and after every build. Clean is a new VERSION beside raw, never an edit.
2. **Raw beside clean.** For any fiber under a load, quote the raw peak beside the clean peak.
3. **Choices are not rulings.** Every clean record carries `settings_record(st, rulings)`. A setting the agent chose
   reads "not ruled" until the author rules it. Never call an agent choice a ruling in any text.
4. **Name the spike rule.** `active4` is the NOVO MATLAB rule line for line, `port_v1` is the field project port and differs.
   Never call a port by the name of its source until both ran on one profile.
5. **One reference frame.** Every record type of one cable goes through the same segment rows in every position
   version (design, as-built, adjusted). State the version with every readout.
6. **Temperature.** Without a temperature record a no-load value is a change since the tare. Plot it with that basis
   stated, never label it shrinkage or expansion.
7. **Algorithms before hand review.** Peak matching, route checks and turn finding run by algorithm first, the author
   reviews the evidence and overrules.
8. **Scale charts on the clean series.** Raw spikes flatten every clean line otherwise.
9. **Never run browser tests on the port the author reviews on.** They clear per viewer storage.
10. **Rulings live in the twin, read them first.** Every committed value (k, zones, material, cracking moment, page
    rules) is a row of `rulings.csv` with the author's own words, loaded as a DuckDB table, plus per item tables such as
    `zone_rulings.csv`. A project `check_rulings.py` on `dfos_rulings.Checker` must be GREEN before any rebuild, deck
    or deploy. Never change a ruled value or an input that feeds it without the author, and tell the author the knock-on effects.

## 3D viewer, one command (no code to write)

For new ODiSI data on any instrumented slab. The only thing a person types is the segment table, the route of each fiber.

```bash
py -3.13 <skill>/scripts/dfos_viewer3d.py --segments segments.csv --records <folder of ODiSI *_full.tsv> --out site         [--slabs slabs.csv] [--grid grid.csv] [--aliases aliases.csv] [--clean c100a4_v1|c100_v1|c100p_v1|none] [--group-by folder|test_name|file]
```

Then double click `site/index.html`, no server and no install, it runs offline. Templates of the three input files are in
`templates/viewer3d_inputs/`, and the demo builds in one line, `py -3.13 make_viewer_demo.py demo` then the command above
on `demo/`.

- **segments.csv**, one row per straight run, columns `cable, seq, s0_m, s1_m, X0_site_m, Y0_site_m, Z0_m, X1_site_m,
  Y1_site_m, Z1_m`, optional `version` (design, asbuilt, adjusted, each becomes a Positions choice), `slab`, `run`
  (`turn` for the bend between faces), `from_label`, `to_label`. s is the sensor length read off the ODiSI x-axis at
  each end of the run, Z the height of the fiber above the slab bottom. Direction (x, y, diagonal) and face (top,
  bottom) are read from the geometry.
- **slabs.csv**, optional, `slab, thickness_m, outline` with the outline as `x y; x y; ...`. Without it the slab is
  drawn as the box around its fibers and the page says it is not a surveyed outline.
- **grid.csv**, optional, `axis` (x or y), `name`, `pos_m`, optional `slab` and `kind` (column, row). Grid lines on
  both faces with their names, named in the axis card.
- **aliases.csv**, optional, `pattern, lo_m, hi_m, cable`, when the ODiSI Sensor Name carries no code like `F12_1`.
- Steps. A file with bursts shows one burst median per step, a single burst (a load ramp) shows its scans spread over
  up to `--max-steps` steps. Files are grouped into records by their folder by default.
- The page. Record and step, raw or clean (clean settings printed as not ruled), positions version, direction all, x,
  y or diagonal, face both, top or bottom, node dots with their labels and a direction arrow on every run (the way the
  sensor length grows), grid lines, left drag rotate or move, an axis card, strain height, color limit (auto at the 98th percentile of the clean
  series), depth exaggeration, plan and side views. Hover reads cable, strain, sensor length, face, direction, X and Y.
  Click a fiber for strain against sensor length, raw grey and clean black, with the face of each run shaded.
- A cable with no segment rows is listed as not placed, a file that is not an ODiSI full export or has no cable is
  listed as skipped, on the page and in the build output. Raw files are hashed before and after.

## Viewer recipe for a deployed site (NOVO pattern)

For a public Netlify site with a heatmap over the slab, beyond the one command viewer above.

1. Clone the reference repo, strip its data, follow `references/customization-checklist.md`.
2. Build the data first, `public/data/strain/<LS>/<route>_<layer>.json` per route, layer and load stage and
   `public/data/strain_grid/<LS>_<layer>_<direction>.json` (`references/pipeline.md`).
3. Adapt the geometry constants, fiber to position mapping, bay grid snap, panel extent.
4. Read `references/architecture.md` (modules, linked views) and `references/coordinate-conventions.md` (+X East
   against +X West).
5. Deploy on Netlify from `main`, build `npm run build`, publish `dist`. Vite ships only files inside `public/`.

Decisions to inherit in the viewer:
- **Strain components are not scalar.** One heatmap grid per direction (xx from longitudinal, yy from transverse).
- **Snap segment ends to the bay grid** so transitions land on the girder.
- **Color limit per record type**, about +-25 microstrain for a small load heatmap, +-50 for point load strain, +-200
  for no-load strain.
- **Fetch records over http** for a large campaign, never inline every profile into the page.
- **Leave broken routes out of the heatmap cloud**, keep partial edge fibers that extend coverage.

## A lower load step from the loading ramp (derived load level)
A record loaded to a high load carries every lower load on its loading ramp. With no load cell in the ODiSI record, pick the
step at a lower load from the strain (elastic assumption), never relabel the measured record. Pick the step by
the mean raw strain over the load crossing +-100 mm on the bottom fiber, leave out a gage beyond 4 MAD of the frame median,
and require the target over full load ratio to hold for 3 frames. Write the raw, clean and curvature records of that step
into their own folder and hash check that the originals did not change.

## Reference files

- `references/rulings-registry.md` - the author rulings registry, why, tables, the drift check, rules
- `references/cleaning.md` - the cleaning steps, both spike rules, numerics, findings on real records
- `references/records-and-frames.md` - ODiSI records, no-load bursts, segment table, position versions, traps
- `references/curvature-and-layout.md` - leg pairs, peak matching, adjusted layout, curvature, moment, route check
- `references/viewer-lessons.md` - page switches, chart scaling, testing a page, the atlas
- `references/pipeline.md` - the NOVO viewer data pipeline and the Active4.m section 4.2 text
- `references/architecture.md` - viewer modules and linked views
- `references/coordinate-conventions.md` - the +X gotcha
- `references/customization-checklist.md` - adapting the viewer to a new project

Writing in reader text, American spelling, "sensor length" not chainage, no em-dash, no semicolon, no possessive
apostrophe-s.
