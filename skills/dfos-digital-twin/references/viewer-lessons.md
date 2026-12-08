# Viewer and atlas lessons from a review page used every day

Read before building or changing a DFOS page, a strain chart or an atlas. Assets `assets/strain_core.js`,
`assets/atlas_page.html`, script `scripts/dfos_atlas.py`.

## Pages
- **Fetch records over http, never inline them.** A page with every profile inside grows past what a browser loads well.
  Serve the folder (`python -m http.server 8765 --bind 127.0.0.1`). A file:// open cannot fetch, say so in the page note.
- **Three independent switches**, values (raw, clean versions), positions (design, as-built, adjusted, both), show
  (strain, curvature, moment), plus a record type switch (point load, no-load with cable, record, burst slider, scan).
- **Put the author entry point on the header.** An author could not find the no-load records four clicks inside 3D.
  One button and a URL hash (`#noload`) that opens on them.
- **Scale every chart on the CLEAN series.** Raw spikes of +-5000 microstrain on leads and top legs flattened every clean
  line twice. Mark the series that set the scale (`fit`), let raw run off and read it on hover.
- **Color limit per record type.** About +-25 microstrain for a slab heatmap of small loads, +-50 for point load strain,
  +-200 for no-load (shrinkage) strain. One default for all saturates the no-load records.
- **A moment chart axis starts near 5 kN m per m,** a floor of 50 flattened 15.
- **Write the raw peak beside the clean peak** in every chart panel under a load.
- **Label layers.** The three.js CSS2D label layer needs its own `z-index: 1` or label z-indexes draw over the legend.
- **Flex panels with `flex: none` grow with their longest text line,** keep footers short or panels wrap out of a box.
- **Render on demand** (request a frame on change only) and dispose geometry when a view closes, a test counts it.
- **Per viewer state** (review marks, overrides) lives in browser storage per machine and per port. Export to CSV, ingest
  with a script, never assume another machine sees it.

## Testing a page
- Keep the pure part (`strain_core.js`) free of DOM and three.js, test it with node:test.
- Extract the page script and run `node --check` after every build, a broken literal renders an empty page silently.
- Run browser end to end scenarios on a SCRATCH port, never on the port the author reviews on, scenarios clear storage.
- The runner copies every record a scenario reads into the scratch folder. Add a new record to that copy list.
- Assert on physics you can defend. A test that clean draws fewer gages than raw failed, the gap refill draws more.
- Look at the screenshot. Every scale and overlap defect above was found by looking, not by a passing check.

## The atlas
One offline HTML with every record of every cable, a coverage table of what exists and what is missing per age window, raw
band (min to max per 26 mm bin) with its median and the clean line, a sensor length against time map for a cable with many
bursts, leg medians against age, and the change inside one tare group. Build it when the author asks to see everything.
