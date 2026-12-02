# Glossary

Terms used in this project, defined in my own words (PLAN.md §0.5).
Claude Code adds new terms with an empty definition; I write the definition myself.

Template:

```markdown
### Term
**Definition (my words):**
**Used in:**
**Effect:**
**Related:**
```

---

## Step 0.0 — setup

### Spec-driven development
**Definition (my words):**
**Used in:** 0.0 — `PLAN.md` is the spec Claude Code follows.
**Effect:** –
**Related:** context file, harness engineering

### Context file
**Definition (my words):**
**Used in:** 0.0 — `CLAUDE.md` is read by Claude Code at the start of every session.
**Effect:** –
**Related:** spec-driven development

## Step 0.1 — ingest + extract

### Ingestion
**Definition (my words):**
**Used in:** 0.1 — `ingest.py`, `course-rag ingest DAT575 <zip>`.
**Effect:** DAT575: 34 of 48 files selected (32 MB of 2.5 GB), 0.3 s.
**Related:** text extraction, pipeline

### Text extraction
**Definition (my words):**
**Used in:** 0.1 — `extract.py` (not written yet).
**Effect:** –
**Related:** ingestion, chunking

### Zip slip
**Definition (my words):**
**Used in:** 0.1 — `is_safe_member` and the `resolve()` check in `ingest.py`.
**Effect:** –
**Related:** defense in depth

### Stdout vs stderr
**Definition (my words):**
**Used in:** 0.1 — the ingest report goes to stderr; later the MCP server uses stdout for the protocol.
**Effect:** –
**Related:** MCP stdio transport

### Entry point
**Definition (my words):**
**Used in:** 0.1 — `[project.scripts] course-rag = "course_rag.cli:main"` in `pyproject.toml`.
**Effect:** –
**Related:** CLI, argument parsing

### Pure function
**Definition (my words):**
**Used in:** 0.1 — `is_supported`, `is_safe_member`, `common_dir_prefix`.
**Effect:** –
**Related:** unit test

### Idempotent
**Definition (my words):**
**Used in:** 0.1 — re-running ingest replaces the course folder (staging + swap), same result every time.
**Effect:** –
**Related:** staging, S4 (incremental re-ingest)
