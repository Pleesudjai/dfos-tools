---
description: WISC end-of-session summary for a clean handoff
---
# /handoff — End-of-Session Summary (WISC)

Write docs/handoff.md so a fresh agent continues with no clarifying questions:
- Completed this session
- Current state (working / in-progress / broken)
- Next steps (priority order), each tagged AUTHOR or AGENT
- Key decisions made (with WHY)
- Dead ends to avoid (prevents repeated mistakes)
- Open questions / blockers
- Commands, every one run and confirmed
- Key files modified

Target under 100 lines. Go over only for verified commands, which are the densest
content in the file.

## Honesty gate

If no number was regenerated this session, say so plainly. A handoff that implies work
was verified when it was only read is the failure this discipline exists to prevent.

## EXECUTABILITY GATE, mandatory, run it do not eyeball it

**Extract every path and every command from the finished handoff and RUN THEM.** Not a
read through, an execution.

1. Every backticked path must exist. Check with a script, not by eye.
2. Every command named must run, FROM THE WORKING DIRECTORY THE HANDOFF IMPLIES. State
   that directory whenever it is not the project root.
3. Every number claimed must reproduce from the database or the file it came from.
4. **The recommended first action must execute.** It is the one command the next session
   will certainly run.

**Why this exists.** 2026-08-09, a bridge project. A handoff passed every factual
check, 15 of 15 paths present, 8 of 8 numbers correct, both databases rebuilding, both
gates self-testing. **Its own recommended first action failed on the first command**,
because the MATLAB tools were not on the path and the handoff never said to `cd matlab`.
The same review found the handoff named almost no runnable commands at all.

**The general lesson.** A handoff written from memory of the session describes STATE well
and ACTION badly, because the author never has to type the commands, they are already in
the shell. Reading the handoff back does not catch it. Only running it does. Four tool
calls caught a defect that would have cost the next session its first ten minutes.

## ACTOR GATE

Tag every next step **AUTHOR** or **AGENT**. A step needing a decision, a physical
document read, a field record, or a judgement is an AUTHOR step and a fresh agent cannot
start it.

State plainly, at the top of the next-steps list, which is the highest item an agent can
begin alone. A handoff whose entire top of queue is AUTHOR steps leaves an agent with
nothing to do, and that is worth knowing before the session starts rather than ten minutes
into it.

Order by value. Do not reorder to put an agent item first. Say which one it is instead, so
both orderings survive.

## Mandatory, update the rules

Before finishing, review the project rules. Add any convention or constraint discovered
this session so it is inherited rather than rediscovered.
