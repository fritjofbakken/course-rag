---
description: Run one lab-style iteration (prediction, one change, measure, error analysis)
---
Iteration: $ARGUMENTS

Read the task's spec in `PLAN.md` (Now/Next) or `docs/plan/backlog.md`. One step per turn; wait for my OK
before code. Follow the checklist (verbatim from `docs/plan/reference.md` §9):

**How to run one iteration (checklist, same every time):**
1. `git status` is clean; the previous run is committed.
2. Claude Code explains the concept and names the English term(s); new terms go into the glossary.
3. You write the *prediction* in `docs/experiments.md` (what changes, by how much, why).
4. Claude Code makes the ONE change, behind a config flag where practical, so before and after can
   both be run; tests stay green.
5. Measure: `course-rag ingest …` (if indexing changed) and
   `course-rag eval DAT575 --iteration <ID> --label "<what>"`.
6. `course-rag report` → before / after / Δ (speedup or percentage points).
7. *Error analysis:* read 3–5 misses; one line each in the journal.
8. *Explain:* 1–2 sentences on why; glossary entries updated with the measured effect.
9. Claude Code asks two term questions; then **the user** commits (code + `docs/results.jsonl` +
   journal). Claude Code never commits (CLAUDE.md); it suggests the files and a message.
