---
description: WISC — log the decision then git commit
---
# /commit — Document Work and Log Decisions (WISC)
1. Append to docs/decisions.md:
   ## [date] — [title]
   **What:** ...  **Why:** ...  **Files:** ...  **Next:** ...
0. FIRST run `git rev-parse --show-toplevel` (with a 10 s timeout). If it fails, or the
   top level is the home directory or a Dropbox root, this folder is NOT a git project:
   do step 1 only, skip step 2, and say "no git repo here, decision logged only".
   Never run `git init`, `git add -A`, or `git status` over a Dropbox tree.
   If background agents are still running, report them and wait; do not commit mid-run.
2. Git commit (types: feat, fix, refactor, docs, data, engine, test, chore).
   If CLAUDE.md / .claude/rules/ / .claude/commands/ changed, add a
   `Context:` line to the body (what AI-context rule changed and why).
3. If a new convention was discovered, update the relevant .claude/rules/ file.
