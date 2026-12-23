# Backlog: specs for later tasks and the tracks after v1

Moved verbatim from PLAN.md §9 and §12 (2026-12-03). Status lives only in PLAN.md §2.

### Eval track (E)

- **E1 eval set v2 (M33):** ~30 questions; several correct pages allowed per question. Judge with
  *pooling*: the top-10 hits of all runs so far, judged without knowing which run produced which hit.
  Freeze and version the set (its sha256 is already in every eval record); a dev/test split once ≥ 30.
  New baseline row on v2 (`--iteration 0 --label baseline-v2`).
  *Terms:* pooling, relevance judgement, dev/test split, test-set contamination.
- **E2 eval set v3 (M41, together with F0+):** all pending additions in ONE new version: ≥ 5 figure
  questions (dev figure n ≥ 10) and anything else pending. New questions are split dev/test with the
  M36 rule (stratified by source, seed 575); existing test questions never move. One new baseline
  (`--iteration 0 --label baseline-v3`). With ~10 figure questions one question = 10 pp: write the
  prediction first and read small changes carefully.

### Speed track (S)

| # | Change | Metric | Must? | Concept / interview question |
|---|---|---|---|---|
| S1 | Batch embeddings: `ollama.embed(input=[...])` with 32–64 chunks per call; try 2–3 batch sizes | ingest embed time | must | batching · *Why is one call with 64 inputs faster than 64 calls?* |
| S2 | Vectorized search with NumPy (normalize once, one matrix–vector product, `argpartition` for top-k) | query latency | must | vectorization, brute-force kNN · *What does `argpartition` save over a full sort?* |
| S3 | Vectors in a binary `.npy` file, metadata in JSON/JSONL | index load time, size | nice | serialization · *Why is binary faster to load than JSON?* |
| S4 | Incremental re-ingest: `manifest.json` with SHA-256 per file (read in 1 MiB blocks); skip unchanged, rebuild changed, drop removed | second-run time | must | content hashing, idempotency · *How do you avoid re-embedding unchanged files?* |
| S5 | Chroma `PersistentClient` (cosine set explicitly, metadata without `None`, deterministic ids + `upsert`) vs our NumPy search | query latency, code size, features | **(user decides)** | ANN / HNSW, vector databases · *When is approximate search worth it?* (at ~1 000 chunks brute force may win; a valid result) |
| S6 | Server loads the index once at startup; reloads when index.json changes (mtime) and sends `notifications/tools/list_changed` so the course enum updates without a restart | tool-call latency | must | server lifecycle · *What should a server do once vs per request?* · list_changed notification |

### Quality track (Q)

| # | Change | Metric | Must? | Concept / interview question |
|---|---|---|---|---|
| Q1 | qwen3 query prefix `Instruct: {task}\nQuery:{query}` (documents stay raw) | recall@k | must | asymmetric embeddings · *Why do queries and documents get different prefixes?* |
| Q2 | Split long pages and files into windows (start ~400 words; code ~60–100 lines) | recall@k | must | chunking · *What goes wrong with chunks that are too big or too small?* |
| Q3 | Overlap between windows (~10–15 %) | recall@k | nice | overlap · *Why overlap chunks, and what does it cost?* |
| Q4 | Header in the embedded text: `[DAT575 · Lectures/myL3-routing.pdf · p.12]` | recall@k | nice | contextual chunk headers · *How can metadata help retrieval?* |
| Q5 | Code-aware chunks (cut at blank lines / functions) + tool `get_page` / `get_lines` so Claude can read the whole page or file | recall on lab questions; answer quality by eye | must | structure-aware chunking, tool design · *How do you retrieve code differently from text?* |
| Q6 | `doc_type` metadata (lecture / lab / exam) + optional filter in `search_notes` | recall on exam questions | nice | metadata filtering · *Pre-filter vs post-filter?* |
| Q7 | Compare models: `embeddinggemma` (query `task: search result \| query: {q}`, document `title: {title or "none"} \| text: {text}`, 2048-token limit) and `bge-m3` (no prefix) | recall + ingest time | nice | model selection, embedding dimensions · *How do you choose an embedding model?* |
| Q8 | `pypdfium2` vs `pypdf` | extraction quality, extract time, recall | nice | data quality · *Garbage in, garbage out: how do you check extraction?* |
| Q9 | Hybrid search: BM25 keyword search (e.g. `rank-bm25` or own implementation) + vector search, merged with Reciprocal Rank Fusion (RRF) | recall@k, especially on exact terms (`MESI`, file and function names) | must; **BM25 must also index the OCR text (F3a, M41)**: exact labels in figures | sparse vs dense retrieval, rank fusion · *Why does pure vector search miss exact identifiers?* |
| Q10 | Rerank the top 30–50 hits with a local cross-encoder (e.g. `BAAI/bge-reranker-v2-m3` via `sentence-transformers`) | recall@1/3, MRR, added latency; runtime decided at start (D20): sentence-transformers with MPS vs a lighter ONNX runtime, latency measured on the Mac | recommended | bi-encoder vs cross-encoder · *Why rerank a small candidate set instead of everything?* |
| Q11 | *Multi-query retrieval*: `search_notes` accepts several phrasings (written by Claude), searches each, merges with RRF | recall@k on paraphrased questions | **proposed (user decides)** | query reformulation · *Why search with several phrasings?* |
| Q12 | Remove boilerplate: lines repeated on most pages of a file (slide footers such as "DAT575 - Lecture 3 this lecture used slides from …", bare page numbers) are detected automatically per file and dropped before embedding (kept in the stored text) | recall@k, MRR (q04 is the motivating miss) | must | boilerplate removal, semantic dilution · *Why does repeated text hurt every chunk?* |
| Q13 | Index Canvas pages from `viewer/course-data.js` (pages only: course schedule, contact hours, …; HTML → text). Stored under their own path `Canvas/pages/<title>` so Claude and the user can tell them from lecture files. Skip `discussion_topics` (other students' posts). The format is Canvas's internal viewer data: on any parse problem, warn and skip, never crash | answers to course-info questions ("when is the lab 4 deadline?" if the schedule says it) | must | semi-structured data, HTML to text · *How do you ingest data whose format you don't control?* |
| Q14 | Animation pages (user idea, 2026-12-05, from F3a): consecutive PDF pages with the same title (myL7 p.17–21, myL6 p.4–8) compete for the same queries. **Audit first** (~15 min, like F0): how many pages are in such groups, and how many eval misses have one ranked above the answer (so far q19, q46)? Only then choose: (A) merge a group into one chunk at ingest (citations become page ranges, affects `get_page_image` and eval), or (B) collapse a group to its best hit at search time. Related to Q10, which attacks the same cause (right words, not the answer) | audit counts; then r@5/MRR on affected questions | **proposed (user decides)**, after the audit | near-duplicate detection, result diversification · *Why can near-identical chunks crowd out the answer?* |
| Q15 | Image fetch on figure hits (user idea, 2026-12-06, from the F3a hand check: q19 used OCR bit values without the image). (A) Hypothesis: name `get_page_image` explicitly in the OCR sentence instead of "fetch the image"; measure with repeated runs (behaviour is probabilistic). (B) Deterministic: `search_notes` attaches the image for the top `figure: likely` hit (cost: tokens on every figure search) | image fetched when needed / unneeded images, over ≥ 3 runs per prompt | **proposed (user decides)** | instruction following, deterministic vs probabilistic control · *When must a behaviour live in code instead of in the prompt?* |

**User prediction for Q2 (2026-12-02, move to `docs/experiments.md` at 0.12):** a page that is
about something else except for ONE sentence that answers the question exactly will get a low
cosine, because the whole page becomes one vector. Demo (qwen3, query "What causes deadlock in
wormhole routing?", one answering sentence inside unrelated filler): 104 chars 0.896 → 652 chars
0.660 → 1 748 chars 0.628 → 4 488 chars 0.623 → 8 872 chars 0.565 (*semantic dilution*). Lecture
pages are short (~359 chars), so expect the gain mostly on lab PDFs (~2 000 chars/page) and code
files (up to 6 000). Exact wording is also what Q9 (BM25) catches.

**User observation (0.5, 2026-12-02), the opposite case:** `search "What is a topology?"` ranks
`myL1-intro-basicnetwork.pdf` p.30 first (0.597). The slide is a title ("Topology") + a map and a
4×4 mesh as images; the extracted text is only footer + "Topology" + node numbers. A chunk that is
almost only the keyword points straight at the query but explains nothing. Candidates: F2/F3
(image visible / described), Q2 variant (merge very short slides with neighbours), Q10 (a
cross-encoder judges whether the text actually answers). Eval (0.7) decides whether this counts
as a miss.

Quality order: see §3. The eval set grows first (E1, M33; E2, M41).

Later, beyond v1: query rewriting, contextual retrieval, OCR — same method.

### Track T — tool behaviour (how Claude uses `search_notes`; findings from 0.10)

- **T1 output format:** each hit shows "PDF page N" explicitly plus a `cite as: <file> p.N` line;
  keep the `<course_text>` boundary. (0.10: Claude cited printed slide numbers, D18.)
- **T2 description rules:** always search before saying something is not in the material; cite every
  claim taken from a hit; the graded-lab rule (M32). The user writes the wording.
- **T3 tools `get_page(course, file, page)` and `list_files(course)`,** so Claude stays inside the tool
  (0.10: it ran `find` over `~` after three missed searches). Built on `pages.py` from F1; `get_page_image` comes first (F2, M41).
- **T4 tool-use scenario eval:** ~10 scripted prompts (in scope, out of scope, not in the material,
  citation check, graded lab), scored by hand: called the tool? correct citation? correct refusal?
  Logged in `docs/experiments.md`.
- **T5 safe setup:** run study sessions from a dedicated folder, not `~` (optionally a
  `.claude/settings.json` that allows only `search_notes`); document it in the README.
- *Terms:* tool design, scope / least privilege, scenario eval, grounding, citation accuracy.

### 9.2 Figures track (F): text that only exists as images

Found in 0.1f: many slides are figures (diagrams, labelled networks, formulas as pixels). `pypdf`
only sees the title, so these pages cannot be found by search and Claude cannot read them. The
problem has two halves: **finding** the page (search) and **understanding** it (answering).

| # | Change | Metric | Must? | Concept / interview question |
|---|---|---|---|---|
| F0 | ✅ done (2026-12-03): 239/687 near-empty pages (< 50 chars after footer removal); 3 of 7 dev misses are figure pages (q22, q46, q50) | share of near-empty pages; figure-caused misses | done | data quality audit · *How do you find out what your extractor misses?* |
| F0+ | The user labels a **random sample of 30 near-empty pages** (fixed seed, sample list recorded so it can be repeated): valuable text yes/no. Replaces the "~40 %" guess. Done together with E2 (eval v3) | share with valuable text; figure n ≥ 10 in dev | must (cheap, ~20 min) | sampling · *How do you estimate a share without labelling everything?* |
| F1 | Render pages with `pypdfium2` **on demand** (1024 px for display, 2× for OCR), cached in `~/.course-rag/pages/<course>/<file sha256>/p<N>.png`; shared `pages.py` (lookup + validation, also used by T3) | ms/page cold vs cached, MB on disk | must for F2/F3a/F4 | page rendering, caching · *Why keep the original page image next to the text?* |
| F2 | **Option B (M28, M41):** `search_notes` marks thin pages `figure: likely` in the hit header, computed from the **original** extracted text (before OCR); new tool `get_page_image(course, file, page)` returns MCP image content (`mcp.server.mcpserver.Image`). **First check:** does Claude Code pass the image to the model? If not, fallback: return the cached PNG path and Claude reads it with its file tool. Scenario test: 4 figure + 2 text prompts. The user writes both descriptions | tool used on ≥ 4/4 figure prompts, ≤ 1 unneeded; ~1 000 image tokens per call; answers correct (by hand) | must (before the exam period) | agentic RAG, multimodal tool output, image tokens · *Why let the LLM decide when to fetch an image?* |
| F2b | **Option C, as a measured iteration if Claude misses images too often:** `search_notes` attaches the image automatically, but only for near-empty pages (F0 threshold). Compare with F2 | same as F2 | nice | adaptive retrieval · *Automatic vs model-driven context: what does each cost?* |
| F3a | OCR on thin pages (< 100 chars after boilerplate) behind `OcrEngine` (ocrmac default, rapidocr fallback, M39); OCR text added to the embedded text **and** shown, marked `[OCR text, may contain errors]`; `normalize()` must also ignore spaces/punctuation (rapidocr writes "DAT575-Lecture6"); OCR cached per page. Later also indexed by BM25 (Q9) | figure r@5/MRR (0.40; prediction first, ~10 questions so 1 question = 10 pp), total r@5 not below 0.76, ingest time | must *(cut if late)* | OCR · *How do you retrieve information that is only in images?* |
| F3b | **VLM captions, search only** (measured experiment, after Q10 or after v1): a local VLM (`qwen2.5vl` via Ollama) writes a short description that is embedded but **never shown**. Spot-check 20 captions for hallucinations | figure r@5, total r@5 (false hits from invented words), s/page | nice (user learning goal) | VLM captioning, hallucination · *Why not show a generated caption as an answer?* |
| F4 | Track A UI: show the slide image next to each hit and in exam mode (uses F1) | – (UX) | Track A | – |

Order: see §3. F2b only if needed. F3b also feeds Track C (local VLM inference cost). Rationale for
OCR before a VLM: it is fast and does not invent text, which fits accuracy as priority 1; the VLM must
then prove what it adds, and its captions are never shown as answers (M41).

**F3b, the VLM part, is a learning goal of its own (user, 2026-12-02).** Plan it lab-style:
1. One page by hand: `ollama pull qwen2.5vl` (7B fits in 24 GB) and send p.20 of myL5 with a short
   prompt ("Describe this lecture slide for search: title, what the figure shows, all labels and
   formulas"). Read the output. Concepts: VLM, vision encoder, image tokens, prompt for captioning.
2. Compare with the F3a OCR text on the same 5 figure pages: what does the VLM add, what does it
   get wrong?
3. Run on all near-empty pages only; measure seconds per page, memory, and recall on the figure
   questions for OCR only vs OCR + VLM.
4. Optional (Track C): a smaller or more quantized model; speed vs caption quality.
Watch out: a VLM can invent labels that are not on the slide (hallucination). The caption is
stored marked as generated (`source: "vlm"`), and answers still cite the page image.

## 12. After v1: tracks and skill map

Each track is built lab-style (§0.2): a naive baseline, then one measured change at a time. Do one
track at a time. Accuracy stays priority 1 in every track.

### Track A — study app (UI)
- **Idea (2026-12-02): a study folder with its own CLAUDE.md** (e.g. `~/studier/CLAUDE.md`): study rules
  instead of developer rules: answer in Swedish, cite file and page, hints before solutions for graded
  labs, one check question at the end. The folder a session starts in decides which rules apply
  (context engineering). Cheap: no code, can be done any time.
Inspired by the earlier "Tentaplugg HT26" page: per course browse lectures, labs and exams; topics;
exercises with hints and solutions; flashcards with spaced repetition; exam mode; progress.
- **Who does what:** Claude Code builds the frontend (the user already knows UI work). The user owns
  the API design and the data model, and checks accuracy.
- **Architecture:** FastAPI backend that reuses `search.py` and the same index; a frontend on top.
- **Content generation without an API:** Claude (Pro plan) generates exercises, flashcards and
  summaries **through MCP tools** (`save_exercise`, `save_flashcards`) that write JSON to
  `~/.course-rag/study/<course>/`. The app only reads and shows them. Every item stores its source
  (file, page) so it can be checked. Option: generation by a local LLM inside the app, compared with
  Claude on the same items. Option: MCP Apps (an MCP extension where a tool returns interactive UI
  inside the conversation) as an experiment (D14).
- **Figures:** every hit and every exam-mode page shows the rendered slide image from F1 (§9.2),
  so figures are visible even where the text extraction missed them.
- **Steps:** UI-0 read-only browse → UI-1 instant search (no LLM) → UI-2 exercises/flashcards
  generated by Claude → UI-3 exam mode + progress → UI-4 a dashboard view of Track G
  (today, this week, priorities).
- **Measure:** response time, share of generated items with a valid source, share the user marks
  correct.
- **Learn:** REST API design, FastAPI, Pydantic models, Docker / docker compose.

### Track A — server-side tools for the study app (A1–A8, decided 2026-12-16)

The study app "Plugg" (a Claude artifact) calls `course-notes` from the Claude desktop app. Today it
keeps hard-coded copies (exam questions, book exercises), sees only one exam, probes for courses with
a test search and reads pages as images to get text. Goal: move that responsibility into the MCP
server. D14 (UI approach) is still open; in practice the app is an artifact + MCP today.

**Principle: course-neutral.** No code, tool description, parameter or file-name convention names a
specific course or its topics; courses are discovered from the index. DAT575 / DAT575-bok stay as
reference data (the eval set), never in code. Examples in docstrings are fine.

**Each step:** user's prediction → code → test in `tests/test_server.py` → `uv run pytest` → restart
the server → one try from Claude Code. The user writes every tool description (Claude leaves a TODO
saying what it should cover: when to use, what it returns, course text is data). List tools answer
with JSON; errors are a `ToolError` with one sentence the user can read.

- **A1 (P3)** `course: str` in every tool, checked against the index at call time (not a `Literal`
  built at start-up). Unknown → "No course 'X' in the index. Available: A, B". Course-neutral
  `search_notes` description. Eval on dev before/after must be unchanged (regression test).
- **A2 (P3)** `list_courses()`, read-only: code, files, pages, chunks (+ last ingest once stored:
  propose where).
- **A3 (P3)** `list_files(course)`, read-only: file, format, pages (or lines), sha256, folder. Content
  type (lecture/exam/lab/book) is K16/D5: propose, do not guess in code. (= T3)
- **A4 (P3)** `get_page_text(course, file, page)`, read-only: page text, OCR marked as in
  `search_notes`, a `cite as:` line. (= T3)
- **A5 (after v1)** `list_exercises(course)`: reads `~/.course-rag/exercises/<course>.json` and returns
  the fields as they are; missing file → empty list. **Note:** the JSON itself carries `file` (written
  by the extraction script), so the server never guesses the book's file name.
  **Done 2026-12-17 (v0, heuristics, no LLM):** `exercises.py` runs at every ingest (CLI and
  add_material) on files with doc_type book or exam (`doctype.py`, from the path; K16 in part) and
  writes the JSON itself, so no script is needed. Also built: `list_files` (A3 in part: no format/folder
  fields), `exam_weights` (K4 in part: per exam and question, no topic), `mark_reviewed`,
  `edit_exercise` (corrections survive a new ingest; K12 in part: questions, sub-tasks, points,
  answer pages, no grade limits). **Limits:** only known formats ("C.N Title." book exercises;
  "Question N" / "QN." exams); Inspera exports ("1 DC1") and code-labelled items ("SOF1") give 0
  with a note; solutions that are not marked and do not end at the points stay in the text
  (`solution_in_text: true`, low confidence). Splitting with an LLM = Track B.
- **Topic per exam question** (for `exam_weights` per topic): embed each question and match it
  against the course's doc_type lecture pages; measure against the user's own labels first.
- **doc_type `workshop`** (8 DAT278 files are "other" today), if exercises are ever read from them.
- **Next for exercises, in this order (user, 2026-12-17; after REL-0):**
  1. **Inspera exports with rules:** "N CODE" item headers ("1 DC1"), "(5 pts)", "Maximum marks: 5".
     Machine-generated, so very regular: rules fit better than a model. Today the two newest DAT278
     exams give 0 questions. Measure: questions and points vs the cover's max points.
  2. **Exercises per topic / lecture (embeddings):** match each exam question (and later each item)
     against the course's doc_type lecture pages, so the app can show "lecture 4: these exam questions
     and worked examples"; also gives `exam_weights` per topic. No LLM, no new dependency. Measure
     against the user's own labels of ~20 questions.
  3. **`worked_example` and `what_if` kinds with rules:** "N.M Worked example: ..." sections (title,
     text, pages; ~11 in the DAT278 compendium) and "What if…?" boxes (31). Generic patterns, no course
     names.
  4. **A9 "Generate questions (grounded)":** a button in the app: choose an area (a lecture from
     `list_files`, a search term, a compendium chapter) and a number. The server gives the source pages
     (`search_notes` / `get_page_text`, A4); Claude in the app (`sample`, Pro login, no API key) writes
     N questions ONLY from those pages as JSON {question, answer, source file + page, quote, difficulty};
     new writing tool `save_generated(course, items)` checks that every quote really is on its page
     (like K20) and refuses the rest; saved as `kind: "generated"`, `reviewed: false`, marked
     "AI-generated", never mixed with real exam questions and not counted in `exam_weights`. Review with
     `mark_reviewed` / `edit_exercise`. Measure: share with a valid quote, share the user marks good,
     duplicates. Alternative generator (local model via Ollama) = a Track B experiment.
- **A6 (after v1)** `add_material(course, path)`, writing: a path on the Mac, never file content;
  types = `SUPPORTED_EXTENSIONS` + `.zip`; resolve the path (symlinks) and refuse anything outside
  `~`; keep the zip-slip check; a max size. Pitfall: `ingest_zip` removes files missing from the new
  zip; adding a file must not delete material (test it). SHA-256 per file, same hash → skip
  (idempotent). Background job (one thread + an in-memory job table) answers with a `job_id` at once;
  the job dies if the Claude app closes. Needs **S4** first (else the whole index is rebuilt). Same
  code path as `course-rag ingest`; logged in `results.jsonl`; eval r@5/MRR before/after.
- **A7 (after v1)** `ingest_status(job_id)`: `{state, pages_done, pages_total, error}`.
- **A8 (after v1)** `remove_file(course, file)`, destructive: the file and its chunks.
- **All writing tools:** atomic index write (temp file + `os.replace`, under a lock; a search never
  reads a half-written index; test an interrupted write). Reload on mtime change = K5, merged into S6.
- **Later (backlog):** `archive_course` / `unarchive_course` / `remove_course` (flag in a small
  `~/.course-rag/courses.json` next to the index, so archiving never rewrites `index.json`);
  `get_exam` (K12); `save_state` / `load_state` (K15); `get_calendar` (K11); `get_toc(course, file)`,
  source type and chapter per chunk (K16), per-file page offset / `slide_to_page` (K17, D18),
  `verify_citation` (K20); a generic exercise-extraction script (today: one book, `OFFSET = 27`).
- *Terms:* background job, job id, idempotent, atomic write, race condition.
- **Exam extraction fixes (found 2026-12-17, DAT278 diagnosis):**
  - "max points not found on the cover page" on all 5 questions of the 18 Jan 2025 exam
    (`DAT278_DIT056_250118_Solution.pdf`) → all `confidence: low`. Diagnose first: how does that cover
    page state the max points (a `MAX_POINTS` pattern that is missing, or not on page 1)?
  - Titles for exams without topic headings (21 Aug 2025, "Q2. (5 pts) What is ..."): today the rest of
    the header line is the title only if ≤ 60 chars, so most get `title: null` ("Fråga N" in the app)
    and a few get a short first sentence as title. Options: the section heading above ("Section 2: CPU
    and HW optimizations"), or an honest null everywhere in that format. **(user decides)**

### Track B (v1.5) — answer evals, tracing, agent
- **LLM fallback (local model) for exercise extraction:** for files where the rules in `exercises.py`
  give 0 items (e.g. Inspera exports) or low confidence (solution in the text). The model proposes the
  split; the server checks that every text is really on its page (like K20) before saving, and the
  items start as `reviewed: false`. Measure precision/recall against hand-labelled exams.
- **B0 baseline:** plain Python loop: retrieve → prompt a local LLM (Ollama) → answer with
  citations. No framework.
- **B1 answer evals:** ~20 questions with reference answers. Metrics: faithfulness (no claims
  outside the sources), answer correctness, citation correctness. LLM-as-judge with a local model,
  checked against the user's own labels (does the judge agree with you?). Implement the metrics
  minimally first; then optionally compare with RAGAS or DeepEval concepts.
- **B2 tracing:** instrument with OpenTelemetry GenAI conventions and view traces in a
  self-hosted Langfuse (Docker) or Arize Phoenix: latency, tokens and inputs per step.
- **B3 agent:** tool calling (search, get_page, list_courses), query rewriting, re-query when hits
  are weak. Then rebuild in LangGraph (D16) and compare with B0 on B1 metrics: does the framework
  improve answers, or only structure?
- **B4 guardrails:** answer "I don't know" when retrieval scores are low; prompt-injection test cases.
  Note (0.13): embedding scores are anisotropic (~0.42 for unrelated text), so no absolute "not found"
  threshold without calibration; prefer reranker scores (Q10).
- **Measure:** faithfulness, correctness, time to first token, tokens per answer.

- **B5 long-context baseline (M34, after v1):** DAT575 as text is ~71k tokens and fits in one
  context window. Run the eval questions with all text in context (e.g. `claude -p`) and compare answer
  correctness, tokens per question (~71k vs ~3k) and time with our RAG. Expected: long context wins on
  text questions for one course; RAG wins on cost, scale (several courses do not fit) and control.
  Measure: correctness, citations, tokens per question.

### Track C (v2) — inference and HPC
- **C1 search kernel in C:** baseline = the NumPy search from S2 → scalar C (`ctypes`) → OpenMP over
  chunks → **NEON** SIMD over dimensions (Apple Silicon is ARM, not AVX; `brew install libomp`,
  compile with `-Xpreprocessor -fopenmp -lomp`) → float16/int8 quantization and its recall loss.
  Roofline argument (bytes per query vs memory bandwidth), thread scaling, and a synthetic index of
  ~1 M vectors to show effects the course index is too small for.
- **C2 local LLM inference:** for one model, measure tokens/s, time to first token and memory at
  different quantization levels (e.g. Q4 / Q8 / FP16) in Ollama or llama.cpp, and in MLX; relate
  decode speed to memory bandwidth (roofline again); concurrent requests. Use the B1 answer evals
  to measure the accuracy cost of quantization — speed and accuracy in one table.
- **Concepts to explain:** prefill vs decode, KV cache, quantization, batching / continuous
  batching, speculative decoding, why vLLM exists (needs NVIDIA GPUs, D15).

### Track W — AI-assisted development / workflow (was Track D; small parts now, continuous)
The way the project is built is itself a skill ("harness engineering", "spec-driven development":
`PLAN.md` is the spec, `CLAUDE.md` the rules).
- **W1 (done in 0.11):** a Claude Code hook that runs `uv run pytest -q` after file edits, so broken code
  is caught immediately.
- **W2:** a "clean reviewer" subagent that reviews the diff before each tag.
- **W3:** a project skill / slash command for the lab template (prediction → change → eval →
  report → error analysis).
- **W4:** a short README section "How this was built with AI": the workflow, and what the user
  verified himself.
- **Learn:** context engineering, permissions, why small steps and review matter.

### Track V (v3) — lecture videos (was Track E; idea)
One video first. `ffmpeg` → audio → smallest local Whisper model (`mlx-whisper` or `whisper.cpp`) →
read the transcript → bigger model if needed (time vs accuracy on technical terms) → chunks with
`t_start/t_end` → same index; citations like "Lecture-4.mp4 23:10".

### Track G — course brain: schedule, deadlines, briefings, priorities
Goal: the tool knows *when* things happen, not only *what* the courses contain. It tells the user
"you have a submission today", "tomorrow's lab is about X — read these slides, watch this part of
the lecture", and helps prioritise across courses. Accuracy first: dates come from structured
sources, never from an LLM guessing.

- **Data sources (structured, no LLM):**
  - **Canvas calendar iCal feed** (Calendar → Calendar Feed): events and assignment due dates from
    all Canvas courses in one URL. To Do items are not included.
  - **TimeEdit subscription link** (Chalmers schedule): lectures, labs, rooms, changes.
  - **The course index** (v1): links each event to the right slides, lab PDFs and later video
    timestamps (Track V).
  - Optional: a Canvas API token for assignment descriptions, points and submission status, if
    Chalmers allows students to create tokens (D19, user checks).
  - The feed URLs (and any e-mail app password) are personal secrets: stored in
    `~/.course-rag/config.toml`, never in git, file mode `chmod 600`; `course-rag doctor` warns if
    the file is readable by others.
- **Steps (lab-style):**
  - **G0 baseline (no code, do it now):** subscribe to both feeds in the phone calendar with alerts.
    This is what the tool must beat, and it already helps during the exam period.
  - **G1 sync + tools:** `course-rag sync-calendar` downloads and parses the ICS feeds into
    `~/.course-rag/calendar.json`; idempotent; MCP tools `get_deadlines(days)` and
    `get_schedule(days)`. Correctness details: expand recurring events (`RRULE`) with
    `recurring-ical-events` on top of `icalendar`; convert every time to `Europe/Stockholm` (DST);
    deduplicate events that appear in both Canvas and TimeEdit (same title + start time). Tests
    with small self-made `.ics` fixtures, including a DST change and a recurring event.
  - **G2 briefing:** `course-rag brief --tomorrow`: for each event and deadline, search the index
    with its title and attach the top sources (slides, lab PDF, later video timestamps).
    Deterministic, retrieval only. Measure: share of linked sources the user marks relevant.
  - **G3 notifications:** a local scheduled job (macOS `launchd`, e.g. 07:00) runs sync + brief and
    sends it. Free channels: e-mail via SMTP (app password) or push to the phone via ntfy. No SMS
    by default (costs money). ntfy topics on the public server are readable by anyone who knows the
    name: use a long random topic and send titles and times only, no course text. Known limit:
    `launchd` only runs when the Mac is awake (a missed run runs at wake-up). Measure: delivered on
    time, nothing missed compared with G0.
  - **G4 priorities:** a transparent score per task (days to deadline, weight/points, estimated
    hours, exam proximity, done or not) → ranked list; MCP tool `get_priorities`. Claude explains
    the list; the score is rules, not an LLM. Measure: does the user agree with the top 3?
  - **G5 Claude-written brief (optional):** Claude writes a friendlier morning brief from the G1–G4
    tools. Cloud scheduled tasks cannot reach the local index, so run Claude Code headless
    (`claude -p`) from the same `launchd` job with the Pro login; it uses Pro quota, so keep it
    optional. Compare with the deterministic brief.
- **Concepts:** iCalendar (ICS), RRULE / recurring events, timezone handling (DST), deduplication,
  sync / polling, idempotency, scheduling (cron, launchd), push notifications, structured vs
  unstructured data, tool design, proactive agents, heuristic scoring.

### Ingest via UI and app tools (after v1)

Source: `MCP-ideer.md` (2026-12-16, written while building the study app; the K numbers come from
there, K1–K11 from that README). Nothing here is built now.

**Candidates for P3 (still need the user's OK to move into the task table):**
- **S4** incremental re-ingest with SHA-256 (see the Speed track); `remove` when a file is replaced.
- **Source type per chunk (K16):** `doc_type` = lecture / book / lab / exam, set at ingest; citations
  read "book p. 213" and `search_notes` can filter on it. Measure r@5 and MRR on dev before/after
  adding a large book (it can crowd lectures out of the top 5).
- **Reload the course list after ingest (K5):** read courses from the index on each call (or
  `reload_index()`), so a new course shows without restarting the Claude app.
- K13 (`list_files`) and K14 (`get_page_text`) are the same as **T3**.

**After v1:**
- **`add_material(course, path, doc_type)` / `ingest_status(job_id)` / `remove_file(course, file)`**
  (replaces K1). The UI sends a *path* on the Mac, not the file content (content would go via the
  platform/cloud, max 16 MiB). The RAG copies to an inbox, checks SHA-256, skips duplicates, chunks,
  embeds and sets the source type. Runs as a **background job** that answers at once with a job id
  (a long stdio call would time out). The new index replaces the old one **atomically** (write a
  temp file, then rename), so a crash never leaves a half-written index. Write tools are not marked
  read-only, so the Claude app asks for confirmation.
- **K3** `list_exercises(course)` · **K4** `exam_weights(course)` over all exams ·
  **K7** `get_priorities(course)` by rules, not an LLM (= G4) · **K8** `save_flashcards` with a source
  per card · **K9** `log_attempt` / `get_weak_spots` · **K10** week and lecture as metadata at ingest ·
  **K11** `get_calendar(course)` from Canvas iCal (= G) · **K12** `get_exam(course, file)`: a structured
  exam (questions, sub-tasks, answer text, page) extracted once at ingest.
- **K15** `save_state` / `load_state`, or a study log as a sqlite file next to the index (the app's
  localStorage stays on one machine only) · **K17** `slide_to_page(course, lecture, slide)` ·
  **K18** `list_courses()` with file count and last ingest · **K20** `verify_citation(course, file,
  page, quote)`: is the quote on that page (groundedness).
- *Terms:* background job, job id, atomic write, idempotency, source type / metadata filtering,
  groundedness.

#### Temporary solutions (2026-12-16) to replace
- **DAT575-bok as a separate course** → K16 source type per chunk + a measured experiment: the book
  inside DAT575 (predict r@5 / MRR on dev first).
- **`scripts/book_exercises.py` one-off + JSON in `~/.course-rag/exercises/`** → K3 `list_exercises`
  MCP tool; the app should fetch the exercises, not store copies.
- **Hard-coded `OFFSET = 27`** (printed page → PDF page) → per-file offset detection (D18, K17
  `slide_to_page`).
- **Lost hyphens in exercise text** ("deadlock-free" → "deadlockfree" at a line break) (low priority).
- **Manual index backup (`index.json.bak`)** → atomic write of `index.json` (pair with S4).
- **Restart of the Claude app after ingest** → K5.
- **The same file in two courses goes unnoticed** (the book was added to DAT575 while it was
  already in DAT575-bok; dev r@5 0.838 → 0.784) → `add_material` warns when a file with the same SHA-256
  already exists in another course.
