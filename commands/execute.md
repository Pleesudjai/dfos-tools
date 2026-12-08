---
description: WISC implementation — clean build from a spec file
argument-hint: <spec-file-path>
---
# /execute — Implementation (WISC)
Argument: the spec file path.
1. Read CLAUDE.md + the specified spec file ONLY (no planning context).
   Path-scoped .claude/rules/ auto-load as you touch files.
2. Verify the working tree is clean; run the test suite for a green baseline.
3. Implement in dependency order; check off spec steps as completed.
4. Report blockers within ~5 minutes of being stuck — do not grind silently.
5. Re-run the tests. Run /commit when done.
