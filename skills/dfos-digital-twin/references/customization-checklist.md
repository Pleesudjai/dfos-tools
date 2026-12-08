# Customization checklist for a new DFOS project

Concrete step-by-step for adapting the NOVO viewer to a new instrumented
panel. Follow in order.

## Step 1: clone the reference repo

```bash
git clone https://github.com/Pleesudjai/NOVO-industrial-floor.git <new-project-name>
cd <new-project-name>
rm -rf .git node_modules dist
git init -b main
```

Then create a fresh GitHub repo for the new project and connect it.

## Step 2: gather project facts

Before touching code, answer these in writing:

- **Panel dimensions:** width E to W (m) and length N to S (m).
- **Number of bays:** typically 1, 2, or 3.
- **Bay span:** distance between consecutive girder lines (m).
- **Girder count + type:** e.g. 3 HEA 1000.
- **Minor beam count + spacing + type:** e.g. 9 IPE 360 at 2 m c/c per bay.
- **Column count + type:** e.g. 12 HF SHS 320 x 320 x 12.5.
- **Slab system:** composite-deck dimensions and topping thickness.
- **Rebar bands:** location, mat layout, bar diameter, spacing.
- **DFOS instrumentation:**
  - Number of transverse fibres and which I-line each is at.
  - Number of longitudinal fibres and each ones N-S position.
  - Number of routes per fibre and the route geometry (e.g. in-bay,
    over-beam east, over-beam west).
  - Number of segments per fibre and the f / r direction sequence.
- **Load test campaign:** number of stages, position of each, magnitude
  in kN/m^2, loaded patch size, equipment used (water tanks, weights, etc).
- **Raw data format:** .mat from ODiSI 6000? Other?

## Step 3: rename and re-skin

1. **`index.html`:** title, eyebrow, h1, description paragraph. Rewrite for
   the new project. Apply the four writing rules: no em-dashes, no
   semicolons, no apostrophe-s possessives, sentences in 15-25 words.
2. **`README.md`:** project name, live demo URL placeholder, repo layout.
3. **`Note_x/` rename:** if you want to rename the parent folder, update
   `package.json` `name` field. Vite does not care about the folder name.

## Step 4: edit the constants in `src/main_spec.js`

Search for and update:
- `layout.baySpan`, `layout.width`, `layout.beamSpacing`, `layout.beamCount`,
  `layout.girderDepth`, `layout.deckThickness`, `layout.toppingThickness`.
- `spans` object with girder z-positions.
- `TRANSVERSE_FIBRE_PIVOTS` dictionary (one entry per transverse fibre with
  its `x` position in MATLAB convention, leadIn arc-length, totalLength,
  and per-pass lengths).
- `PASS_CONFIG` (the 6 segments per transverse fibre and their layer/route
  assignment). Often unchanged from NOVO.
- `LONGITUDINAL_ROUTE_Y` (longitudinal fibre N-S positions per route).
- `LOAD_PATCH` constants for each load stage's patch position.
- `STAGE_TO_LS` and `_STAGE_TO_LS_HM` mappings if the stage names change.

## Step 5: edit the constants in `scripts/export_strain_to_json.py`

- `BATCHES` list: one entry per batch with id, load stage, mat-file path.
- `FIBRE_TO_X`, `TRANSVERSE_ROUTE_OFFSET`, `LONGITUDINAL_Y` (mirror what is
  in `main_spec.js`).
- `EXCLUDE_FIBRES` (broken fibres that should never appear).
- `TRANSVERSE_PRE_TRANS_DIRS` (the N/W/S/W/N/Z/S/E/N/E/S sequence for the
  standard 12-segment transverse serpentine; check whether the new project
  uses the same path).
- `OUT_ROOT` should already point at `Note_x/public/data/strain` for Vite.

## Step 6: edit the constants in `scripts/build_strain_grids.py`

- `PANEL_X_MIN/MAX`, `PANEL_Y_MIN/MAX` to the new panel extent.
- `BATCHES`, `FIBRE_TO_X`, `LONGITUDINAL_Y` (match the export script).
- `SKIP_ROUTES`: routes with no usable data at all.

## Step 7: provide the route-geometry CSV

If the project uses the NOVO DuckDB pattern, copy `dfos_routes.csv` and
edit the rows for the new fibre layout. If not, the Python script reads
fibre positions directly from its constants instead of the CSV.

## Step 8: run the data pipeline

```bash
python scripts/export_strain_to_json.py
python scripts/build_strain_grids.py
```

Confirm that `public/data/strain/` and `public/data/strain_grid/` are populated.

## Step 9: install + dev

```bash
npm install
npm run dev
```

Open http://localhost:5173 and verify:
- 3D structure looks right.
- Click each transverse fibre. The popup title should show the right fibre,
  and the schematic should highlight the right I-line.
- Click each longitudinal fibre. Title and schematic right.
- Toggle the heatmap. Switch between BOT / TOP, NS / EW, smooth / streaks.
- Switch load stages and verify the IBC tank patch moves AND the heatmap
  repaints.
- Resize browser narrow to verify mobile layout.

## Step 10: commit, push, deploy

```bash
git add .
git commit -m "Initial commit: <project> digital-twin viewer"
git push origin main
```

Connect Netlify to the new GitHub repo. Build command: `npm run build`.
Publish directory: `dist`. Deploy.

## Step 11: client-facing polish

Before sending the link to anyone outside the lab:
- Re-scan all visible prose for the four writing rules.
- Double-check no developer paths, file names, or jargon leak into popup
  empty-state messages, legend rows, or footer text.
- Test on mobile (Chrome DevTools mobile emulation Ctrl+Shift+M is enough).
- If you have a logo or brand favicon, swap the default Vite favicon.

## Common surprises to watch for

- **Different segment count.** The NOVO transverse fibres have 12 segments
  with the standard f/f/r/r/f/f/r/r/f/f/r/r serpentine. If the new project
  has a different count or pattern, the `phys_paths` algorithm in the Python
  script needs an updated `pre_trans_dirs` array.

- **Different bay layout.** The bay grid `{0, 7.5, 15}` for snapping is
  hard-coded for a two-bay panel of 7.5 m bay span. For a one-bay panel
  use `{0, 15}`, for a three-bay panel use `{0, 5, 10, 15}` or whatever
  matches.

- **Strain magnitudes.** Default colormap clamp is plus-minus 25 με which
  suits the NOVO load levels. If the new project loads heavier (e.g. crack
  load or ultimate load tests), bump the default clamp in
  `strain_heatmap.js` to plus-minus 100 or plus-minus 200.

- **Different DFOS hardware.** The NOVO ODiSI 6000 produces .mat files with
  specific field names (`data_1`, `data_2`, `data_3`, `pivots`, `labels`,
  `direction`, `layer`). If the new project uses a different interrogator
  (Brillouin OFDR, FBG, etc), the Python exporter needs a custom reader.
