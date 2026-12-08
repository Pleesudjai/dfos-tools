# Data pipeline

The viewer reads two JSON formats. Both are produced by Python scripts that
mirror the MATLAB analysis steps in `Fiber_Coor_Active4.m` from the original
analysis project.

## Per-route per-layer JSON, used by the popup

Path: `public/data/strain/<LoadStage>/<route_id>_<LAYER>.json`

Structure:
```json
{
  "route_id":          "F1_R1",
  "fibre_id":          "F1",
  "route":             1,
  "layer":             "BOT",
  "load_stage":        "LS1_East",
  "batch":             "B1",
  "orientation":       "transverse",
  "viewer_axis":       "X",
  "viewer_position_m": -7.0,
  "reference_element": "I2",
  "offset_m":          1.0,
  "offset_direction":  "east",
  "status":            "confirmed",
  "phys_axis_short":   "Physical Y (m, South -> North)",
  "snapshot_policy":   "median_of_last_5_loaded_snapshots",
  "cleaning_policy":   "Active4.m §4.2 (gradient 5000 + local-median 25, window 21)",
  "units_strain":      "microstrain",
  "segments": [
    {
      "seg":         1,
      "label":       "B-1f",
      "direction":   "f",
      "cable":       "B",
      "phys_start":  0.0,
      "phys_end":    7.5,
      "n":           2812,
      "position":    [...],
      "strain_raw":      [...],
      "strain_cleaned":  [...]
    },
    ...
  ]
}
```

The popup chart plots `position` vs `strain_cleaned` as the colored line
and `position` vs `strain_raw` as a grey line underneath. Each segment gets
its own trace so the central-girder gap shows as a visible discontinuity.

## Heatmap grid JSON

Path: `public/data/strain_grid/<LoadStage>_<LAYER>_<DIRECTION>.json` where
DIRECTION is `NS` (epsilon yy from transverse fibres only) or `EW` (epsilon
xx from longitudinal fibres only).

Structure:
```json
{
  "load_stage":       "LS1_East",
  "layer":            "BOT",
  "direction":        "NS",
  "direction_desc":   "epsilon_yy (N-S strain) from transverse fibres only",
  "source_orientation": "transverse",
  "panel_extent":     {"x": [0, 16], "y": [0, 15]},
  "grid_size":        {"nx": 128, "ny": 128},
  "x_grid":           [...128 floats...],
  "y_grid":           [...128 floats...],
  "strain":           [[...128 floats...], ...128 rows...],
  "stats":            {"min": ..., "max": ..., "p5": ..., "p50": ..., "p95": ..., "n_valid_cells": ..., "n_total_cells": ...},
  "n_input_samples":  31471,
  "method":           "scipy.interpolate.griddata, method=linear"
}
```

NaN cells outside the convex hull of the input cloud are written as `null`
and rendered transparent in the viewer.

## Pipeline steps (Python ports of MATLAB)

### Step 1: Read raw .mat (or other source)

```python
import scipy.io
mat = scipy.io.loadmat(mat_path, struct_as_record=False, squeeze_me=True)
fiber_data = mat["fiber_data"]
```

The `.mat` files used in the NOVO project store one struct per fibre with
fields: `data` (n_seg by 3 pivot table = [start, end, length] in fibre arc
length), `data_1`/`data_2`/`data_3` (raw sheets with `position` and `strain`),
`labels` (segment names), `direction` (f/r per segment), and `layer` (cell
of `bottom`/`top` strings, longitudinal only).

### Step 2: Combine sheets

```python
def collect_alldata(F):
    pos_chunks, str_chunks = [], []
    for sheet in ("data_1", "data_2", "data_3"):
        S = getattr(F, sheet, None)
        if S is None: continue
        p = np.asarray(S.position, dtype=float).ravel()
        s = np.asarray(S.strain,   dtype=float).ravel()
        n = min(p.size, s.size)
        mask = np.isfinite(p[:n]) & np.isfinite(s[:n])
        pos_chunks.append(p[:n][mask])
        str_chunks.append(s[:n][mask])
    pos = np.concatenate(pos_chunks); strain = np.concatenate(str_chunks)
    order = np.argsort(pos)
    return pos[order], strain[order]
```

### Step 3: Slice by pivot table

For each segment row in `pivots = F.data` (shape `(n_seg, 3)`), pick samples
with `pos_all >= pivot_start & pos_all <= pivot_end`.

### Step 4: Outlier cleaning (verbatim from Active4.m §4.2)

Iterative gradient + local-median rejection. Parameters:
- `gradient_limit = 5000` με/m
- `local_window = 21`
- `local_tolerance = 25` με
- `max_iterations = 10`

A point is flagged as a spike if BOTH neighbouring gradients exceed the
limit, OR if it differs from the local median (window 21, excluding self) by
more than the tolerance. Flagged points are linearly interpolated from clean
neighbours, then the loop runs again until no new outliers are found.

The tested Python of this rule is `scripts/dfos_clean.py`, `spike_rule="active4"` (`C100_A4`), checked against
MATLAB R2024b on the verbatim loop. The `port_v1` rule of the field project differs in four ways and replaces
fewer readings, see `references/cleaning.md` step 3 before quoting either as "the NOVO rule".

### Step 5: phys_paths algorithm

For each segment, the fibre arc-length range `[pivot_start, pivot_end]`
maps linearly to a physical position range `[phys_start, phys_end]` on the
slab. The MATLAB code walks the segments in order, adding the segment
length (signed by direction f/r) to a running cumulative position, and
adding inter-segment gap distances based on a fixed transition-direction
sequence.

For a standard 12-segment transverse fibre the sequence is:
```python
TRANSVERSE_PRE_TRANS_DIRS = ['N', 'W', 'S', 'W', 'N', 'Z', 'S', 'E', 'N', 'E', 'S']
```
where N/S move the cumulative y by the gap, E/W move x, and Z is the layer-
change transition (no x or y move).

### Step 6: Snap to bay grid

After the phys_paths walk, the segment endpoints typically land 1-2 percent
off the bay grid (e.g., 7.31 m for a segment that should end at 7.5 m). Snap
each endpoint to the nearest bay-grid line:
- Transverse: `{0, 7.5, 15}` m for a two-bay panel of 15 m N-S extent.
- Longitudinal: `{0, 16}` m for a 16 m E-W extent. Forward segments map
  arc-length to `[0, 16]`, reverse segments to `[16, 0]`.

This makes the central-girder transitions land at exactly y = 7.5 m on the
plot instead of drifting visibly to the south.

### Step 7: Group by route, layer, load stage; write JSON

The route definitions live in a CSV (in NOVO, `03 DuckDB/dfos_routes.csv`).
Each row has: route_id, fibre_id, orientation, route_number, layer_coverage,
reference_element, offset_m, offset_direction, segment_indices,
viewer_position_m, status. For each (fibre, route, layer) tuple, gather the
segments belonging to that layer (transverse: segs 1-6 = bottom, 7-12 = top;
longitudinal: read from the `.layer` cell), concatenate their (position,
strain_cleaned) arrays, sort, and write JSON.

### Step 8: Build heatmap grids

`build_strain_grids.py` reads the per-route JSON files, builds two scattered
clouds per (LS, layer): one for `direction = "NS"` (transverse only,
epsilon yy) and one for `direction = "EW"` (longitudinal only, epsilon xx).
Decimates each segment to ~500 points for speed, then interpolates to a
128 by 128 grid via `scipy.interpolate.griddata(method="linear")`.

NaN cells outside the convex hull stay as `null` in JSON, transparent in the
viewer.

## Run order

```bash
cd <project-root>
python <project>/scripts/export_strain_to_json.py
python <project>/scripts/build_strain_grids.py
```

Both scripts are idempotent and overwrite their outputs.
