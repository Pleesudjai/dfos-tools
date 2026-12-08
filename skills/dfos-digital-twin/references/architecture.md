# Viewer architecture

The viewer is a Vite-built single-page app with three feature modules on top
of a Three.js scene. All modules talk to each other via DOM events and a
shared state pattern in the popup module. No framework, no router.

## Module boundaries

```
index.html
└── src/main_spec.js          (Three.js scene, lights, controls, structure
                               geometry, click raycaster, top-level UI wiring)
    ├── strain_popup.js       (modal popup, route/layer/stage selectors,
    │                          dispatches sync events to the heatmap)
    ├── strain_chart.js       (Plotly chart inside the popup, SVG schematic,
    │                          colour scheme, hover, downloadable PNG)
    └── strain_heatmap.js     (DataTexture plane on the slab top + per-route
                               line group for streak mode, colorbar builder)
```

## Data flow

1. **At page load**, `main_spec.js` builds the static 3D scene (girders,
   beams, columns, slab, rebar groups, IBC tank patches, DFOS fibre lines).
   Each fibre line gets `mesh.userData = { route_id, fibre_id, route, layer,
   orientation }`. The strain heatmap module is initialised with the slab
   top y-coordinate and a render callback.

2. **Click on a fibre.** The pointerdown / pointerup handlers in `main_spec.js`
   distinguish drag from click (4 px threshold). On a click, raycast against
   `dfosFibres.children`, walk up to the user-data-bearing object, then call
   `showStrainPopup({ routeId, fibreId, loadStage })`.

3. **Popup opens.** `strain_popup.js` fetches `/data/strain/index.json` once
   to build a fibre to orientation map, then populates the Route dropdown
   based on the orientation (3 options for transverse, 2 for longitudinal),
   sets the title to just the fibre id, and calls `renderInteractive()` from
   `strain_chart.js`.

4. **Chart renders.** `strain_chart.js` lazy-imports Plotly basic dist on the
   first popup open, fetches the relevant per-route per-layer JSON files,
   builds the trace list and layout, prepends a top-down SVG schematic, and
   renders. Per-segment traces preserve the central-girder gap. Single-stage
   view uses cable-shaded colours plus a grey raw trace; overlay-all-stages
   view uses (stage, layer) colour pairs with no raw trace.

5. **Popup-driven state changes.** Whenever the user changes Route, Layer,
   or Load stage in the popup, `syncViewerToPopup()` is called which:
   - Updates the viewer's main `#stageSelect` value and dispatches a
     'change' event so `applyStage()` runs (this moves the IBC tank patch
     position and triggers the heatmap to repaint at the new stage).
   - Updates `#heatmapLayer` to match (BOT or TOP) when a single layer is
     picked in the popup.
   - Updates `#heatmapDir` to NS or EW based on the fibre orientation
     (transverse to NS, longitudinal to EW).

6. **Heatmap toggle / settings change.** The dedicated controls
   (`#toggleHeatmap`, `#heatmapLayer`, `#heatmapDir`, `#heatmapMode`,
   `#heatmapClamp`) call `strainHeatmap.apply(loadStage, layer, direction,
   mode, clamp)`. In smooth mode the module fetches the matching grid file,
   builds an RGBA Uint8Array via the divergent RWB colormap with magnitude-
   proportional alpha, and updates the `DataTexture`. In streaks mode it
   clears the line group and rebuilds it from the per-route JSON files.

## Critical wiring details

- **Render callback.** All three feature modules call a shared `render()`
  function (passed in at init) so the Three.js scene re-renders only when
  state changes, never on a continuous loop.
- **Touch + pan controls.** `main_spec.js` sets `OrbitControls` with
  `enablePan = true`, `screenSpacePanning = true`, `mouseButtons = { LEFT:
  ROTATE, MIDDLE: PAN, RIGHT: PAN }`, plus a Shift-modifier listener that
  swaps LEFT to PAN while held, plus `listenToKeyEvents(window)` for arrow
  keys. Touch (one-finger rotate, two-finger pan/zoom) works out of the
  box via OrbitControls defaults.
- **Layered toggles.** The Hide DFOS / Hide rebar / Hide water tanks
  buttons each work by toggling `.visible` on their named groups
  (`dfosTransverseGroup`, `akBandsGroup`, etc.). The "Hide water tanks"
  toggle is INDEPENDENT of the Load stage select, so the user can keep a
  stage selected (driving the heatmap) while hiding the tanks.

## Files I would not touch when adapting

These are stable across DFOS projects and have all the gotchas baked in:

- `strain_chart.js` — the colour scheme, schematic SVG layout, and Plotly
  config are good enough as-is. Only update the route descriptors and the
  `FIBRE_TO_ILINE`, `ILINE_TO_X` constants if your panel geometry differs.
- `strain_heatmap.js` — the colormap, alpha curve, and texture-flip handling
  are tuned. Update only the panel extent constants (`PANEL_W`, `PANEL_H`,
  `PANEL_CENTER_Z`) and the route-position lookups (`FIBRE_TO_X`,
  `LONGITUDINAL_Y`, `SKIP_ROUTES`) if your fibre layout differs.

## Files that change per project

- `main_spec.js` — most of the structural geometry is project-specific.
  Girder lengths, beam counts, column positions, slab dimensions, rebar
  bands, all live here.
- `index.html` — the description in the side panel needs project-specific
  wording.
- `scripts/export_strain_to_json.py` — the BATCHES list, FIBRE_TO_X,
  LONGITUDINAL_Y, EXCLUDE_FIBRES, and TRANSVERSE_PRE_TRANS_DIRS at the top
  of the file are project-specific.
- `scripts/build_strain_grids.py` — same constants as the exporter, plus
  the panel extent (PANEL_X_MIN/MAX, PANEL_Y_MIN/MAX).

## State NOT tracked anywhere

- No service worker, no offline mode.
- No URL routing or shareable deep links.
- No login or per-user state.
- No analytics.

The viewer is intentionally a static read-only digital twin. The only
"writes" are the user toggling buttons and selectors in their browser.
