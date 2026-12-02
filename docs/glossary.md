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

### Interface / data contract
**Definition (my words):**
**Used in:** 0.1 — every extractor returns a list of `TextUnit` (course, file, text, page or lines).
**Effect:** –
**Related:** extractor registry, chunking

### Extractor registry (registry pattern)
**Definition (my words):**
**Used in:** 0.1 — `EXTRACTORS` in `extract.py` maps `.pdf`, `.docx`, `.cfg`, … to a function (M7).
**Effect:** –
**Related:** interface / data contract

### Orchestration
**Definition (my words):**
**Used in:** 0.1 — `cli.py` runs ingest, then extract, then prints the report; it does no work itself.
**Effect:** –
**Related:** entry point, separation of concerns

### Regression testing
**Definition (my words):**
**Used in:** 0.1 — `tests/test_ingest.py`, `tests/test_extract.py` (21 tests); later run by a hook (0.11) and CI.
**Effect:** –
**Related:** pure function, CI

### Boilerplate
**Definition (my words):**
**Used in:** 0.1f — the footer "DAT575 - Lecture 5 / this lecture used slides from …" on every lecture page.
**Effect:** on thin slides more than half of the extracted text is footer.
**Related:** text extraction, error analysis

## Step 0.2 — chunk

### Chunk
**Definition (my words):**
**Used in:** 0.2 — `Chunk` in `chunk.py`; in Iteration 0 one PDF page or one whole text file.
**Effect:** DAT575: 703 chunks.
**Related:** chunking, embedding

### Chunking
**Definition (my words):**
**Used in:** 0.2 — `make_chunks`: drop empty pages, 1 unit = 1 chunk, cut at 6 000 chars (ITER-0). Improved in Q2, Q3, Q5.
**Effect:** 2 files cut; `Labs/Lab3/read_stats.py` loses ~28 % of its text.
**Related:** chunk, overlap, structure-aware chunking

### Deterministic id
**Definition (my words):**
**Used in:** 0.2 — `chunk_id`: `DAT575:Lectures/myL5-deadlocks.pdf:p20`, built from course + file + location (not the text).
**Effect:** 703 unique ids; the same page gets the same id on every run.
**Related:** idempotent, content hash (S4)

### Metadata
**Definition (my words):**
**Used in:** 0.2 — `course`, `file`, `page` / `line_start`, `line_end` stored with each chunk; later used for citations and filters (Q6).
**Effect:** –
**Related:** citation, metadata filter

## Figures (found in 0.1f, planned in PLAN.md §9.2)

### Page rendering
**Definition (my words):**
**Used in:** F1 (planned) — every PDF page saved as PNG with `pypdfium2`.
**Effect:** –
**Related:** multimodal tool output

### OCR (optical character recognition)
**Definition (my words):**
**Used in:** F3a (planned) — Apple Vision via `ocrmac` on near-empty pages, e.g. myL5 p.20.
**Effect:** –
**Related:** VLM, text extraction

### Vision-language model (VLM)
**Definition (my words):**
**Used in:** F3b (planned) — `qwen2.5vl` via Ollama describes figure slides, on top of OCR.
**Effect:** –
**Related:** OCR, captioning, hallucination

### Multimodal RAG
**Definition (my words):**
**Used in:** §9.2 (planned) — figures become findable (F3) and visible to Claude (F2).
**Effect:** –
**Related:** OCR, VLM, agentic RAG

### Agentic RAG
**Definition (my words):**
**Used in:** F2 (planned, M28) — Claude decides when to call `get_page_image`; also when it calls `search_notes` several times.
**Effect:** –
**Related:** tool design, MCP

### Token budget / context window
**Definition (my words):**
**Used in:** M28 — one slide image costs ~1 000–1 500 tokens vs ~100–200 for a text chunk; measured as context size (§0.3).
**Effect:** –
**Related:** agentic RAG, chunking
