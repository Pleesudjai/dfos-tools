# Cleaning DFOS strain, raw and clean side by side

Read before cleaning any record. Script `scripts/dfos_clean.py`. Learned on a field slab project, 2026-09-17.

## Contents
- Rules that do not change
- The steps and why each is where it is
- Settings and who rules them
- Numerics that are easy to get wrong
- Findings to carry into the next project
- Gates

## Rules that do not change
- **Raw is immutable, clean is derived and versioned.** A builder reads a raw record, hashes it (SHA256) before and after,
  writes the clean record under `strain_clean/<version>/` with the same layout and a `flags` array. A new cutoff or rule
  is a NEW version beside the old one, never an edit in place.
- **One cleaning function** for builders, page exports, figures and studies. Never re-implement it in JavaScript.
- **Clean per straight leg.** A low pass that crosses a turn smears the step between the two faces. Legs come from the
  segment table, a turn row, a layer change, a lead or an unplaced stretch ends a leg.
- **Spikes and gaps BEFORE the low pass.** A filter spreads a one gage spike into a false bump (one -1817 reading spread
  up to 521 microstrain over 0.77 m).
- **Show the raw peak beside the clean peak for any fiber under a load.** Clean is never quoted alone there.
- **Every clean record carries `settings_record`**, and every setting says who ruled it. A setting chosen by the agent
  is "not ruled" until the author rules it.

## The steps
1. Legs, `legs_from_rows(rows)`. Versions must agree on s0 and s1, otherwise refuse (design and as-built share them).
2. Pieces. Split a leg at a run of dropped readings longer than N (19 readings, 50 mm), trim dropped readings at the span
   ends, no clean value on a piece shorter than 0.6 m (twice the filter reach at 100 mm).
3. Spikes, gradient over 5000 microstrain per m on BOTH sides, or more than 25 from a local median of 21 readings, up
   to 10 passes. TWO implementations, pick one by `spike_rule` and name it in every text.
   - `active4`, NOVO `Fiber_Coor_Active4.m` section 4.2 line for line (`C100_A4`). Good readings only, a flagged reading
     leaves the next pass, one sided gradients between neighboring good readings, end readings flagged on their one
     side, median EXCLUDING the reading, final replacement `interp1` linear with extrapolation. Checked against MATLAB
     R2024b on the verbatim loop, `active4_reference.json` from `make_active4_reference.py`.
   - `port_v1`, the field project port (`C100_V1`, `C100P_V1`). Every reading with flagged ones interpolated, `np.gradient`
     central differences, scipy `median_filter` INCLUDING the reading, end readings never flagged.
   On 179 point load files of the field project active4 replaced 25962 readings against 16438, 326 against 129 within 0.15 m of a
   plate, and cut one 150 kN top peak from -94.2 to -79.5 (raw -171.0). A port is not the source until it is run beside
   the source on one profile. Do that before calling any port by the name of its source.
4. Gap refill. After the spike loop refill every dropped AND every replaced reading from the final good readings only.
   **The NOVO port filled gaps first and never refilled**, a spike inside a gap then left a false V (-12.8 microstrain
   over 25 mm). `LEGACY_NOVO` reproduces the old behavior to compare against old results.
5. Low pass along the SENSOR LENGTH, Butterworth order 8, `butter(..., output="sos")` and `sosfiltfilt(..., padtype="odd",
   padlen=3*order)`, keeping waves longer than the cutoff. Talk about the cutoff as a WAVE LENGTH in mm, not Hz.
6. Flags per reading, filled 1, replaced 2, edge 4 (within 0.3 m of a piece end), no clean value 8, unplaced 16.

## Settings and who rules them
`C100_V1` is the default (so the field project records reproduce), cutoff 100 mm, spike rule port_v1. `C100P_V1` switches the
median test off within 0.15 m of a plate crossing (`crossings=` sensor lengths). `C100_A4` uses the MATLAB spike rule.
For a NEW project start from `C100_A4` unless the author rules otherwise, it is the rule the group wrote. Every value is a candidate until the author rules it. Record the ruling in
`settings_record(st, rulings={...})`.

## Numerics
- Never design an 8th order Butterworth in b, a form at a small normalized cutoff, the gain at zero frequency drifts
  (0.587 at wn = 0.006). Use second order sections.
- scipy default padding differs from MATLAB filtfilt, pass `padtype="odd", padlen=3*order`. The skill function matched
  a MATLAB b, a run to 6.2e-05 microstrain.
- Filter reach at 100 mm, the response falls under 1% beyond 0.286 m, so a +-1 m window and the whole leg agree within
  1e-5 near a load. Leg length does not blur the load.
- Mask NaN before any `argmax`, a dropped gage otherwise wins.
- The ODiSI x-axis is uniform at the gage pitch, interpolation on the reading index is equivalent to interpolation on
  sensor length.

## Findings to carry
- The waves a 100 to 150 mm low pass removes are NOT all instrument noise. Near a load they grow with the load.
- Under the plate most of the peak is lost to the low pass, not to the spike rule. Keeping the plate (c100p_v1) moved the
  median clean share of the raw top peak only from 0.834 to 0.841, while the readings replaced near the plate fell from
  31 to 7. The top fiber dip under a 150 mm plate was 55 to 69 mm wide.
- On no-load (shrinkage) records the spike rule replaced 10% of the gages, up to 24% per record, on profiles that repeat
  within 3 microstrain over the scans of a burst. Crack or bonding pattern was not resolved. Treat the spike rule as a
  candidate for no-load records.
- Cutoff trend (60 kN, two slabs), the peak bottom strain moved 0.9% to 3.6% between 50 and 200 mm and dropped 8.5% to
  26.6% at 500 mm. A knee picked record by record was not stable (3.1 to 7.7 cycles per m).

## Gates
`python scripts/selftest.py` (all checks PASS). In a project, also the raw SHA256 before and after, no NaN inside a
clean piece, the version stamped on every record and index row.
