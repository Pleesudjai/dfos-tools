# Leg pairs, peak matching, curvature, moment and the route check

Read before computing a curvature, a moment or an adjusted layout. Scripts `scripts/dfos_layout.py`,
`scripts/dfos_curvature.py`, `scripts/dfos_route_check.py`.

## Contents
- Leg pairs
- Peak matching and the adjusted version
- Curvature
- Moment
- Route check for typed sensor lengths

## Leg pairs
A bottom leg (Z = 0) and a top leg on the same grid line, the line read from the design rows (X constant on a row line,
Y on a column line), plan ranges overlapping by 0.5 m or more. The two legs may belong to different cables, and one top
leg can pair with several bottom legs. Diagonals have no pair.

## Peak matching and the adjusted version
The top and bottom peaks under a load do not line up in design or as-built positions. Match them BY ALGORITHM, the author
reviews the evidence and overrules where needed.
- Per record crossing a pair, the Pearson r of the clean bottom strain against the NEGATED clean top strain moved by d,
  d in +-0.30 m in gage steps, over +-0.30 m around the plate (`score_record`). A record counts when the bottom peak stands
  10 microstrain above the leg median and the top dip 5 below.
- Fit per TOP LEG over every record of every pair that shares it (`fit_top_leg`). Average the r curves per plate position
  into a knot. ONE SHIFT when the knots agree within 26 mm, PIECEWISE otherwise, linear between knots and constant beyond.
  The offset drifts along a long leg (+85.6 mm at 2.3 m, -32.7 mm at 14.3 m on one 24.65 m leg).
- Status, matched, needs a second look (single records at one position spread over 26 mm, or adjacent knots differ by
  more than 2% of their distance), no clear peak, not matched. Apply the shift for the first two only.
- `adjusted_segments` writes a third version, top leg nodes move along the leg axis, a knot inside a segment splits it,
  knots in order ALONG THE FIBER. Design and as-built rows stay byte identical, prove it with a hash.
- A review view shows every record trace (bottom, negated top at design and at adjusted), the author types a shift or a
  status, an export and an ingest write rows whose reviewer is the person, and the fitter keeps them on every re-run.
- **Circularity.** A shift fitted on a record then used to read that record is not independent evidence. Say so.

## Curvature
`phi = (bottom - top) / separation`, 1e-6 per m, sagging positive, separation from the cable heights (175 mm and 125 mm on
the field slabs). The top strain is interpolated at the PLAN POSITION of each bottom reading in the chosen version
(`pair_curvature`), no value across a top gap over 30 mm, from CLEAN values with the raw curvature beside. Keep every
fourth bottom reading (10.4 mm), the clean profile carries no wave under 100 mm. Draw it at mid-thickness, zero there,
sagging up. Label every curvature with its position version. Only the adjusted version matches the peaks.

## Moment
From the section moment-curvature curve (`Section`), interpolated at |phi| with the origin added below the first point,
sign of phi, no moment beyond the curve. Sagging and hogging cases may differ (bars near one face). Gate, phi_cr returns
M_cr within 1% (`Section.gate`). Every moment carries its basis, which material card, which concrete, assumed steel, per m
width, no plate coupling of the two directions. Mark the cracking moment in the drawing (a solid color at or beyond it).

## Route check for typed sensor lengths
When a cable has no named node and its route comes from typed lengths, check the record before placing strain on it
(`turn_check`).
- MIRROR, the bottom and top legs of one line mirror about the turn on the slab scale profile (0.25 m median, NOT high
  passed). Use the burst median and a change between two bursts of one tare group.
- DISTURBANCE, the most disturbed 0.1 m (dropped share plus scatter) near the turn.
- Gate the turn the route names within 0.2 m and r >= 0.8. Report the lead ends as evidence, they sit among lead features.
