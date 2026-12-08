---
paths:
  - "01_Field_Data/**"
  - "02_Inputs/**"
  - "**/*.tsv"
---

# DFOS records and inputs

Loads only when a Luna file or an input table is opened.

- Load the `dfos-digital-twin` skill before any DFOS work, and run its `scripts/selftest.py` once per session.
- A Luna channel exports two files. `_full` holds the strain of every gage at every scan. `_gages` holds the named key
  points at their sensor length. Neither holds a position on the slab, that comes from `02_Inputs/segments.csv`.
- Read the sensor length at each end of a run off the `_gages` file or a strain peak. Never guess it.
- Never write into `01_Field_Data/`. Outputs go to a new dated folder in `03_Outputs/`.
- Quote the raw peak beside the clean peak for any fiber under a load.
