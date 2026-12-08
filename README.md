# dfos-tools

Claude Code tools for distributed fiber optic sensing (DFOS) on concrete slabs, from Luna ODiSI records to a 3D view of
every fiber walking through the slab with its strain.

- **Skill `dfos-digital-twin`.** Tested Python scripts. They read ODiSI full exports, clean raw beside clean (spike
  removal, gap refill, Butterworth low pass along the sensor length), place each gage in design, as-built or adjusted
  positions, match top and bottom peaks, compute curvature and moment from a section moment-curvature curve, and build
  the 3D viewer.
- **Agent `dfos-cleaning-analyst`.** Runs the skill from start to end and returns the numbers with their basis and the
  open decisions.
- **Skill `wisc-setup` and five session commands.** `/prime` loads the project state at the start of a session,
  `/handoff` writes where the session stopped, `/plan-feature` and `/execute` plan and build one unit, `/commit` logs a
  decision in `docs/decisions.md`. Context is kept in layers, `CLAUDE.md` always, `.claude/rules/` by folder,
  `.claude/docs/` on demand, so every session starts from the files and not from memory.
- **Starter slab project.** `skills/dfos-digital-twin/templates/slab_project/` holds a `CLAUDE.md`, `docs/`
  (handoff, decisions, todo), a rule that loads in `01_Field_Data/`, and the input tables. Copy it as the folder of a
  new slab project, fill the `CLAUDE.md`, then run `/prime`.

Everything the tools need is in this repository. Nothing depends on a personal `~/.claude` folder.

## Install

Inside Claude Code, in any project:

```
/plugin marketplace add Pleesudjai/dfos-tools
/plugin install dfos-tools@dfos-tools
```

Restart Claude Code.

Without the plugin system, clone the repository and copy the two folders by hand.

```bash
git clone https://github.com/Pleesudjai/dfos-tools.git
cp -r dfos-tools/skills/dfos-digital-twin ~/.claude/skills/
cp dfos-tools/agents/dfos-cleaning-analyst.md ~/.claude/agents/
```

Requirements are Python 3.10 or newer with numpy and scipy, plus Node for the page checks (optional). On Windows use
`py -3.13` or `python`.

## First check, every new machine

```bash
python skills/dfos-digital-twin/scripts/selftest.py
```

It must end with `37 checks, 0 failed`. The test builds a synthetic slab with planted answers and recovers them.

## See the 3D viewer in two minutes

```bash
cd skills/dfos-digital-twin/scripts
python make_viewer_demo.py demo
python dfos_viewer3d.py --segments demo/segments.csv --slabs demo/slabs.csv --grid demo/grid.csv --records demo/records --out demo/site
```

Double click `demo/site/index.html`. It needs no server and runs offline. Every value in the demo is invented.

## Your own slab

Ask Claude, for example, "build the 3D DFOS viewer for my ODiSI files in D:/slab_test/odisi". The agent starts from
the templates in `skills/dfos-digital-twin/templates/viewer3d_inputs/`. Or run the command directly.

```bash
python dfos_viewer3d.py --segments segments.csv --records <folder of ODiSI *_full.tsv> --out site [--slabs slabs.csv] [--grid grid.csv] [--aliases aliases.csv]
```

The one file a person must write is **`segments.csv`**, the route of each fiber. Each row is one straight run.

| Column | Meaning |
|---|---|
| `cable` | the code in the ODiSI Sensor Name, for example F1_1 |
| `seq` | the order of the run along the cable |
| `s0_m`, `s1_m` | the sensor length (ODiSI x-axis) at the start and the end of the run |
| `X0_site_m`, `Y0_site_m`, `Z0_m` | the plan position and the height above the slab bottom at the start |
| `X1_site_m`, `Y1_site_m`, `Z1_m` | the same at the end |
| `run` | write `turn` for the bend between the bottom and the top face |
| `from_label`, `to_label` | node names drawn in 3D, for example C1B and C6B |
| `version` | design, asbuilt or adjusted, each one becomes a Positions choice on the page |

Read the sensor length at each end of a run off a marked point or a strain peak in the record. Never guess it. Direction
(x, y, diagonal) and face (top, bottom) are read from the geometry. `slabs.csv` gives the thickness and outline,
`grid.csv` the grid lines and their names, and `aliases.csv` names a cable when the Sensor Name carries no code.

The page shows the record and its steps, raw or clean, the positions version, the fiber direction and face filters,
node labels with a direction arrow on every run, grid lines, and a chart of strain against sensor length when a fiber
is clicked.

## Rules the tools keep

1. Raw files are never changed. They are hashed before and after every build.
2. Raw and clean are kept side by side. Quote the raw peak beside the clean peak for any fiber under a load.
3. The cleaning settings are the choice of the tool until the project lead rules them, and the page prints "not ruled".
4. A no-load value is the change since the tare. Without a temperature record it is not shrinkage or expansion.

## Credit

Mobasher group, Arizona State University. Learned on field slab projects in 2026. three.js 0.147.0 is included
under its MIT license in `skills/dfos-digital-twin/assets/viewer3d/vendor/`.
