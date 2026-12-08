# The author rulings registry (learned on a field slab project, 2026-10-20)

## Why it exists
With two Claude sessions working one project, three things went wrong at once.
- An agent zone rule (3l, the radius of relative stiffness times three) was applied for weeks as if the author had set
  it, and it left one slab with no interior load point.
- An agent rule line in a project rules file was quoted as the author's ruling, which the author never gave.
- A second session changed the slab E, which moved the computed zones away from the zone map the author had committed
  hours before, and the pages and deck followed.
Every committed value lived in a different place (decision log text, deck tables, page code, rule notes), so each session
read a different one. The fix is one registry in the twin, read by every consumer, and a check that fails on drift.

## The tables
- `rulings.csv`, columns `ruling_id, topic, scope, value, unit, value_text, author_words, date, status, supersedes, source,
  consumers` (`dfos_rulings.RULINGS_FIELDS`). `status` is ruled, proposed or superseded. A `ruled` row carries the
  AUTHOR'S OWN WORDS, `dfos_rulings.load` refuses it otherwise. An agent choice is written `proposed` and never quoted as
  a ruling. `consumers` names every script, table and page that uses the value, so a change shows its knock-on list.
- A per item table when one ruling covers many items, e.g. `zone_rulings.csv` (slab, node, zone, ruled_by, date, basis,
  scenario), the author's committed zone map, overriding any computed rule. Keep its columns stable, other builders read it.
- Both load into the twin DuckDB as tables through the normal CSV list of the twin builder (all VARCHAR, cast in views).
  A builder that computes a ruled quantity (the zone builder) reads the per item table and lets the ruling win, and keeps
  the computed value beside it (`zone_computed_3l`, `zone_basis`) so the difference stays visible.

## The check
A project `check_rulings.py` beside the twin, built on `dfos_rulings.Checker`, one line per consumer of each ruling:
the twin tables (k in `slabs`, zones in `load_cases_full`, E in `materials`, the section card), the figure helpers
(`page_k`, first peak), the page builder output (defaults, no internal page, no retired number or name) and the STAGED
public site. Exit 1 on drift. Run it before every page rebuild, deck build and deploy, and name it in the project handoff.

## Rules
1. Read the registry before touching k, zones, materials, cracking moments or page rules.
2. A new row is added only when the author says commit or rule, in the author's own words. Never promote an agent choice.
3. Changing a ruled value, or an INPUT that feeds one (E feeds the zone rule), needs the author's word first, and the
   session tells the AUTHOR the knock-on effects, not only a peer session.
4. When a computed rule and a ruling disagree, the ruling wins and the computed value is kept beside it, labelled.
5. Long Windows paths. A Python open of a file deep in a project can fail at 260 characters while bash reads it. Copy the
   source of a ruling to a short path inside the twin folder and cite that copy.
