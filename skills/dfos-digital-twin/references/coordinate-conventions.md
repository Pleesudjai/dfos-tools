# Coordinate conventions and the +X gotcha

The single biggest source of bugs across the NOVO project was the
mismatch between MATLAB / data-analysis convention and Three.js viewer
convention for the East-West axis.

## Two conventions in play

### MATLAB / data-analysis convention (PHYSICAL)
- Origin at the panel south-west corner.
- **+X = East** (so panel east edge is at x = +panel_width).
- **+Y = North** (so panel north edge is at y = +panel_length).

This is what the pivot tables in `fiber_data.mat` use. It is also what the
DuckDB `dfos_routes.csv` `viewer_position_m` column was originally meant to
record (although in NOVO that column ended up in viewer convention by
accident, see below).

### Three.js viewer convention (used in `main_spec.js`)
- Origin at the slab geometric centre on the deck plane.
- **+X = West** (so panel west edge is at viewer x = +half_width = +8 m for
  a 16 m panel; panel east edge is at viewer x = -8).
- **+Y = up** (vertical, into the air).
- **+Z = North** (so north girder z = 0, central girder z = -7.5, south
  girder z = -15 for a 15 m N-S panel).

The reason for +X = West is historical: the original reference Three.js scene
was authored looking at the panel from the east side, so the camera's "right"
direction (which Three.js maps to +X) ended up pointing west.

## The bug pattern

Any time data flows from the MATLAB-convention world (pivot tables, fibre x
positions in physical metres, route offsets like "+1 m east") into the
Three.js scene, the X axis must be NEGATED.

Example: in `TRANSVERSE_FIBRE_PIVOTS` the pivot table records F1 at x = +6
(meaning 6 m east of panel centre, in MATLAB convention). When placed in
the viewer, F1 must be drawn at viewer x = -6 (since the viewer's negative
x is east).

```js
// In createDFOSFibresGroup() of main_spec.js:
const xPos = -(fibre.x + cfg.subRowOffset);
```

Forgetting this negation puts every transverse fibre at the mirror-image
I-line. F1 ends up rendered at I8, F10 at I1, etc. Subtle because the
geometry still looks symmetric so it took two iterations to catch.

## How to verify on a new project

When wiring up a new viewer:
1. Click on F1 (the easternmost transverse fibre) in the 3D view. The
   popup should open with title "F1" and the schematic should highlight
   the easternmost I-line in solid black.
2. Click on F10 (or whatever the westernmost transverse fibre is). The
   schematic should highlight the westernmost I-line.
3. If the highlights are reversed, the negation is missing.

## Other coordinate-related gotchas

- **IBC tank patch position.** `createIBCTankGrid(westEdgeX, ...)` plants
  tanks in the +X direction from `westEdgeX`. In viewer convention +X is
  West. So the EAST patch (panel east half) starts at viewer x = -9 (1 m
  east of the panel east edge at viewer x = -8) and extends to viewer
  x = -3. The WEST patch starts at viewer x = +3 and extends to viewer
  x = +9. The function name "westEdgeX" is misleading; treat it as
  "smallest-X corner of the patch in viewer coords".

- **Heatmap texture column flip.** The strain grid file uses panel-physical
  convention (+X East), with `x_grid[0] = 0` (panel west) and
  `x_grid[127] = 16` (panel east). After the heatmap plane is rotated -90
  about the local X axis to lie horizontal, the plane's local +X (where
  texture u increases) maps to viewer +X (West). So texture u = 0 lands at
  viewer x = -8 (East), but grid column 0 corresponds to panel west which
  is viewer x = +8. To make them line up, reverse the texture column order
  when building the RGBA Uint8Array. This is the `flipColumns: true` flag in
  `buildRGBA()` of `strain_heatmap.js`.

- **Plotly chart axis label.** When a transverse fibre's strain trace is
  plotted against physical y on the slab, the x-axis of the Plotly chart is
  "Physical Y Position: South to North (m)" with values 0 (south) to 15
  (north). For a longitudinal fibre, the x-axis is "Distance from West
  End (m)" with values 0 (west) to 16 (east). Both stay in panel-physical
  convention, NOT viewer convention. Do not negate.

## Rule of thumb

- Inside the 3D scene file (`main_spec.js`), think in viewer convention.
- Inside any data file, Python script, JSON payload, popup chart, or
  schematic SVG, think in panel-physical convention (+X East, +Y North).
- The negation only happens at the seam between the two: when the 3D scene
  reads a physical x value to place geometry, OR when the heatmap module
  reads a grid file to build a texture.

If a new bug looks like east-west mirroring, this is the first place to
check.
