# Templates

The starter code for a new DFOS digital-twin project lives in the canonical
reference repo, not duplicated here:

**https://github.com/Pleesudjai/NOVO-industrial-floor**

The two Python scripts that need project-specific edits at the top of the
file:

- `scripts/export_strain_to_json.py` (per-route per-layer JSON exporter)
- `scripts/build_strain_grids.py` (heatmap grid builder)

The four JS modules that drive the viewer:

- `src/main_spec.js` (Three.js scene, geometry, click raycast, controls)
- `src/strain_popup.js` (modal popup wiring, route/layer/stage selectors)
- `src/strain_chart.js` (Plotly chart, SVG schematic)
- `src/strain_heatmap.js` (DataTexture plane + per-route streak lines)

**Workflow for a new project:**

```bash
git clone https://github.com/Pleesudjai/NOVO-industrial-floor.git <new-project>
cd <new-project>
rm -rf .git node_modules dist
git init -b main
# Then follow references/customization-checklist.md from the parent skill folder.
```

The checklist documents every constant that needs editing.
