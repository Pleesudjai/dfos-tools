# CLAUDE.md, <slab project name>

Always loaded. Keep it short, a map and the standing rules. Detail lives in docs/ and .claude/rules/.

## What this project is
- Slabs: <names, thickness, plan size>, outline in `02_Inputs/slabs.csv`
- Fibers: <cables, channel, length>, routes in `02_Inputs/segments.csv`
- Records: Luna ODiSI exports in `01_Field_Data/`, one folder per test, `_full` and `_gages` files kept as delivered
- Who rules settings (cleaning cutoff, subgrade k, material values): <name>

## Folder map
```
01_Field_Data/   raw Luna files, never edited
02_Inputs/       segments.csv, slabs.csv, grid.csv, aliases.csv, typed from the drawing
03_Outputs/      viewer sites, cleaned records, figures, each in a dated folder
docs/            handoff.md, decisions.md, todo.md
.claude/rules/   rules that load by folder
```

## Standing rules
1. Raw files are never changed. Clean is a new version beside raw.
2. Every number comes from a script run in the session, with its source file.
3. A cleaning setting is the choice of the tool until it is ruled, and is written "not ruled".
4. A no-load value is the change since the tare, not shrinkage or expansion, unless a temperature record exists.

## Commands
- `/prime` at the start of a session, `/handoff` at the end, `/commit` to log a decision.
- 3D viewer, `python <skill>/scripts/dfos_viewer3d.py --segments 02_Inputs/segments.csv --slabs 02_Inputs/slabs.csv --grid 02_Inputs/grid.csv --records 01_Field_Data --out 03_Outputs/viewer_<date>`
