# course-rag

Local, private search over your own course material, exposed to Claude Code through an MCP server.

Download a course from Canvas as a zip, index it with one command, and then ask Claude Code questions about it. Answers point back to the source file and page. Everything except the final answer runs locally and for free.

> **Status:** work in progress (v1 under development). Not usable yet.

## How it works

1. **Ingest:** unpack the zip, extract text from PDF, PowerPoint and Word files, with page numbers.
2. **Chunk:** split the text into overlapping pieces.
3. **Embed:** turn each chunk into a vector with a local embedding model (via Ollama).
4. **Store:** save vectors, text and metadata (course, file, page) in a local ChromaDB.
5. **Serve:** an MCP server exposes search tools, so Claude Code can retrieve relevant chunks and cite them.

## Design choices

- **Local-first:** the course material and the index never leave your machine and are never committed to this repo (see `.gitignore`).
- **One collection, metadata filters:** all courses live in one index and are filtered by course code.
- **Idempotent indexing:** chunk ids are derived from course, file, page and chunk number, and files are tracked by SHA-256 hash, so re-running only processes new or changed files.
- **Measured, not guessed:** retrieval quality is evaluated with recall@k on my own test questions, so changes (chunk size, embedding model) can be compared with numbers.

## Roadmap

- [ ] **v1:** ingest, search, MCP server, recall@k evals, tests, CI
- [ ] **v1.5:** a small LangGraph agent and answer-quality evals
- [ ] **v2:** faster vector search in C with OpenMP and SIMD

## Results

TODO: recall@5 for the baseline and after one improvement.

## Install (planned)

Requires [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com) and Claude Code.

```bash
ollama pull qwen3-embedding:0.6b
uv tool install "git+https://github.com/fritjofbakken/course-rag.git@v0.1.0"
```

The `v0.1.0` tag does not exist yet.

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

MIT (license file to be added).