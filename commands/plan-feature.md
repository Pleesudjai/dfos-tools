---
description: WISC feature planning — spec before coding, sub-agents for research
argument-hint: <feature-name>
---
# /plan-feature — Feature Planning (WISC)
Argument: the feature name.
1. Clarify: inputs, outputs, success criteria, scope, affected code areas.
2. Spin parallel sub-agents for research (Isolate — each returns 3-5 bullets, no dumps):
   - scan affected files; check interfaces/contracts; find test patterns;
     check git history for prior attempts.
3. External web research only if needed.
4. Synthesize into specs/<feature-name>.md:
   ## What / Why  ## Inputs  ## Outputs / Success Criteria
   ## Architecture Plan  ## Implementation Steps (numbered, dependency-ordered)
   ## Open Questions  ## Out of Scope  ## Rollback Plan
5. Review the spec with the user before any coding.
6. Handoff: "fresh session -> /execute specs/<feature-name>.md".
