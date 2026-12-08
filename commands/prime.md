---
description: WISC session start — load project context and report state
---
# /prime — Session Initialization (WISC)
1. Read CLAUDE.md (if present).
2. Read docs/decisions.md and docs/handoff.md (if present).
3. Read docs/todo.md (if present).
4. Scan the top-level source structure (2 levels).
5. Run the project's test command if obvious (pytest -q, npm test, etc.).
6. git log --oneline -10.
Report in under 200 words: what's done, in-progress, next task, blockers.
Do NOT preload .claude/rules/ — let path matching load them when you touch files.
If this project has no CLAUDE.md/docs/, say so and offer to run the WISC setup
(the wisc-setup skill).
