# WISC Context Engineering Setup

Knowledge base and workflow for setting up and running the WISC context engineering framework (Write, Isolate, Select, Compress) in any project folder to prevent AI context rot and keep Claude Code sessions productive.

**Trigger when user says:** "set up WISC", "create project structure", "context engineering setup", "scaffold project for Claude", "set up AI workflow", "create CLAUDE.md", "set up slash commands", "project management for Claude", or any variant asking to organize a project for AI-assisted development.

---

## What is WISC?

WISC is a context engineering framework by Cole Medin for keeping Claude's context window lean and effective across long projects.

| Letter | Strategy | What it means |
|--------|----------|---------------|
| **W** | Write | Externalize memory to files — decisions.md, handoff.md, enriched git commits |
| **I** | Isolate | Sub-agents for research only — never dump research into main context |
| **S** | Select | Load only what's needed right now — path-scoped rules, one spec at a time |
| **C** | Compress | Use /handoff or /compact when context exceeds ~50 messages |

**Priority order:** Write and Isolate have the most impact. Select is the force multiplier. Compress is the safety net.

---

## Two Modes

### Mode A — Setup a New Project
When user asks to scaffold a new project with WISC.

### Mode B — Run a Session in an Existing WISC Project
When user is already in a WISC project and wants to use the workflow.

---

## Three-Tier Context System

**Tier 1 — CLAUDE.md (always auto-loaded)**
- Global rules: project structure, essential commands, architecture overview, universal conventions
- Keep under 500 lines. Cut ruthlessly — if removing a line wouldn't cause AI mistakes, cut it.

**Tier 2 — `.claude/rules/` (auto-loaded by file path)**
- Each file has a `paths:` YAML frontmatter block
- Claude Code automatically loads the rule file when the agent touches matching files
- Example: `frontend.md` loads on `src/frontend/**`; `backend.md` loads on `src/api/**`
- **Never load all rules at once — let path matching do the work**

**Tier 3 — `.claude/docs/` (never auto-loaded — sub-agent scouting only — NEVER EMPTY)**
- Heavy reference guides (200–500+ lines each), or short POINTER files naming where the live reference is
- Each doc starts with a header block: Purpose, When to use, Size
- Sub-agents read the header first, then load full doc only if relevant
- Keeps thousands of lines of deep reference out of the main context
- **Claude Code gives this folder no special handling.** A file here is read only because something that DOES load (CLAUDE.md, `/prime`) names it. Unwired, the folder is dead. Step 6 gives the three wires and the gate, `scripts/docs_gate.py`

---

## Mode A: Setup Workflow

### Step 1 — Understand the project
Ask the user (or infer from existing files):
- What are we building?
- What is the tech stack?
- What are the main code areas / domains? (determines rules files)
- What team size / how many people working with Claude?

### Step 2 — Create the folder structure

```
[project-root]/
├── CLAUDE.md                    ← Tier 1: Global rules (always loaded, keep <500 lines)
├── .claude/
│   ├── commands/                ← Slash commands (8 standard)
│   │   ├── prime.md             ← /prime         — full session start
│   │   ├── prime-[domain].md    ← /prime-[domain] — focused start per area
│   │   ├── plan-feature.md      ← /plan-feature  — spec before coding
│   │   ├── execute.md           ← /execute       — clean implementation
│   │   ├── handoff.md           ← /handoff       — end-of-session summary
│   │   └── commit.md            ← /commit        — log decisions + git
│   ├── rules/                   ← Tier 2: Domain rules (path-scoped, auto-loaded)
│   │   └── [domain].md          ← paths: frontmatter required
│   └── docs/                    ← Tier 3: Heavy reference (sub-agent scouts only), NEVER EMPTY, wired (Step 6)
│       └── [topic].md           ← Starts with Purpose/When-to-use/Size header, pointers never values
├── specs/                       ← Feature specs from /plan-feature
├── docs/
│   ├── decisions.md             ← Running decision log
│   ├── handoff.md               ← Latest session summary
│   └── todo.md                  ← Persistent per-project backlog
├── [project]_library.duckdb     ← Research library DB (Step 8, MANDATORY)
├── build_[project]_library.py   ← Idempotent rebuild script
├── extract_urls.py              ← PDF URL sweeper (size + page caps)
├── smoke_test.py                ← Five recall queries for visual check
├── [project]_library_queries.md ← The recall interface (canonical queries)
└── src/                         ← Source code
```

### Step 3 — Write CLAUDE.md

CLAUDE.md must contain:
1. **Project overview** — name, one-line pitch, team, date, live URL (if any)
2. **Architecture** — stack, file organization, key files
3. **Coding standards** — naming, file size limits, error handling
4. **Context management rules** — what to Write/Isolate/Select/Compress

**Hard limits:** Keep under 500 lines. No tutorial content. No verbose explanations. Just rules and facts. If removing a line wouldn't cause AI mistakes, cut it.

### Step 4 — Write the slash commands

#### prime.md
```markdown
# /prime — Session Initialization
1. Read CLAUDE.md
2. Read docs/decisions.md
3. Read docs/handoff.md (if exists)
4. Scan top-level source structure
5. Check git log --oneline -10
6. Tier 3: run `python ~/.claude/skills/wisc-setup/scripts/docs_gate.py .` and
   `grep -H "^\*\*Purpose\|^\*\*When to use" .claude/docs/*.md`. Keep the headers, not the files.
   Send a subagent to a file only when the task matches its When to use. Report a FAIL.
7. Report in under 200 words: what's done, in-progress, next task, blockers
```

#### prime-[domain].md (one per major area)
Create a focused prime for each domain (e.g. `prime-frontend.md`, `prime-backend.md`).
Reads ~3K tokens instead of full codebase scan.
```markdown
# /prime-[domain] — [Domain] Session Start
1. Read CLAUDE.md ([domain section] only)
2. Read .claude/rules/[domain].md
3. Scan [domain folder] structure (top 2 levels)
4. Read docs/handoff.md if exists
5. Report in under 150 words: current state, active work, next task, key warnings
```

#### plan-feature.md
```markdown
# /plan-feature — Feature Planning (takes feature name as argument)
1. Clarify: inputs, outputs, success criteria, scope, affected code areas
2. Spin parallel sub-agents for research (Isolate rule):
   - Sub-agent A: scan affected files in codebase
   - Sub-agent B: check type contracts and interfaces
   - Sub-agent C: find relevant test patterns
   - Sub-agent D: check git history for prior attempts
   - Each returns 3–5 bullet summary ONLY — no raw dumps
3. External web research only if needed
4. Synthesize into specs/[feature-name].md:
   ## What / Why
   ## Inputs
   ## Outputs / Success Criteria
   ## Architecture Plan
   ## Implementation Steps (numbered, with dependencies)
   ## Open Questions
   ## Out of Scope
   ## Rollback Plan
5. Review spec with user before any coding starts
6. Handoff: "Open fresh session → /execute specs/[feature-name].md"
```

#### execute.md
```markdown
# /execute — Implementation (takes spec file path as argument)
1. Read CLAUDE.md + specified spec file ONLY — no planning context
2. Verify working tree is clean before starting
3. Implement tasks in dependency order, check off steps as completed
4. Report blockers immediately — do not spend >5 min stuck without flagging
5. Run /commit when done
```

#### handoff.md
```markdown
# /handoff — End-of-Session Summary
Write docs/handoff.md (target: under 100 lines) with:
- Completed this session
- Current state (working / in-progress / broken)
- Next steps (priority order), each tagged AUTHOR or AGENT
- Key decisions made (with WHY — not just what)
- Dead ends to avoid (prevents repeated mistakes)
- Open questions / blockers
- Commands, every one run and confirmed
- Key files modified
- Tier 3: run docs_gate.py; re-point any moved path in .claude/docs/; add a pointer file for any
  new body of reference built this session. Never leave the folder empty. Gate must PASS.
Design goal: a fresh agent should be able to continue with no clarifying questions.

## HONESTY GATE
If no number was regenerated this session, say so plainly. A handoff that implies work
was verified when it was only read is the failure this discipline exists to prevent.

## EXECUTABILITY GATE — mandatory, run it, do not eyeball it
Extract every path and every command from the finished handoff and RUN THEM.
1. Every backticked path must exist. Check with a script, not by eye.
2. Every command must run FROM THE WORKING DIRECTORY THE HANDOFF IMPLIES. State that
   directory whenever it is not the project root.
3. Every number claimed must reproduce from its source.
4. The recommended first action must execute. It is the one command the next session
   will certainly run.

## ACTOR GATE
Tag every next step AUTHOR or AGENT. State at the top of the list which is the highest
item an agent can start alone. Order by value; do not reorder to put an agent item
first, name it instead so both orderings survive.
```

**Why the two gates exist — a real failure, 2026-08-09.** A handoff passed every factual
check (15/15 paths, 8/8 numbers, both databases rebuilding, both style gates self-testing)
and its own recommended first action still failed on the first command, because the MATLAB
tools were not on the path and it never said `cd matlab`. The same review found it named
almost no runnable commands at all, and that its entire top-of-queue was author-only steps
so a fresh agent had nothing to start.

**The general lesson: a handoff written from memory describes STATE well and ACTION badly**,
because the author never has to type the commands — they are already in the shell. Reading
it back does not catch that. Only running it does. Four tool calls found a defect that would
have cost the next session its first ten minutes.

#### commit.md
```markdown
# /commit — Document Work and Log Decisions
1. Append to docs/decisions.md:
   **What:** [what was built or changed]
   **Why:** [reason / decision rationale]
   **Files changed:** [list]
   **Next:** [immediate next step]
2. Git commit:
   - Type: feat, fix, refactor, docs, style, data, engine, test, chore
   - Format: [type]: [description] + bullet list of changes
   - CRITICAL: If CLAUDE.md, .claude/rules/, .claude/commands/, or .claude/docs/ changed,
     add a Context: section to the commit body:
     Context: [what AI context rule changed and why — this is long-term AI memory]
3. Update .claude/rules/ if a new convention was discovered this session
```

### Step 5 — Write domain rules files (path-scoped)

**Every rules file must start with `paths:` YAML frontmatter.** Claude Code uses this to auto-load the file when touching matching paths.

```markdown
---
paths:
  - "src/frontend/**"
  - "**/*.tsx"
---

# Frontend Rules

## Stack
...

## File Conventions
...

## Patterns
...

## Error Handling
...
```

Create one file per domain area. Typical sets:

| Project Type | Rules Files |
|---|---|
| Web app | `frontend.md`, `backend.md`, `ai-layer.md` |
| Data science | `analysis.md`, `visualization.md`, `notebook.md` |
| MATLAB/engineering | `matlab.md`, `report.md`, `verification.md` |
| API / microservice | `api.md`, `database.md`, `auth.md` |

### Step 6 — Write the Tier 3 docs AND wire them (MANDATORY, `.claude/docs/` is never left empty)

**Why this step is mandatory, a real failure, 2026-09-13.** One bridge project was
scaffolded with `.claude/docs/` on 2026-09-08 and the folder stayed EMPTY for five days. Nothing
pointed at it, so no session knew it existed, while two sibling
projects each held a file there. Claude Code gives this folder no special handling. **Creating the
folder does nothing. A doc is read only when something that does load names it.** Every docs
folder a setup creates must be named by something that loads.

All four, at every setup.

1. **Write at least one file.** At setup a project has little heavy reference of its own, so the
   first files are usually POINTERS, one per recurring question, such as the loads, the data chain
   or the engine. A pointer names the live script, the database table, the skill reference, and the
   grep that finds the value.
2. **Header block**, the first lines of every file.
   ```markdown
   # [Topic]
   **Purpose:** [one line — what this doc covers]
   **When to use:** [the question that should send a sub-agent here]
   **Size:** ~[N] lines

   ---
   [full content, or the pointers]
   ```
3. **Wire it in three places.**
   - **CLAUDE.md**, in the context management section, one line saying Tier 3 is `.claude/docs/`, that it never loads, and which questions send a subagent there.
   - **`/prime`**, a step that runs the gate and greps the Purpose and When to use lines, so every session starts knowing what Tier 3 holds without loading it.
   - **`/handoff`**, a step that runs the gate, re-points any path that moved, and adds a pointer for any new body of reference built that session.
4. **Gate it.** `python ~/.claude/skills/wisc-setup/scripts/docs_gate.py [PROJECT_ROOT]` fails on an
   empty folder (G1), a missing header (G2), a Size off the real line count (G3), a backticked path
   that does not resolve (G4), and a CLAUDE.md that never names `.claude/docs/` outside a tree
   diagram (G5). `--self-test` proves each check fires. **Call the script, never copy it into a project.**

**Pointers, never values.** A number copied into a Tier 3 file goes stale the moment its source
changes, the same failure as a CLAUDE.md fact table that said 3631 elements against an MCT carrying
3684. Name the file and the grep, and let the subagent read the value in the current session.

Sub-agents read the header first, load the full doc only if relevant.

**Worked example.** `Builder's John/19 สะพานข้ามคลองบางคูลัด/.claude/docs/`, `aashto-lrfd-loads.md`
and `soil-springs.md`, with the CLAUDE.md Select bullet, `/prime` step 3d and the `/handoff` Tier 3
section as the three wires.

### Step 7 — Seed docs/decisions.md

```markdown
# Decision Log

## [date] — Project Setup
**What:** WISC context engineering scaffold created.
**Why:** Prevent AI context rot across long sessions.
**Files created:** CLAUDE.md, .claude/commands/, .claude/rules/, docs/
**Next:** [first task]
```

### Step 8 — Stand up the project research library (MANDATORY)

Every WISC project gets a per-project DuckDB knowledge index. This is non-negotiable. Invoke the `research-library` skill to create `[project]_library.duckdb` with the canonical 10-table schema in the project folder. The skill ships ready-to-rename templates for `build_[project]_library.py`, `extract_urls.py`, `smoke_test.py`, and `[project]_library_queries.md`.

```
[project-root]/
├── [project]_library.duckdb          ← created by research-library skill
├── build_[project]_library.py        ← idempotent rebuild script
├── extract_urls.py                   ← PDF URL sweeper with size + page caps
├── smoke_test.py                     ← five recall queries for visual check
└── [project]_library_queries.md      ← the recall interface
```

What to populate at setup time (light seed only, deep ingestion comes later):

1. The project's discipline vocabulary (3 to 8 axes, snake_case). See `~/.claude/skills/research-library/references/disciplines.md`.
2. The project anchor document (call text, spec, kickoff doc), as one row in `knowledge_resources`.
3. Pointers (resource_type `*_pointer`) to known next-session ingestion targets.
4. A NotebookLM project_tag for this project if the user maintains NotebookLM notebooks.

Add a row to `docs/decisions.md` noting the library was initialized and what disciplines were chosen.

The library complements WISC: WISC manages context discipline for one session at a time; the research library is the persistent knowledge spine across all sessions of the project.

---

## Mode B: Session Workflow (Existing WISC Project)

### Starting a session
```
/prime              ← full codebase (first session or after long break)
/prime-[domain]     ← focused start (most sessions — saves tokens)
```

### Planning a feature
```
/plan-feature [name]
```
Creates `specs/[feature].md`. Never skip this for features >1 hour of work.

### Implementing
Open **fresh session** → load only CLAUDE.md + spec → `/execute specs/[feature].md`

### End of session
```
/handoff   → writes docs/handoff.md (under 100 lines, includes dead ends)
/commit    → logs to docs/decisions.md + git commit with Context: if rules changed
```

### Context getting long?
At ~50 messages: run `/handoff`, then start fresh session with `/prime`.

---

## Rules for Sub-Agents (Isolate)

- Use sub-agents for: web search, reading long docs, codebase exploration
- Sub-agents return: 3–5 bullet summary only — never raw content into main context
- Never use sub-agents for: writing code, making decisions, implementation
- Use fast/cheap models for sub-agents (Haiku for research)
- For `.claude/docs/` files: sub-agent reads header block first → loads full doc only if relevant

---

## What to Put Where

| Content | Where |
|---------|-------|
| Stack, architecture, file layout | CLAUDE.md |
| Absolute coding rules | CLAUDE.md |
| Domain-specific patterns + snippets | `.claude/rules/[domain].md` (with paths: frontmatter) |
| Long reference docs / API specs, or pointers to them | `.claude/docs/[topic].md` (sub-agent only, header block required, never empty, wired from CLAUDE.md + /prime + /handoff, gated by `scripts/docs_gate.py`) |
| Feature plan | `specs/[feature].md` |
| Decision history | `docs/decisions.md` |
| Session state | `docs/handoff.md` |
| Source code | `src/` |

---

## Source References

### Original WISC Framework by Cole Medin
- **GitHub:** https://github.com/coleam00/context-engineering-intro/tree/main/use-cases/ai-coding-wisc-framework
- Full folder structure, example rules, docs, and commands live here. Fetch this when setting up a new project for the first time or when the user wants Cole's original templates.

### Harness Engineering Demo by Cole Medin (saved 2026-06-10)
- **GitHub:** https://github.com/coleam00/harness-engineering-demo
- Cole's companion system to WISC, aimed at **brownfield CODING projects** (the demo wraps a FastAPI + Next.js app). Do NOT install it wholesale into writing/manuscript projects — WISC covers those.
- What it adds beyond WISC: a PIV loop (Plan → Implement → Validate) as `/plan`, `/implement`, `/validate`, `/review` commands; **three enforcement hooks** (PostToolUse lint after every edit, a Stop gate that blocks completion until ruff + pytest pass, a PreToolUse security guard denying `.env` access and recursive deletes); an AST-based `codebase_search` MCP server; and a `ralph/` driver that chains headless Claude sessions.
- **When to fetch:** setting up a Python/TS coding project with a real test suite where automated lint/test gates pay off. The hooks pattern is the most transferable piece — it was adapted for prose on 2026-06-10 in the Toughening Mechanism project (`.claude/hooks/style_gate.py` punctuation gate + `lock_guard.py` locked-region guard), which can serve as the worked example for non-code projects.
