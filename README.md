# course-rag

Local, private search over your own course material, exposed to Claude Code through an MCP server.

Download a course from Canvas as a zip, index it with one command, and then ask Claude Code questions about it. Answers point back to the source file and page. Everything except the final answer runs locally and for free.

> **Status:** v0.0.2, a mini-release. It works for my own courses; v1 is still under development.

## How it works

1. **Ingest:** unpack the zip (or add files and folders later), extract text from PDF, PowerPoint and Word files, with page numbers.
2. **Chunk:** one chunk per page (slide or PDF page), so every hit has an exact source page.
3. **Clean:** remove boilerplate that repeats on many pages (headers, footers); OCR the text in images on thin pages (macOS Vision).
4. **Embed:** turn each chunk into a vector with a local embedding model (`qwen3-embedding:0.6b` via Ollama).
5. **Store:** save vectors, text and metadata (course, file, page, document type) in a local JSON index.
6. **Extract:** find book exercises and exam questions (number, points, pages) with rules, no LLM.
7. **Serve:** an MCP server exposes search, page-image, file, exercise and ingest tools, so Claude can retrieve pages and cite them.

## Design choices

<!-- TODO(user): check these sentences against v0.0.2 (JSON index, not ChromaDB; CLI ingest replaces a course, add_material skips files by SHA-256). -->

- **Local-first:** the course material and the index never leave your machine and are never committed to this repo (see `.gitignore`).
- **One collection, metadata filters:** all courses live in one index and are filtered by course code.
- **Idempotent indexing:** chunk ids are derived from course, file, page and chunk number, and files are tracked by SHA-256 hash, so re-running only processes new or changed files.
- **Measured, not guessed:** retrieval quality is evaluated with recall@k on my own test questions, so changes (chunk size, embedding model) can be compared with numbers.

## Roadmap

- [ ] **v1:** ingest, search, MCP server, recall@k evals, tests, CI
- [ ] **v1.5:** a small LangGraph agent and answer-quality evals
- [ ] **v2:** faster vector search in C with OpenMP and SIMD

## Results

Retrieval quality on my own eval questions for one course (DAT575): **recall@5** = share of questions
where an expected page is in the top 5 hits; **MRR** = mean of 1 / rank of the first expected page.
Questions are split into **dev** (used for every decision) and **test** (held out, not used for decisions).

| System | dev r@5 | dev MRR | test r@5 | test MRR |
|---|---|---|---|---|
| v0.0.1 baseline (page chunks, no cleaning) | 0.727 | 0.532 | 0.615 | 0.511 |
| + query instruction + boilerplate removal | 0.730 | 0.516 | – | – |
| **v0.0.2** (+ OCR on image text) | **0.838** | **0.571** | **0.714** | **0.538** |

- Scored questions: dev n = 33 (eval set v2) for the baseline, n = 37 (v3) after; test: n = 13 (v2), n = 14 (v3).
  On the same 13 test questions, r@5 went from 8/13 to 9/13: a small gain, and one question is 0.07.
- What did not help: hybrid search (BM25 + vector, fused with RRF) lowered dev r@5 to 0.68–0.81.
- Weak spots: Swedish questions over English material (0 of 2 test questions found) and multi-hop
  questions that need two pages (one page found, not both).
- Every run is logged in `docs/results.jsonl`; method and error analysis in `docs/experiments.md`.

## Install (planned)

Requires [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com) and Claude Code.

```bash
ollama pull qwen3-embedding:0.6b
uv tool install "git+https://github.com/fritjofbakken/course-rag.git@v0.0.2"
```

## Study sessions

Run Claude Code from a dedicated folder (for example `~/study`), not from your home folder or this repo.
Put a `CLAUDE.md` there so every question is treated as a course question:

```markdown
Questions here are about my courses, even when they do not name a course.
Search the course material with `search_notes` first, before answering from general knowledge.
```

Without it, Claude sometimes answered a course calculation from general knowledge without searching;
with it, it searched 3/3 times (`docs/experiments.md`, T5). Register the MCP server at user scope
(`claude mcp add -s user …`) so it is available in that folder.

## License

MIT, see `LICENSE`.