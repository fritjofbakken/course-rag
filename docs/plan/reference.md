# Reference: method, measurement, architecture, decisions, research

Moved verbatim from PLAN.md (2026-12-03); section numbers kept. Decisions are append-only.

## 0. How we work (read first)

This is a **learning project**. The owner is an MSc student in High-Performance Computer Systems who
is new to writing production code. The goal is a working project he **understands and can explain
in an interview**, and practice in using AI tools well — not just working code.

### 0.1 Roles and pace

- **Claude Code may write the code**, including core logic. For every piece: explain above all
  **what it is for** (its role in the pipeline), then what it does and why, name the key concept in
  English, and name the trade-off.
- **Pace: one small step at a time.** At most one file or ~60 lines of new code per turn. Before
  writing, say in 2–3 sentences what you will do and wait for OK. After the step, explain it and
  **stop**. If a task is bigger, propose a split first. Never continue to the next step on your own.
- After each step, **ask the user to explain it back in 2–3 sentences**; say what was missing.
- **The user writes these himself:** eval questions, MCP tool descriptions (you may review), the
  **prediction** before each iteration, and the one-line explanation of each result.
- **If something is unclear or not covered here, ask. Do not assume.**
- Chat in Swedish with important terms in English. **Always name the canonical English term** for
  what we are doing (e.g. "Q9: *hybrid search* = BM25 + vector search, merged with *Reciprocal Rank
  Fusion*"), using the names in the RAG strategy map (§9.1) and the glossary (§14), so the user
  always knows the industry name of the technique. Code, comments, commits, README and this file
  are in English.
- **Glossary habit (`docs/glossary.md`):** whenever a new term appears (in a step, an iteration or
  an explanation), Claude Code adds it to `docs/glossary.md` with an empty definition and then
  **asks the user to write the definition in his own words** (1–2 sentences) plus where in the
  project it was used and, when available, the measured effect. Claude Code may correct the
  definition but never writes it for him. See §0.5.

### 0.2 The method: lab-style iterations (core idea of this plan)

We build like a Chalmers lab (DAT400 / DAT105): **first the simplest version that works end to end
— slow and naive on purpose — then improve one thing at a time and measure every change.**
Understanding the whole chain first makes it clear what each optimization actually does, and every
improvement gives a number (a speedup or a recall gain) that goes into the README.

Rules:
1. **Iteration 0 is deliberately naive, but not a strawman.** It should be a version a reasonable
   beginner would write, with a real trade-off, so the later improvement shows a fair, measurable
   difference (M23). No optimization, no "while we are at it" features. If a better approach is
   obvious, write it down as a later iteration instead of doing it now.
2. **Mark the simplifications in the code** with a comment that points forward, e.g.
   `# ITER-0: one Ollama call per chunk (slow on purpose). Batched in S1.`
   so that the code itself shows the path from simple to fast.
3. **Every iteration changes ONE thing** and follows the same lab template:
   - *Goal* — what we want to improve (speed, quality, robustness).
   - *Prediction* — the user writes what he expects and why (before running).
   - *Change* — the single code change.
   - *Measure* — same command, same data, same eval set as the previous row.
   - *Result* — before / after / Δ (recorded automatically, §0.4).
   - *Error analysis* — read 3–5 questions that are still missed (or got worse) and say why:
     wrong chunk boundary, bad extraction, vocabulary mismatch, wrong file type… This is where most
     of the learning happens; it usually suggests the next iteration.
   - *Explain* — the user says in 1–2 sentences why it got better (or not). A non-improvement is a
     valid result: keep the simpler version and write down why.
4. **No iteration without a baseline number.** Measure first, then change.
5. **Every iteration names its concept** (the "Concept" column in §9) and the interview question it
   answers, e.g. S2 → "Why is vectorized search faster than a loop?". Before starting, Claude Code
   explains the concept briefly; after it, the user explains it back.
6. **Accuracy first, then speed.** Correct, cited answers are priority 1 (§1). The Q track also
   teaches more AI per hour; at ~1 000 chunks most speed gains are small in absolute terms. Do the
   *must* S items, then favour Q.

### 0.3 How we measure

**Speed** (like DAT400):
- `time.perf_counter()`. Warm up once (the first Ollama call loads the model — *cold vs warm* is
  itself worth noting), repeat ≥ 5 times, report the **median** (and p95 for query latency).
- Same machine, on power, Ollama already running, no other heavy programs.
- Ingest reports time per stage: extract, chunk, embed, store, total. Query reports: embed query,
  search, total.
- **Speedup** = old / new. **Improvement** = (old − new) / old × 100 %.

**Quality:**
- **recall@k** (k = 1, 3, 5, 10): share of eval questions where a correct source is among the top k.
- **MRR**: mean of 1/rank of the first correct hit.
- Report quality changes in **percentage points** (recall 0.60 → 0.72 = +12 pp), not percent.
- **Fixed eval set:** if questions are added, re-run the current best version first so the
  comparison is fair (new baseline row).
- Extraction quality: chars per page, number of empty pages, and reading a few pages by eye.

**Also measured on every run:**
- **Context size:** characters (and an estimate of tokens, chars / 4) that `search_notes` returns
  per call — median over the eval questions. More context costs Claude Pro quota and can make
  answers worse; this links chunk size (Q2) to answer quality.
- **Resources:** index size on disk; peak memory of the process (`resource.getrusage`) — useful
  for v2.

### 0.4 How measurements are stored (automatic)

Goal: every measured run is saved without the user doing anything, so progress over versions can
be seen later. Decided in M19.

- **Every `course-rag ingest` and `course-rag eval` run appends one line** (JSON Lines) to
  `docs/results.jsonl` in the repo. Numbers only — never course text or question text.
  ```json
  {"run_id": "2026-12-03T18:40:12Z-ab12cd3", "kind": "eval", "iteration": "S1", "label": "batch=64",
   "git_commit": "ab12cd3", "git_dirty": false, "version": "0.1.0", "course": "DAT575",
   "config": {"model": "qwen3-embedding:0.6b", "prefix_version": 0, "chunking": "page",
              "chunk_words": null, "overlap": 0, "store": "json", "search": "python-loop", "batch_size": 1},
   "eval_set": {"n": 10, "sha256": "…"},
   "metrics": {"recall@1": 0.40, "recall@3": 0.60, "recall@5": 0.70, "recall@10": 0.80, "mrr": 0.52,
               "query_ms_median": 180, "query_ms_p95": 230, "context_chars_median": 5200},
   "machine": {"platform": "macOS-arm64", "python": "3.12"}}
  ```
  Ingest lines hold stage timings, chunk count, empty pages, index size and peak memory instead.
- **Filled in automatically:** time, git commit and *dirty* flag (`git rev-parse`, `git status
  --porcelain`), version (`importlib.metadata` / `git describe --tags --always`), the config in
  use, and a SHA-256 of the eval file so runs are only compared on the same eval set.
- **Optional flags:** `--iteration S1 --label "batch=64"`. Without them the commit identifies the run.
- **Per-question details stay private:** ranks and the question text go to
  `~/.course-rag/runs/<run_id>.json` (used for error analysis).
- **Saving = normal git commits.** The result line for commit X is committed with the next commit.
  A run on uncommitted code is still saved but marked `git_dirty: true`; the report shows it with
  a warning.
- **`course-rag report`** reads `docs/results.jsonl` and prints a table: each run vs the baseline
  and vs the previous run with the same eval set, speedups and percentage-point changes.
  `--markdown` prints a table to paste into the README. Later option: `--plot` writes a PNG chart
  of recall and latency over runs (matplotlib) for the README.
- **`docs/experiments.md` is the lab journal** written by the user: per iteration the prediction,
  the explanation and the error-analysis notes. The numbers come from `course-rag report`; only the
  thinking is written by hand.
- Tests and CI must not touch the real file: the path comes from config and can be overridden with
  the env var `COURSE_RAG_RESULTS`; tests point it to `tmp_path`.
- Why plain JSONL and not an experiment tracker: no account, no server, readable in git diffs.
  MLflow (local) or Weights & Biases (cloud account) are later options if the number of runs grows.

### 0.5 Glossary and term practice

Goal: never know *how* to do something without knowing what it is *called* (interviews ask by name).

- `docs/glossary.md` is committed (own words, no course text). One entry per term:
  ```markdown
  ### Hybrid search
  **Definition (my words):** …
  **Used in:** Q9 — BM25 + vector search merged with Reciprocal Rank Fusion.
  **Effect:** recall@5 0.70 → 0.82 (+12 pp).
  **Related:** BM25, dense retrieval, RRF
  ```
- Practise both directions: *term → explanation* ("What is parent-document retrieval?") and
  *explanation → term* ("What is it called when you search small chunks but return the whole
  page?"). At the end of each iteration Claude Code asks two such questions about that iteration's
  terms.
- Later the glossary can become flashcards with spaced repetition in the Track A study app.
- The list in §14 is the index of expected terms; `docs/glossary.md` is where the user's own
  definitions live.

### 0.6 Suggested additions to `CLAUDE.md` (the user pastes these)

`CLAUDE.md` already has a "Working pace" section. Add only the lines that are missing there (read
`PLAN.md` first; English terms; glossary; term questions). Do not duplicate the pace rules.

```markdown
## Working pace and learning
- Read PLAN.md before every task. Work in ONE small step: max one file or ~60 lines per turn.
- Before writing code, say in 2-3 sentences what you will do and wait for my OK. After the step,
  explain it and STOP. Never continue to the next step on your own.
- Always name the canonical English term for what we do (see PLAN.md §9.1 and §14).
- When a new term appears, add it to docs/glossary.md and ask me to write the definition in my own
  words. Do not write it for me.
- At the end of each iteration, ask me two term questions (term -> explanation, explanation -> term).
```

---

## 2. Hard constraints

1. **Everything free.** Claude Pro only, **no API**. `ANTHROPIC_API_KEY` must never be set (shell,
   VS Code `claudeCode.environmentVariables`, `.env`). The answer is written by Claude Code;
   everything else runs locally.
2. **Course material, indexes and real eval questions never go to GitHub.** Data lives outside the
   repo (§5). Tests use self-made fixtures only.
3. **Licenses:** repo is MIT. No PyMuPDF (AGPL-3.0). PDF: `pypdf` (BSD-3) or `pypdfium2`
   (Apache-2.0 / BSD-3).
4. **MCP Python SDK v2:** `FastMCP` was renamed `MCPServer`; the old `mcp.server.fastmcp` import is
   gone. Do not copy v1 / FastMCP examples. The separate `fastmcp` package is not used. Check the
   installed version's README for the exact import.
5. **stdio MCP server: never write to stdout** (`print()` breaks the protocol). Log to stderr.
6. **Shareable:** friends install with
   `uv tool install "git+https://github.com/fritjofbakken/course-rag.git@vX.Y.Z"`.
7. **Hardware:** MacBook Pro M4 Pro, 24 GB, macOS (ARM64). CI runs on Linux.

---

## 4. Architecture

```
indexing (once per course)
Canvas zip ─► select files ─► extract text ─► chunk ─► embed (Ollama) ─► store ─► index on disk
query time
User ─► Claude Code (MCP host) ─tool call─► course-rag serve (MCP server, stdio)
                                              ├─ embed query (Ollama)
                                              ├─ search the index (top-k by cosine)
                                              └─ return chunks + source (file, page / lines)
        Claude Code writes the answer with citations ◄─┘
```

The **shape** stays the same in every iteration; only the inside of each box gets better. In
Iteration 0 the store is a plain JSON file and search is a Python loop. Later the same boxes become
batched, vectorized, incremental and (maybe) Chroma.

Roles to be able to explain: **Ollama** = text → vector (no answers in v1). **Store/search** = keeps
vectors + text + metadata and finds nearest neighbours. **MCP server** = our code answering tool
calls. **Claude Code** = MCP host; its model decides when to call tools and writes the answer.

---

## 5. Data layout (outside the repo)

```
~/.course-rag/                 # override with env var COURSE_RAG_HOME
├── zips/                      # downloaded Canvas zips (M14)
├── courses/DAT575/            # extracted files (only supported types)
├── index/                     # Iteration 0: index.json; later .npy or Chroma
├── evals/DAT575.jsonl         # real eval questions, private (M15)
└── runs/<run_id>.json         # per-question eval details, private (§0.4)
```

## 6. Repo layout

Start with few files and split only when a file gets hard to read. Expected by the end of v1:

```
src/course_rag/  config.py  ingest.py  extract.py  chunk.py  embed.py  index.py  search.py  evals.py  runlog.py  server.py  cli.py
scripts/         inspect_embeddings.py   (learning tool, step 0.13)
tests/           test_*.py  fixtures/ (tiny self-made files)
docs/            results.jsonl (automatic, committed)  experiments.md (lab journal, by the user)
                 glossary.md (terms in the user's own words, committed)
```

---

## 7. Decisions made

Decisions say *what* and *why*. The order of work lives only in §3; where older decisions
(M30, M35, M39) state an order, §3 overrides them.

| # | Date | Decision | Why |
|---|---|---|---|
| M1 | 2026-12-01 | Python + uv, `uv init --package` | one tool for deps, lockfile, packaging |
| M2 | 2026-12-01 | Ollama + `qwen3-embedding:0.6b` as first embedder | free, local, multilingual, code-aware |
| M4 | 2026-12-01 | One index for all courses, `course` in metadata | add courses without code changes |
| M7 | 2026-12-01 | Extractor registry: extension → function | a new format = one new function |
| M8 | 2026-12-01 | Lab code/config files are indexed as text | labs matter as much as lectures |
| M9 | 2026-12-01 | Videos, VM images, viewer files skipped in v1 | no text; 98 % of the bytes |
| M10 | 2026-12-01 | Claude Code writes code; user explains back, writes evals, descriptions, predictions | principles over typing |
| M11 | 2026-12-01 | Retrieval evals use no LLM | free, fast, reproducible |
| M12 | 2026-12-01 | We compute embeddings ourselves | control over query/document prefixes |
| M13 | 2026-12-01 | `PLAN.md` is the source of truth; the claude.ai doc is a Swedish guide that follows it | |
| M14 | 2026-12-01 | Zips in `~/.course-rag/zips/` | `courses/` only holds extracted files |
| M15 | 2026-12-01 | Real evals private; small synthetic eval in repo for CI | questions may quote course text |
| M16 | 2026-12-01 | `CLAUDE.md` committed; personal notes in `CLAUDE.local.md` | shows the AI-assisted workflow |
| M17 | 2026-12-01 | `PLAN.md` not committed | user: local only (confirm if wrong) |
| M18 | 2026-12-01 | **Lab-style iterations:** naive end-to-end first, then one measured change at a time | understanding + measurable gains (§0.2) |
| M19 | 2026-12-01 | Every ingest/eval run appends to `docs/results.jsonl` (committed, numbers only); per-question details private in `~/.course-rag/runs/` | progress over versions without manual saving; visible to employers (§0.4) |
| M20 | 2026-12-01 | Each iteration ends with error analysis, names its concept; an embedding-inspection step after the baseline; quality track before optional speed items | focus on learning AI concepts, not only numbers |
| M21 | 2026-12-02 | Direction: accuracy first; v1 then tracks A–E; hybrid search (Q9) is a v1 must; timeline P1–P4 | job-market research (§1, §12) and user priorities |
| M22 | 2026-12-02 | Glossary habit: `docs/glossary.md` with the user's own definitions; term questions after each iteration | know every technique by its industry name (§0.5) |
| M23 | 2026-12-01 | Keep everything in the existing `ingest.py` (staging + swap, zip-slip checks, course-code check, block copy); "naive" means a reasonable baseline, not an artificially bad one | user has invested time understanding it; no S/Q iteration measures unpacking; fair comparisons only |
| M24 | 2026-12-01 | Stored file paths strip the common prefix, e.g. `Lectures/myL3-routing.pdf` (was D6) | readable citations; works for other export layouts |
| M25 | 2026-12-01 | Extraction lives in its own `extract.py` | ingest reads file names, extract reads content: two responsibilities; Q8 then touches one file |
| M26 | 2026-12-01 | `chromadb` removed from dependencies; re-add only if S5 is done | not used in Iteration 0; keeps installs small |
| M27 | 2026-12-02 | MCP server registered with `--scope user` (was D9) | the tool works from any folder while studying; Claude only calls it when the question is about courses |
| M28 | 2026-12-02 | Figures: option B — text-only search with a `figure_likely` flag + separate `get_page_image` tool; option C (automatic image on thin pages) only as a measured iteration (F2b); OCR first for search (F3a), a local VLM on top as a measured experiment and learning goal (F3b) | cheap in context, Claude decides; teaches agentic RAG and tool design; OCR does not invent text (accuracy first), the VLM must prove what it adds |
| M29 | 2026-12-02 | Eval questions: Claude proposes candidates read directly from the material (not via search, to avoid evaluation bias) with verified pages; the user rewrites every question in his own words and adjusts the expected pages | realistic questions, independent ground truth, less time than writing from scratch |
| M30 | 2026-12-02 | *(superseded by M35)* Order after the baseline: biggest expected gains first, quality before speed. P1: Q1 (one-line query instruction) → S1 (batching; makes the many re-ingests of Q12/Q2 fast) → Q10 (reranking: recall@10 is 1.00 but MRR 0.47, so the right page is found but ranked low) → Q12 (boilerplate, new). P2: more eval questions → Q13 (Canvas pages, new). S2 (NumPy) moved to P3: search is ~40 ms of ~78 ms per query | the user wants quality first; the baseline shows a ranking problem, not a recall problem; with 12 questions one question = 8 pp, so the eval set must grow before small gains can be trusted |
| M31 | 2026-12-03 | Q9 (hybrid BM25) before Q10 (reranking) | real use showed exact names and wording fail with dense-only retrieval (a template file missed at 0.474); BM25 is light, reranking is heavy (PyTorch) |
| M32 | 2026-12-03 | Graded labs: explanations and hints first; a full solution only if the user explicitly asks, with a reminder that AI use must be declared. In `CLAUDE.md` and in the `search_notes` description (T2) | the tool wrote three graded lab solutions in 0.10; the lab requires declaring AI use and that every member can explain all code |
| M33 | 2026-12-03 | Grow the eval set to ~30 questions (E1) before Q1 | with 12 questions one question = 8 pp; the golden set was possibly too narrow (q03, q04) |
| M34 | 2026-12-03 | Long-context baseline is a Track B experiment after v1 (all ~71k tokens in context vs RAG, same questions: correctness, citations, tokens) | for one course long context may answer better; RAG must justify itself on cost, scale and control |
| M35 | 2026-12-03 | *(order now kept in §3)* New order after the baseline (§9), replaces M30: before 2026-12-18 E1 → F0 → Q1 → S1 → T1–T2 → Q12 → Q9; 2027-01-14 → 01-24 T3 → Q10 → S6 → S2 → S4 → Q2 → Q5 → release | measurement first (E1, then F0 on eval v2), then cheap quality and tool-behaviour fixes; the heavy reranker last; S2 after S6 because it is also the Track C baseline |
| M36 | 2026-12-03 | Eval set v2 (45 questions) has a fixed dev/test split stored in the file (`"split"`): 32 dev / 13 test, stratified by `source` (~25 % test, at least 1 per source with ≥ 2 questions; seed 575). All iteration decisions use **dev only**; test is run once, at release. Multi-hop questions have `"match": "all"`; eval reports recall both with all and with any expected page. Graded-lab questions are marked `"graded_lab": true` for reuse in T4 | split before any decision on v2, so the test set is not overfitted; `all` and `any` show whether one or both pages are found |
| M37 | 2026-12-03 | Q1 kept: query instruction version 1 (model-card text) is the default for eval, search and the MCP server; version 2 (own domain text) rejected | dev r@5 0.73 → 0.79, MRR 0.53 → 0.54 at zero cost (no re-ingest, same latency); per question 7 better / 7 worse, so the gain may be noise: re-check after Q12/Q9 and on the test split at release |
| M38 | 2026-12-03 | S1: document embedding batched, default batch size 32 | embed 35.9 s (batch 1) → 27.6 s (batch 32), 1.30× (1.21× vs the baseline run); 8/32/64 within noise (±2 s): ~12 ms/chunk was per-call overhead, the remaining ~39 ms/chunk is model compute (compute-bound, Amdahl) |
| M39 | 2026-12-03 | (1) Q12 in variant A: remove boilerplate only from pages that keep ≥ 100 chars of real text (`MIN_REMAINING`); title-only/figure slides keep their footer as a length normalizer. (2) F3a (OCR) moves before Q9. (3) OCR behind a swappable `OcrEngine` interface (like `Embedder`); a pilot compares `ocrmac` (Mac only, Apple Vision) and `rapidocr-onnxruntime` (Mac/Windows/Linux, pip only) on ~10 near-empty pages before choosing the default. (4) Later rule: footer removed when page text + OCR text ≥ 100 chars | Q12 (remove everywhere) made title-only slides magnets: dev r@5 0.79 → 0.61, MRR 0.54 → 0.40, 53 % of top-5 hits < 100 chars (18 % before). OCR attacks the cause (239 near-empty pages); the interface keeps the project usable on Windows/Linux. **Revisit:** the 100-char threshold, the engine choice, and whether OCR text should also be shown to Claude |
| M40 | 2026-12-03 | Q12-A kept: `ingest --boilerplate` defaults to 1 (min_remaining 100) | dev r@5 0.79 = Q1, MRR 0.54 → 0.55; per question 7 better / 5 worse (q04 4 → 1, the motivating miss); recovers the full Q12 loss (r@5 0.61). Gain within noise; kept as the cleaner base for OCR. Re-measure Q12-A on top of OCR (M39) |
| M41 | 2026-12-03 | Figures: split *find the page* (OCR, later VLM captions) from *show the page* (`get_page_image`). OCR text is embedded **and** shown to Claude, marked `[OCR text, may contain errors]`; VLM captions are search-only, never shown. `figure: likely` is computed from the original extracted text (before OCR), so the flag survives F3a. Thin page = < 100 chars after boilerplate removal (one rule, shared with Q12-A). Images rendered on demand at 1024 px (~1 050 image tokens), cached under the file's SHA-256; OCR renders at 2×. Fallback if Claude Code does not pass MCP image content to the model: `get_page_image` returns the cached PNG path and Claude reads it with its file tool (tested first in F2). `get_page_image` and T3's `get_page` share `pages.py` but stay separate tools. Eval changes are batched into one new version (v3): new questions split dev/test with the M36 rule, existing test questions never move | seeing the slide matters most for studying (user); 3 of 7 dev misses are figure pages (q22, q46, q50); OCR does not invent text, a VLM can; an image costs ~10× the tokens of text, so Claude fetches it only when needed; one eval version = one baseline |
| M43 | 2026-12-05 | F3a kept: `ingest --ocr` defaults to 1 (ocrmac on a Mac, rapidocr elsewhere; no engine installed → warning, ingest continues without OCR). `--boilerplate 2` (clean footers after OCR, M39 rule 4) rejected for now; default stays 1 | dev r@5 0.73 → 0.84, MRR 0.52 → 0.57, figure r@5 0.33 → 0.89; OCR cold 52 s, cached 0.1 s, embed +8 s (more tokens). Cost: q19 1 → 9 (figure pages p.18–19 outrank the explaining p.17, see Q14). Boilerplate 2: r@5 0.81, MRR 0.52; short OCR pages (title ×2 + labels, just over 100 chars) became magnets as in Q12. **Revisit:** title dedupe in OCR text; Q14; Q10 |
| M42 | 2026-12-03 | Plan split: PLAN.md (short: goal, task table, Now/Next, DoD) + `docs/plan/` (progress, backlog, reference) are committed; personal notes in git-ignored `docs/plan/private.md`. Replaces M17 | a short plan is easier to keep current (long-running-agent pattern); nothing lost: text moved verbatim |
| M44 | 2026-12-06 | Q9 rejected as default: hybrid search (own BM25 over page text + OCR, RRF k 60, top-50 lists) stays behind `search/eval --hybrid 1` and `--bm25-weight` (default `--hybrid 0`); the MCP server stays vector only | dev r@5: vector 0.84, hybrid 0.73 (w 1.0), best 0.81 (w 0.5); MRR best +0.008 (noise). Exact terms 0.83 → 1.00 at w 1.0, but Swedish/typo/figure questions lose (vocabulary mismatch, OCR junk, one fixed weight for every query). Tokenizer bug (å/ä/ö) found and fixed on the way. **Revisit:** more exact-name eval questions (user); Q10 reranking as the query-aware alternative |
| M45 | 2026-12-16 | The test split (eval set v3) is run once, in REL-0, for the CV and reported in the README; before v0.1.0 the user writes eval set v4 as a fresh, untouched test set | M36 says the test split is run once, at release; REL-0 is that release for v3, so v0.1.0 needs new questions that no decision has seen |

Former M3 (Chroma), M5 (upsert ids) and M6 (SHA-256 manifest) are no longer starting points; they
are now later iterations (S4, S5) that must earn their place with numbers.

---

## 9. Iterations after the baseline

Pick in roughly this order. **Must** = needed for v1; the rest are good if time allows. For each:
Claude Code explains the concept; the user writes the prediction; Claude Code makes the one change;
measure (saved automatically); the user explains and does the error analysis. If time is short,
do the Q "must" items before the S "nice" items (§0.2 rule 6).

The last column is the concept the iteration teaches and an interview question it answers.

**Order:** see §3 "Now / Next / Later" (the only place that defines it). Constraint kept from M35:
S2 comes right after S6; it is also the baseline for Track C (C1).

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

### 9.1 RAG strategy map (reference)

The common names of advanced RAG strategies and where each one lives in this project. Use these
names. With MCP, Claude Code already acts as a simple *agentic RAG* loop: it can call
`search_notes` several times, rephrase the query and fetch a whole page.

| Strategy (English term) | What it is | In this project | Status |
|---|---|---|---|
| *Reranking* | a slower, more precise model (cross-encoder) re-scores the top hits | Q10 | v1, recommended |
| *Hybrid search* | sparse (BM25 keyword) + dense (vector) retrieval, merged with RRF | Q9 | v1, must |
| *Agentic RAG* | the LLM decides when and how to search, and repeats | MCP tools (v1); B3 with a local LLM | v1 partly, Track B |
| *Knowledge graph RAG (GraphRAG)* | entities and relations stored as a graph and traversed | – | skipped: high cost, little gain at this size |
| *Contextual retrieval* | each chunk gets a short description of its context before embedding | Q4 (simple header); full LLM-written version in Track B | v1 simple, Track B full |
| *Query expansion* | the query is extended with synonyms / related terms | Claude via MCP; Track B | later |
| *Multi-query retrieval* | several rephrasings are searched and fused (RRF) | Q11 | proposed |
| *Context-aware / structure-aware chunking* | split by structure (headings, functions), not fixed size | Q2, Q5 | v1 |
| *Late chunking* | embed the whole document at token level, then pool per chunk | – | skipped: needs token-level embeddings, Ollama does not expose them |
| *Hierarchical RAG / parent-document retrieval* | search small chunks, return the larger parent (page, file); metadata filters | Q5 (`get_page`), Q6 (`doc_type`) | v1 |
| *Self-reflective RAG (Self-RAG, corrective RAG)* | the LLM grades the retrieved context and retries if weak | B3–B4 | Track B |
| *Fine-tuned embeddings* | train the embedding model on own data | – | later if ever: ~40 eval questions are too few (overfitting) |
| *HyDE* (Hypothetical Document Embeddings) | the LLM writes a hypothetical answer; search with that | Track B | later |
| *Citation verification* | check automatically that each cited source supports the claim | Track B (B1/B4) | later, supports accuracy (priority 1) |

---

## 11. Open decisions

| # | Question | Options | Recommendation | Who |
|---|---|---|---|---|
| D2 | PDF extractor | `pypdf` / `pypdfium2` | start with `pypdf`; compare in Q8 | evals |
| D3 | Keep Chroma? | own NumPy index only / switch to Chroma in S5 | decide after S5 numbers | **user** |
| D5 | `doc_type` detection (Q6) | folder names + keywords (`exam`, `tenta`, `withanswers`) / `course.toml` override | folder + keywords; the DAT575 exam has no "exam" in its name | user |
| D12 | Duplicate files (same content, two paths) | index once / both | look when a second course is ingested | later |
| D13 | Swedish questions over English slides | multilingual embeddings / translate query | measure with the Swedish eval questions | evals |
| D14 | Track A UI approach | FastAPI backend + frontend built by Claude Code / Streamlit / MCP Apps (UI inside Claude) | FastAPI + frontend; try MCP Apps as an experiment | **user** |
| D15 | GPU access for inference experiments (vLLM needs NVIDIA GPUs) | Mac only (Ollama, llama.cpp, MLX) / a Chalmers GPU cluster if available to students | Mac first; ask Chalmers | **user** |
| D17 | Slides where the content is an image (found in 0.1f: myL5 p.20 gives only the title; labels and formula are pixels). The user says there are **many** such figures in the slides | see the figures track §9.2 (F0–F4) | do F0 (measure) right after the baseline; F1–F2 are cheap and help answers at once; F3a (OCR) is the default fix for search, F3b (VLM) a measured add-on. Mostly decided in M28; open: the near-empty threshold | **user** |
| D18 | Printed slide numbers differ from PDF page numbers (myL5: hidden slides were dropped in the export, PDF p.17 shows "19", p.20 shows "22"; some pages show no number) | cite PDF page only / also store the printed number as `slide_label` metadata (parsed from the last text line when it is a bare number) | cite the PDF page (what every PDF viewer shows, always exists); add `slide_label` together with Q6 if it helps when studying from the slides | **user** |
| D19 | Can Chalmers students create a Canvas API token? (Track G) | token / feeds only | check Canvas → Account → Settings; the feeds are enough to start | **user** |
| D20 | Q10 reranker runtime on Apple silicon | `sentence-transformers` with PyTorch/MPS / a lighter ONNX runtime | decide when Q10 starts; measure latency on the Mac | **user** |
| D21 | Boilerplate and OCR design (M39) | threshold 100 chars vs other; per-page rule vs per-file; OCR engine ocrmac / rapidocr / tesseract; OCR text in display text or only in embed text | revisit after the OCR pilot and after Q12-A + OCR are measured | **user** |
| D22 | P3 capacity (2027-01-14 → 01-24): T3 became A1–A4 and S6 now includes K5; what is cut if late? | cut Q10 (heavy, PyTorch) / cut Q2 + Q5 / move A2 after v1 | decide at the start of P3 with the numbers from REL-0; REL is never cut | **user** |
| D16 | Agent framework (Track B) | plain Python loop / LangGraph / Pydantic AI | plain loop as baseline, then LangGraph and compare | user |

---

### Skill map (what to be able to explain in an interview)

| # | Area | Tools and concepts | Where in the project |
|---|---|---|---|
| 1 | Evals | recall@k, MRR, golden sets, regression runs, LLM-as-judge, judge agreement | Iteration 0, Q track, B1 |
| 2 | Retrieval / RAG | embeddings, chunking, prefixes, hybrid BM25 + RRF, cross-encoder reranking | Q track |
| 3 | Agents and tools | tool calling, MCP (server, tool descriptions), LangGraph | 0.9, Q5, B3 |
| 4 | Observability | traces and spans, OpenTelemetry GenAI conventions, Langfuse / Phoenix | B2 |
| 5 | AI-assisted development | CLAUDE.md, skills, hooks, subagents, spec-driven development, review | Track W, throughout |
| 6 | Inference performance | quantization, KV cache, prefill/decode, batching, tokens/s, roofline | S track, C |
| 7 | Engineering base | Python typing, pytest, CI, packaging, FastAPI, Docker | throughout, A |

Deliberately not now: fine-tuning, multi-agent "crews", cloud deployment. Cloud (AWS etc.) is
common in postings; one small free-tier deployment of the Track A app could be added later.

---

## 13. Pitfalls

- Course material in git → check `git status`; never `git add .` blindly.
- `print()` in the MCP server breaks stdio.
- Old MCP examples (`FastMCP`) are wrong for v2.
- `ANTHROPIC_API_KEY` set anywhere → billed instead of Pro.
- Changing model or prefix → re-index; store model + prefix version; never mix vectors.
- Comparing runs with different eval sets or a cold Ollama → misleading numbers.
- Optimizing before the baseline exists → no way to know what helped.
- Measuring on uncommitted code → the run cannot be reproduced (marked `git_dirty`; commit first).
- Real course text or question text in `docs/results.jsonl` → it is public; numbers only.
- Scanned PDFs, formulas, two-column slides → read the extracted text before blaming search.
- Prompt injection: document text is data; say so in tool descriptions.
- Eval `page` numbers taken from the printed slide number instead of the PDF page index → every
  answer looks like a miss. Check against the extracted text.
- Knowing a technique but not its name → add it to `docs/glossary.md` the moment it appears.

---

## 14. Glossary (interview prep)

RAG · embedding · cosine similarity · brute-force vs approximate nearest neighbour (HNSW) ·
vectorization · batching · chunking / overlap · asymmetric embedding (query vs document prefix) ·
idempotent / SHA-256 manifest · metadata filter · MCP host / client / server · stdio · tool call ·
recall@k · MRR · BM25 · sparse vs dense retrieval · Reciprocal Rank Fusion · multi-query retrieval · query expansion · contextual retrieval · parent-document retrieval · agentic RAG · self-reflective RAG · HyDE · GraphRAG · late chunking · cross-encoder reranking · LLM-as-judge · faithfulness · traces / spans · KV cache · prefill / decode · time to first token · harness engineering · spec-driven development · percentage points vs percent · median / p95 latency · speedup · error analysis · PCA · context window / token budget · experiment tracking · NEON / OpenMP / roofline · iCalendar (ICS) · RRULE / recurring events · timezone handling (DST) · deduplication · polling / sync · launchd / cron · push notification · heuristic scoring · proactive agent · serverless / edge functions · cron trigger · zero-trust access · tunnel · managed RAG.

---

## 15. References (checked 2026-12-01)

- MCP Python SDK v2: https://py.sdk.modelcontextprotocol.io/
- Claude Code + MCP: https://code.claude.com/docs/en/mcp
- Ollama embeddings: https://docs.ollama.com/capabilities/embeddings
- Qwen3-Embedding: https://huggingface.co/Qwen/Qwen3-Embedding-0.6B
- EmbeddingGemma: https://ai.google.dev/gemma/docs/embeddinggemma/model_card
- BGE-M3: https://huggingface.co/BAAI/bge-m3
- Chroma configuration: https://docs.trychroma.com/docs/collections/configure
- uv + GitHub Actions: https://docs.astral.sh/uv/guides/integration/github/
- Context engineering for coding agents: https://martinfowler.com/articles/exploring-gen-ai/context-engineering-coding-agents.html
- State of agent engineering (observability, evals): https://langchain.com/state-of-agent-engineering
- RAG evaluation frameworks (RAGAS, TruLens, DeepEval): https://www.analyticsvidhya.com/blog/2026/07/rag-evaluation-frameworks/
- Hybrid search and reranking: https://towardsdatascience.com/hybrid-search-and-re-ranking-in-production-rag
- Canvas calendar iCal feed (student): https://community.canvaslms.com/t5/Student-Guide/How-do-I-view-the-Calendar-iCal-feed-to-subscribe-to-an-external/ta-p/331
- Chalmers schedule in TimeEdit: https://chalmers.se/en/education/your-studies/plan-and-conduct-your-studies/schedule-and-how-to-reserve-group-rooms
