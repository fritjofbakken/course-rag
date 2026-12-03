# Iteration 0 summary (course-rag)

*2026-12-03 · tag `v0.0.1-baseline` (commit `fe0e0bd`) · one course (DAT575, Interconnection Networks).
Unsure points are marked **(unsure)**. No course text or eval-question text is included (public repo).*

## 1. What was built

A local RAG pipeline over a Canvas course export, exposed to Claude Code as an MCP tool.
`zip → ingest → extract → chunk → embed → index.json → search`, plus `eval`, `report` and `serve`.

| File | Lines | Purpose |
|---|---|---|
| `ingest.py` | 161 | Unzip a Canvas export safely (zip-slip checks, staging folder + swap), keep supported file types, strip the common path prefix |
| `extract.py` | 85 | Text per PDF page (pypdf), whole text/code files, docx paragraphs; registry of extractors by extension |
| `chunk.py` | 55 | 1 PDF page = 1 chunk, 1 text file = 1 chunk; deterministic ids; cut at 6 000 chars |
| `embed.py` | 69 | `Embedder` protocol; Ollama `qwen3-embedding:0.6b` (1024 dims), one call per chunk; fake embedder for tests |
| `index.py` | 51 | One `index.json` for all courses; replaces one course at a time; refuses to mix models |
| `search.py` | 51 | Exact (brute-force) cosine similarity in a Python loop, full sort, optional course filter |
| `evals.py` | 92 | recall@k, MRR, p95 latency, context size, per question type |
| `runlog.py` | 66 | Every ingest/eval run appended to `docs/results.jsonl` with git commit and a dirty flag |
| `report.py` | 116 | Tables vs the baseline (speedup ×, quality in percentage points); `--times` per stage; `--markdown` |
| `server.py` | 99 | MCP server (SDK 2.3.0, stdio): one tool `search_notes(query, course, k)`, read-only hint, course enum |
| `cli.py` | 229 | `course-rag ingest | search | eval | report | serve` (thin dispatcher) |
| `config.py` | 43 | Data paths (`~/.course-rag`, overridable for tests) |
| `scripts/inspect_embeddings.py` | 104 | Learning tool: nearest neighbours, word/chunk pairs, 2D PCA plot |

Tests: **68 passing** (~0.7 s), 10 files, ~570 lines, no network or Ollama needed. A Claude Code
PostToolUse hook runs `pytest` after every file edit made by Claude. The user registered the MCP server
for all folders (`claude mcp add --scope user`). The private eval set (12 questions) and the index live
outside the repo.

## 2. Deviations from PLAN.md and decisions

- **M23** kept the more careful ingest (safety checks, staging) instead of a minimal one: "naive" means a reasonable baseline.
- **M24** stored paths without the export's long prefix (readable citations). **M25** extraction in its own module.
- **M26** ChromaDB removed from dependencies (unused; one JSON file is the naive store).
- **M27** MCP server registered with user scope (available while studying in any folder).
- **M28** figures: plan a text flag + a separate `get_page_image` tool; OCR before a vision model.
- **M29** eval questions: candidates read directly from the material (not via search, to avoid evaluation bias), then rewritten by the user.
- **M30** order after the baseline changed to quality first (see §6).
- Added beyond the plan: `report --times` (time per stage, share, speedup); MCP errors as `ToolError` so Claude can see and correct them; returned course text wrapped in `<course_text>` tags (prompt-injection boundary); an `inspect` dependency group (numpy, matplotlib) kept out of the product.
- A CLI refactor changed argument errors from exit code 2 to 1 (minor, disclosed).

## 3. Baseline numbers (MacBook Pro, Apple silicon)

| Ingest | unzip | extract | chunk | embed | store | total | index | peak mem |
|---|---|---|---|---|---|---|---|---|
| seconds | 0.07 | 2.50 | 0.00 | **33.4 (92 %)** | 0.20 | 36.2 | 10.1 MB, 703 chunks | 111 MB |

34 files → 687 PDF pages + text/code files → 703 chunks (2 cut at 6 000 chars). Total text ≈ 71k tokens.

| Eval (n=12) | r@1 | r@3 | r@5 | r@10 | MRR | query median / p95 | context (top 5) |
|---|---|---|---|---|---|---|---|
| all | 0.25 | 0.67 | **0.83** | 1.00 | **0.47** | 77.6 / 84.2 ms | 2 620 chars ≈ 655 tokens |

Query time split (one warm search): load index ~45 ms, embed query ~40 ms, search ~40 ms.
Noise: identical code gave embed 33.4–35.2 s and query 70.9–77.6 ms; quality numbers were identical.
With 12 questions, one question = 8 percentage points.

## 4. Findings

**Surprises.** Recall is good but ranking is weak: the right page is always in the top 10, often not in
the top 3. Embedding (running the model), not vector comparison, takes 92 % of ingest time.

**Eval misses.** q03 (rank 8): many pages on the same topic, top 8 within 0.07 cosine; the key content is a
formula that extracts as garbage; other pages may also be correct answers (golden set possibly too narrow).
q04 (rank 6): vocabulary mismatch (the question's wording differs from the slide's); a near-duplicate slide
won (cosine 0.827 between the two); a repeated footer is about a third of a short slide's text.
q12 (figure question) was found only because the question repeats the slide title.

**0.10, Claude using the tool (4 sessions, Sonnet 4.6).** Claude called the tool on its own, often 2–3
times with English keyword queries (the description's hints were followed). In-course answers checked
against the index were correct, and several combined two sources correctly. Problems seen:
- Cited the slide number printed in the text instead of the PDF page (e.g. "p.53" for PDF p.50).
- True claims left uncited (retrieved, but not cited).
- Said "not in the course material" twice without calling the tool (the answer was right).
- Query wording decides success: "template code" missed the lab's routing template (a LaTeX template
  ranked first, 0.474); "routing function template" found it (0.746).
- After the misses, Claude left the tool and ran `find` over the whole home folder (the session was started
  in `~`, where read-only commands are auto-approved). It listed file names, incl. other courses; it read
  only the course copy of the file.
- Rules shown only in a figure: Claude guessed a lab's routing rules from a name and said so.
- On request it wrote complete solutions to graded lab tasks (the lab requires declaring AI use).

**0.13, inside the embeddings.** Unrelated phrases still score ~0.42 (anisotropy), so scores only mean
something relative to each other. Single words are unreliable ("deadlock"–"banana" 0.59 vs
"deadlock"–"dödläge" 0.62; "deadlock"–"livelock" 0.79, surface similarity). Neighbours come mostly from
the same file (shared headers). Identical scores for consecutive slides suggest duplicated animation pages
**(unsure)**. PCA: 2 dims keep 18.7 % of the variance, 20 dims 50 %, 149 dims 90 %; labs, code and the exam
cluster, lectures spread out.

**Hook experiment.** Reversing the sort order (every answer wrong) broke only 3 of 66 tests, all in one
file; the eval would have caught it. With tests already red, the hook blamed an unrelated README edit
("failed after this edit") and repeated ~600 tokens per edit.

## 5. Known problems and technical debt

- Dense-only retrieval: weak on exact names (files, functions) and on wording; no keyword search.
- Boilerplate (slide footers, lab page headers) in every chunk; near-duplicate slides compete.
- Figures and formulas invisible to search; no image access for Claude.
- Page numbers: printed slide numbers differ from PDF pages (D18); Claude sometimes cites the printed one.
- Canvas course pages (incl. the course schedule) are in `viewer/course-data.js` and not indexed;
  assignment deadlines are empty in the export (only the Canvas iCal feed has them).
- Index loaded on every search and every MCP call (~45 ms); course list for the MCP enum read once at
  start-up (a new course needs a server restart).
- One Ollama call per chunk (slow ingest); pure-Python search (fine at 703 chunks, not at scale).
- Unit tests check parts, not end-to-end ranking; the MCP server test checks hit count, not order.
- Fragile: the eval set is small (12) and possibly too strict; `course-data.js` is Canvas's internal
  format; the embedding model is referenced by name, not by digest (a silent model update would change
  vectors) **(unsure how often Ollama updates a tag)**.

## 6. Recommendation for the next 3 iterations

1. **Q1, query instruction** for qwen3-embedding (documents unchanged). One line; targets wording
   sensitivity (q04, the template miss). Cheap first run of the iteration method.
2. **S1, batch embedding.** Not for its own sake: Q12 and Q2 need a re-ingest per try (36 s each now).
3. **Q10, cross-encoder reranking of the top 30–50.** The baseline shows a ranking problem (r@10 1.00,
   MRR 0.47); a reranker reads question and page together. Cost: a heavy dependency (PyTorch, ~GB) and
   more latency per query (estimate 200–500 ms) **(unsure on Apple silicon)**.

Then Q12 (automatic boilerplate removal). Grow the eval set to 25–40 questions before trusting small gains.
**(Unsure)** whether hybrid BM25 search (Q9) should move before Q10, given how often exact names failed.

## 7. Open questions

1. Q9 (BM25 hybrid) before or after Q10 (reranking)?
2. Should the golden set accept several correct pages (q03, q04), and who decides, without evaluation bias?
3. Policy for graded lab questions (hints first vs. full solutions)?
4. Add `list_files` / `get_page` / `get_page_image` tools now, to keep Claude inside the tool?
5. Reranker on Apple silicon: PyTorch vs. a lighter runtime?
6. Is a long-context baseline (all ~71k tokens in context) worth measuring against RAG for one course?
