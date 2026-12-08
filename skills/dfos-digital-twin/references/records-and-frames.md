# Records, position versions and no-load (shrinkage) records

Read before ingesting ODiSI files or placing readings on a slab. Scripts `scripts/dfos_records.py`, `assets/strain_core.js`.

## Contents
- One reference frame
- The segment table and sensor_point
- Point load records
- No-load records, shrinkage and expansion files
- Traps

## One reference frame
Every record type (point load, no-load, drive over) of one cable is placed through the SAME segment table rows, in every
position version. Never keep a separate coordinate set for one record type. A point load and a no-load reading of one
cable at one sensor length land on one X, Y, Z (tested in `test_strain_core.js`).

Position versions are kept side by side and none is the truth. DESIGN (node on its grid line), AS-BUILT (walk by fiber
length from the first node, turns pivot, nothing rescaled, nodes outside the concrete flagged not moved), ADJUSTED (top
legs moved by peak matching, `references/curvature-and-layout.md`). Readouts state which version they used.

## The segment table and sensor_point
Columns `version, cable, source, slab, seq, from_label, to_label, s0_m, s1_m, X0_site_m, Y0_site_m, Z0_m, X1_site_m,
Y1_site_m, Z1_m, run, suspect, assumed`. A reading at sensor length s takes the linear position on the first segment in
seq order with s0 <= s <= s1. In DuckDB:

```sql
CREATE OR REPLACE MACRO sensor_point(cab, ver, s) AS TABLE
SELECT version, cable, s AS sensor_length_m, from_label, to_label, run,
       X0_site_m + (X1_site_m - X0_site_m) * t AS X_site_m, Y0_site_m + (Y1_site_m - Y0_site_m) * t AS Y_site_m,
       Z0_m + (Z1_m - Z0_m) * t AS Z_m
FROM (SELECT *, CASE WHEN s1_m > s0_m THEN (s - s0_m) / (s1_m - s0_m) ELSE 0 END AS t
      FROM segment_coordinates_full WHERE cable = cab AND version = ver AND s BETWEEN s0_m AND s1_m ORDER BY seq LIMIT 1);
```

`source = workbook` rows carry TYPED sensor lengths. Never place a reading through them unless the route check of
`references/curvature-and-layout.md` passed and the cable is listed as lifted.

## Point load records
One time step per acquisition (the files that share a start time). Take the step on the primary pass under the load
(largest 5 step median of the strain within 0.05 m of the load), every other file of the acquisition takes the nearest
timestamp. Store `strain` as base64 Float32 (NaN for a dropped gage) with x0, dx and n. Order acquisitions on the FIRST
DATA ROW, never on the header `Date:` line (the setup time, up to 1410 s earlier).

## No-load records, shrinkage and expansion files
1. Read EVERY header before writing about a folder (Test Name, Notes, Sensor Name, Length, Standoff, Tare Name, first and
   last data row). `read_odisi_tsv`.
2. Cable from the HEADER, `cable_from_header(sensor, length, aliases)`. File names lie, nine 55 m files were named like
   the 75 m cable of the other slab.
3. One record per distinct MD5, every copy kept as a source (`group_records`). A load test folder file and a monitoring
   file can be byte identical.
4. Tare group by the hash of the tare ROW, never the tare name. Two different tare rows carried the same name.
5. Bursts of scans closer than 60 s (`bursts_of`). The row step is not the header rate. Keep every scan, draw the burst
   median by default, clean the burst median.
6. One timeline per cable over every folder, by the first data row. Age from a stated casting date, flagged when inferred.
7. Burst binary per burst, raw median f32, clean f32, scans f32, flags u8 (flags last for Float32Array alignment).
8. **Temperature.** Without a temperature record a no-load value is the change since the tare with thermal strain
   inside. Do not LABEL it shrinkage or expansion, but DO PLOT IT with the basis stated. A change is formed only inside
   one tare group.

## Traps
- Windows paths over 260 characters fail silently as FileNotFoundError. Use `lp(path)`.
- A shell heredoc eats backslashes. Write code carrying a backslash with a file edit tool, or build it with `chr(92)`.
- A record shorter than its legs means the wrong cable, `clean_profile` refuses it.
- The ODiSI header is about 400 kB on a 75 m sensor, a fixed head read reaches no data row.
