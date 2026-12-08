#!/usr/bin/env python
"""docs_gate.py, THE WISC TIER 3 GATE.

    python ~/.claude/skills/wisc-setup/scripts/docs_gate.py [PROJECT_ROOT]    default, the cwd
    python ~/.claude/skills/wisc-setup/scripts/docs_gate.py --self-test

WHY IT EXISTS. Claude Code gives `.claude/docs/` no special handling. It never loads, so a file
there is read only when something that DOES load names it. One bridge project carried
the folder EMPTY from 2026-09-08 to 2026-09-13 and no session noticed, because nothing pointed at
it.

THE FIVE CHECKS, each proved to fire by --self-test.

  G1  `.claude/docs/` exists and holds at least one .md file
  G2  every file carries Purpose, When to use and Size in its first 12 lines
  G3  the Size line states a line count within 10 lines or 50% of the real count
  G4  every backticked path in a file resolves, relative to the project root, ~ expanded.
      A `python <path>` token is checked on its path. A token carrying a space, a glob or a
      regex character is not treated as a path and is skipped, so name a spaced file by its folder
  G5  CLAUDE.md names `.claude/docs/` on a line that is not a tree diagram, so a session is told
      the folder is live

CALL THIS SCRIPT, NEVER COPY IT INTO A PROJECT.
"""
import os
import pathlib
import re
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HEAD_LINES = 12
TICK = re.compile(r"`([^`\n]+)`")
SIZE = re.compile(r"size\W*?(?:about|~|=)?\s*(\d+)\s*lines", re.I)
NOT_PATH = set('*?|<>"(){}[]=$^\\')
TREE = ("├", "│", "└")


def backticked_paths(text):
    for tok in TICK.findall(text):
        tok = tok.strip()
        if tok.startswith("python "):
            parts = tok.split()
            tok = parts[1] if len(parts) > 1 else ""
        tok = tok.rstrip(".,:;")
        if "/" not in tok or " " in tok or tok.startswith(("http", "-")):
            continue
        if any(c in NOT_PATH for c in tok):
            continue
        yield tok


def check(root):
    root = pathlib.Path(root).resolve()
    fails = []
    docs = root / ".claude" / "docs"
    files = sorted(docs.glob("*.md")) if docs.is_dir() else []
    if not files:
        fails.append(("G1", "%s holds no .md file. Tier 3 may never be empty" % docs))
    for f in files:
        text = f.read_text(encoding="utf-8")
        lines = text.splitlines()
        head = "\n".join(lines[:HEAD_LINES])
        for label in ("Purpose", "When to use", "Size"):
            if not re.search(label, head, re.I):
                fails.append(("G2", "%s has no %s in its first %d lines" % (f.name, label, HEAD_LINES)))
        m = SIZE.search(head)
        if not m:
            fails.append(("G3", "%s Size line states no line count" % f.name))
        else:
            said, real = int(m.group(1)), len(lines)
            if abs(said - real) > max(10, 0.5 * real):
                fails.append(("G3", "%s says ~%d lines and holds %d" % (f.name, said, real)))
        for p in backticked_paths(text):
            target = pathlib.Path(os.path.expanduser(p)) if p.startswith("~") else root / p
            if not target.exists():
                fails.append(("G4", "%s points at `%s`, which does not exist" % (f.name, p)))
    cm = root / "CLAUDE.md"
    wired = cm.is_file() and any(
        ".claude/docs/" in line and not any(t in line for t in TREE)
        for line in cm.read_text(encoding="utf-8").splitlines())
    if not wired:
        fails.append(("G5", "CLAUDE.md never names .claude/docs/, so no session knows Tier 3 is live"))
    return files, fails


GOOD_DOC = ("# T\n**Purpose:** p\n**When to use:** w\n**Size:** ~7 lines\n\n---\n"
            "The owner is `src/engine.py`, run `python src/engine.py`.\n")
GOOD_CLAUDE = "- Tier 3 is `.claude/docs/`, a subagent reads it.\n"


def make(tmp, doc=GOOD_DOC, claude=GOOD_CLAUDE, engine=True):
    root = pathlib.Path(tmp)
    (root / ".claude" / "docs").mkdir(parents=True)
    if doc is not None:
        (root / ".claude" / "docs" / "topic.md").write_text(doc, encoding="utf-8")
    if engine:
        (root / "src").mkdir()
        (root / "src" / "engine.py").write_text("", encoding="utf-8")
    (root / "CLAUDE.md").write_text(claude, encoding="utf-8")
    return root


def self_test():
    cases = (
        ("G1 fires on an empty folder", "G1", dict(doc=None)),
        ("G2 fires on a missing header", "G2", dict(doc=GOOD_DOC.replace("**When to use:** w\n", ""))),
        ("G3 fires on a stale Size", "G3", dict(doc=GOOD_DOC.replace("~7 lines", "~200 lines"))),
        ("G4 fires on a dead path", "G4", dict(engine=False)),
        ("G5 fires on a tree-only mention", "G5", dict(claude="├── .claude/docs/\n")),
        ("a wired project passes clean", None, dict()),
    )
    bad = 0
    for name, code, kw in cases:
        with tempfile.TemporaryDirectory() as tmp:
            _, fails = check(make(tmp, **kw))
        codes = {c for c, _ in fails}
        ok = (code in codes) if code else not fails
        bad += not ok
        print("   %s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else ", got %s" % sorted(codes)))
    print("   SELF TEST %s, %d of %d" % ("PASS" if not bad else "FAIL", len(cases) - bad, len(cases)))
    return 1 if bad else 0


def main(argv):
    if "--self-test" in argv:
        return self_test()
    root = argv[1] if len(argv) > 1 else "."
    files, fails = check(root)
    print("docs gate, %s" % pathlib.Path(root).resolve())
    print("   Tier 3 files %d, %s" % (len(files), ", ".join(f.name for f in files) or "NONE"))
    for code, msg in fails:
        print("   FAIL %s  %s" % (code, msg))
    print("   RESULT %s" % ("PASS, 5 of 5 checks" if not fails else "FAIL, %d finding(s)" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
