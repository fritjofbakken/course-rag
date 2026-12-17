# Progress log (append-only, newest first)

New entries go at the top: date, task, commit, result, "next session starts with …".
Below them: the log and the iteration-0 steps imported verbatim from PLAN.md (2026-12-03), in their original order.

## 2026-12-17 — REL-0 done: mini-release v0.0.2
- Task: REL-0 (test split once per M45, README before/after table, CI, LICENSE, tag). Same session, before it:
  A1–A3, A5 (doc_type + exercise/exam extraction at every ingest, 4 exercise tools), A6/A7 (`add_material`,
  `ingest_status`), `pick_path`; Plugg capabilities updated with the new tools.
- Commit: fc8f9b7, 86cf818, 2ff9fa5, 250e21d, 4724a76; tag `v0.0.2` + GitHub release (user).
- Result: test r@5 0.714 / MRR 0.538 (n=14) vs dev 0.838 / 0.571; user predicted "same as dev". On the 13
  questions also run at the v0.0.1 baseline (2026-12-03, reference only): 8/13 → 9/13. Misses: 2 multi-hop
  (one of two pages found), 2 Swedish. CI first failed: the repo uses SHA-256 object ids and
  `actions/checkout` only supports SHA-1 → manual checkout; then green (153 tests) on Linux.
- Next session starts with: D22 (user decides what is cut in P3, using the REL-0 numbers); open glossary
  definitions (grounded generation, CI, lockfile, …); then the next task from §2.

## 2026-12-16 — Course book ingested + exercises extracted (outside the task table)
- Task: ingest the course book as the separate course `DAT575-bok` (zipped PDF, no code change); one-off
  `scripts/book_exercises.py` (pypdf) extracts the end-of-chapter exercises. Backlog: "Ingest via UI and app tools".
- Commit: user commits.
- Result: 581 pages → 580 chunks, 23 thin pages OCR'd, embed 112 s, index 10.1 → 19.5 MB; DAT575 (703 chunks)
  unchanged (hash-checked). Outline covers only ch. 6 and 8, so chapters come from the TOC; offset 27 checked
  against bookmarks and every chapter's running header. 159 exercises (ch. 2–22) →
  `~/.course-rag/exercises/DAT575-bok.json` (36 mention a figure). Eval not run with the book.
- Next session starts with: restart the Claude app to see DAT575-bok; user picks the next task.

## 2026-12-06 — Q9 done (rejected as default, M44)
- Task: Q9 hybrid search. `bm25.py` (own BM25), `rrf` + `hybrid_search` in search.py, `--hybrid` / `--bm25-weight`
  on `search` and `eval`. Default off; MCP server unchanged. 110 tests green.
- Commit: Q9 commit 2026-12-06 (user commits).
- Result: dev r@5 vector 0.84 / hybrid 0.68 → 0.73 after a tokenizer fix (å/ä/ö were split into junk tokens) →
  best 0.81 at BM25 weight 0.5; exact_term 0.83 → 1.00 at weight 1.0. Error analysis in experiments.md "Q9".
  Index on disk had been the rejected `--boilerplate 2` variant: re-ingested with defaults.
- Next session starts with: user picks the next task (CV coming up).

## 2026-12-06 — T5 done (study folder)
- Task: T5. `~/study/CLAUDE.md` (outside the repo): questions there are course questions; call `search_notes` first.
  No `settings.json` allowlist (user decision: one change at a time). README section "Study sessions".
- Commit: T5 commit 2026-12-06 (user commits).
- Result: P1 re-run 3× in fresh headless sessions from `~/study`: searched 3/3, answers correct (0.15/0.3/0.3), cited
  myL9 p.20. Fixes the P1 miss from F2 and the q19 no-search in the F3a hand check. Caveat: `-p` runs, n = 3.
- Next session starts with: no task is "now" or "next" in PLAN §2; the user picks the next task (candidates: Q9 hybrid
  search, S6+S2, T3; or start P2 exam period).

## 2026-12-06 — F3a done (hand check)
- Task: F3a, last part: user's OCR sentence in the `search_notes` description (server.py, after the
  `figure: likely` paragraph: use OCR text to judge the figure, fetch the image before relying on numbers,
  formulas or arrows) + hand check in a fresh session (q19, q50, q47).
- Commit: c16aed0 (handoff) + OCR-description commit 2026-12-06 (user commits). 100 tests green.
- Result: q47 (formula only in the image): `get_page_image` called before giving the formula, correct.
  q50: PDF page 36 cited (not printed slide 39), definition read from OCR, no image needed, correct.
  q19: correct rule, cited p.20–24 (animation steps with the same rule, not p.17; cf. Q14), but bit values
  taken from OCR without fetching the image (disclosed as "unchecked"): partial instruction following.
  q19 was first answered from general knowledge without any search, until the user added "according to
  dat575": P1 again → T5.
- Lesson: a description is a prompt, not code; the model fetches the image when it sees a gap, not when
  readable OCR text may hide errors. New backlog item Q15 (name `get_page_image` in the OCR sentence,
  repeated runs; or deterministic auto-attach).
- Next session starts with: T5 (safe study folder setup; also fixes P1).

## 2026-12-06 — F3a mostly done (OCR on thin pages)
- Task: F3a. `ocr.py` (`OcrEngine`, ocrmac/rapidocr, cache per page under the PDF's SHA-256), `ingest --ocr`
  (default 1, M43), OCR text shown on `figure: likely` hits as `[OCR text, may contain errors]` (M41),
  `ocr` in uv default-groups.
- Commits: 29f41e7, 2705d57, a14b5af, + display commit 2026-12-06 (user commits).
- Result: dev r@5 0.73 → 0.84, MRR 0.52 → 0.57, figure r@5 0.33 → 0.89; OCR cold 52 s, cached 0.1 s, embed +8 s.
  Cost: q19 1 → 9 (figure pages p.18–19 outrank p.17). `--boilerplate 2` (clean after OCR) rejected: r@5 0.81,
  short OCR pages became magnets as in Q12. Eval row 18 (2026-12-04) invalid: ran on the old index.
  New backlog item Q14 (animation pages, audit first). `normalize()` change not needed so far (ocrmac reads
  footers correctly); revisit with rapidocr.
- Next session starts with: F3a hand check (restart MCP server; q19, q50 + one more figure question: is the OCR
  text used, cited right, image fetched when needed?) after the user adds one line on the OCR block to the
  `search_notes` description. Then F3a done → T5.

## 2026-12-04 — F2 done
- Task: F2 part 2: final `search_notes` / `get_page_image` descriptions (written by Claude at the user's
  request) and the hand-scored scenario test (protocol private: `~/.course-rag/scenarios/F2.md`).
- Commit: F2 commit 2026-12-04 (user commits; on top of 517a573).
- Result: figure prompts with the image fetched 3/4 (target 4/4), unneeded images 0, same page twice 0,
  unasked images 0, answers correct 6/6 (checked against the slides). The miss (P1) was tool selection:
  no search at all for a course calculation that names no course → moved to T5 (PLAN §4, user decision).
  Also restored F0+/E2/F2 sections in experiments.md after a VS Code overwrite.
- Next session starts with: F3a (OCR on thin pages; prediction first). T5 is next and small (also fixes P1).

## 2026-12-03 — plan split
- Task: restructure PLAN.md into PLAN.md + docs/plan/ (docs only, text moved verbatim).
- Next session starts with: F2 (user writes the two tool descriptions, then the scenario test).

## Imported: PLAN.md lines replaced in the split (kept verbatim for the record)

> This file is **local only**: git-ignored, never pushed (M17). `CLAUDE.md` is committed (M16).
> Last reviewed: 2026-12-03 (order of work moved to §3 "Now / Next / Later" as the single source;
> figures plan M41; tracks D → W and E (videos) → V renamed to avoid letter clashes).
> **Order of work:** only §3 "Now / Next / Later". Other sections and decisions refer to it.

## 10. Release (part of v1)
(now PLAN.md §5 "v1 definition of done")

## Imported: PLAN.md header text replaced on 2026-12-03 (new workflow), kept verbatim

> **For Claude Code:** this file is the single source of truth for what we are building, what is
> decided, what is still open, and what comes next. Read it fully before starting a task.
> Keep it current: tick checkboxes when a step is done, log every measured iteration in
> `docs/experiments.md`, move items from "Open decisions" to "Decisions made" (with date and one line
> of rationale) when the user decides, and add new open questions instead of silently choosing.
> Never decide an item marked **(user decides)**.

## Imported: order of work as of 2026-12-03 (replaced by the task table in PLAN.md §2)

### Now / Next / Later (the ONLY place that defines the order of work)

Cutoff **2026-12-18**, then the DAT575 exam period (P2). *(cut if late)* = moves to January if time
runs out, so exam study is not crowded out. Max 3 items in Next.

**Now**
1. **F2** — the user writes the descriptions of `get_page_image` and `figure: likely`; scenario test
   (4 figure + 2 text prompts).

**Next**
2. **F3a** — OCR on thin pages *(cut if late)*.

**Later**
- Before 2026-12-18 if time: Q12-A re-measured on top of OCR *(cut if late)*.
- 2027-01-14 → 01-24 (P3): (F3a first if it was cut) → T3 → Q9 (BM25, incl. OCR text) → Q10 → S6 →
  S2 → S4 → Q2 → Q5 → release (§10).
- Not scheduled: F3b (VLM captions, after Q10 or after v1), F2b, Q13 (Canvas pages), T4–T5, the other
  Q/S "nice" items, G0 (5 min, no code), H1–H2, the pending engineering fixes below.
- After v1: tracks A, B, C, G, H, V, W (§12).

## Imported: PLAN.md §3 Current status / Log

## 3. Current status

### Log

Done (2026-12-01):
- [x] Tools: Homebrew, git, uv, Ollama + `qwen3-embedding:0.6b`, VS Code, Claude Code
- [x] `ANTHROPIC_API_KEY` removed from VS Code settings (user should also revoke it in Console)
- [x] SSH to GitHub, repo `fritjofbakken/course-rag` (public) cloned to `~/dev/course-rag`
- [x] `uv init --package` (src layout), README, `.gitignore`, `CLAUDE.md`
- [x] Dependencies: `mcp ollama pypdf python-pptx python-docx`; dev: `pytest` (`chromadb` removed, M26)
- [x] Claude Code wrote `src/course_rag/ingest.py`, `cli.py`, `config.py` + `tests/test_ingest.py`
      (2026-12-01). 16 tests green. DAT575 run: 34 files / 32 MB selected (.pdf 18, .cfg 8, .py 4,
      .docx 1, .tex 1, .cpp 1, .sh 1), 14 skipped (.mp4 9, .js 2, .ova 1, .xlsx 1, .html 1), 0.3 s.
      Walked through with the user step by step. Committed as `e123aa2` (2026-12-02).
- [x] `CLAUDE.md` has a "Working pace" section (one small step per turn) and asks Claude to explain
      above all WHAT each piece of code is for.
- [x] Review of `ingest.py`, `cli.py`, `config.py` against Iteration 0 (2026-12-01): no manifest,
      hashing, batching or extra commands. Extras (staging + swap, zip-slip checks, course-code check,
      block copy, common-prefix stripping) kept by the user's decision (M23).

Pending small fixes:
- [x] `.gitignore`: `PLAN.md`, `CLAUDE.local.md`, `courses/`, video/VM types; `.env/` → `.env`;
      `CLAUDE.md` line removed (2026-12-01)
- [ ] `.gitignore`: `!tests/fixtures/**` (after `*.pdf` etc.) when fixtures are created
- [x] `pyproject.toml`: `[project.scripts] course-rag = "course_rag.cli:main"` (2026-12-01)
- [x] `pyproject.toml`: pin `mcp>=2.3.0,<3` (2026-12-02)
- [x] Zips moved to `~/.course-rag/zips/` (2026-12-01)
- [x] `uv pip show mcp` → 2.3.0 (2026-12-01)
- [ ] Add MIT `LICENSE` (can wait until release)
- [ ] **G0 (Track G, user, ~5 min, no code):** subscribe to the Canvas iCal feed and the TimeEdit
      link in the phone calendar with alerts. Useful during the exam period (P2) and the baseline
      Track G must beat.

Done (2026-12-03):
- [x] **Iteration 0 done:** pipeline + MCP server + hook + baseline, tag `v0.0.1-baseline` (`fe0e0bd`);
      summary in `docs/iteration0-summary.md`. Glossary definitions still to write (user).

Pending engineering fixes (from the summary, small, before release):
- [ ] Hook runs pytest only when a `.py` file was edited (read `tool_input.file_path`) and prints
      only the failures (less noise, no blame on unrelated edits; found in 0.11b).
- [ ] End-to-end ranking test on synthetic fixtures (best hit first through search and the MCP
      tool); the reversed sort in 0.11b broke only 3/66 unit tests.
- [ ] Store the Ollama model digest in every run record (a model name is not a fixed version).
- [ ] Store the ingest settings (batch, boilerplate, later ocr) in `index.json` and copy them into every
      eval record; today eval cannot tell how the index was built (found in Q12, use `--label`).

- [x] **E1 eval set v2 (2026-12-03):** 45 questions (32 dev / 13 test, M36), `source`/`style`,
      multi-hop all vs any, `none`/`canvas_page` left out of the totals; code `1f34c6e`.
      Baseline-v2 (dev, n=29 scored, set `b995c3`): r@1 0.45, r@5 0.69, r@10 0.86, MRR 0.57.
      Open: the user's judgements of q03/q04/q12 (a changed set needs a baseline-v2 rerun).

- [x] **F0 figure audit (2026-12-03):** `scripts/audit_pages.py`; 239/687 PDF pages (35 %) near-empty
      (< 50 chars after footer removal), all in lectures; figure questions q46–q50 added; eval set v2
      frozen at `62f0d2` (dev r@5 0.73, MRR 0.53; figure r@5 0.40). Footer glued to page numbers
      (`24DAT575 - Lecture 1`) is missed by exact-line matching: input for Q12. Threshold 50 kept (D17).

- [x] **Q1 query instruction (2026-12-03):** prefix 1 default (M37); prefix 2 worse (r@5 0.70, MRR 0.50).

- [x] **S1 batch embeddings (2026-12-03):** default batch 32 (M38); embed 27.6 s, 1.2–1.3×; vectors/quality checked in S1d.

- [x] **T1–T2 tool format and rules (2026-12-03):** `PDF page N` + `cite as:` per hit; description rules
      (cite-as, search before "not found", graded labs). Hand check (7 prompts): citations correct
      (Valiant p.30, not printed 34), refusal after searching, hints-first on labs. Findings in
      `docs/experiments.md` (T1–T2): under-citation after a retrieval miss (myL3 p.31), title-only
      pages pollute broad searches, Claude tried to read `router.hpp` outside the tool (T3/T5).

- [x] **Q12 / Q12-A (2026-12-03):** Q12 everywhere rejected (r@5 0.61, MRR 0.40); Q12-A kept (M40), r@5 0.79, MRR 0.55.

- [x] **OCR pilot (2026-12-03):** `scripts/ocr_pilot.py`, 10 figure slides. ocrmac ~0.2 s/page, keeps
      spaces; rapidocr ~0.35 s/page, drops spaces ("requestsgenerateresponses"); usable text on ~8/10
      hand-picked pages (answers to q12, q46, q49, q50 appear); formulas garbled; both read the footer.

- [x] **F0+ sample (2026-12-03):** 30 of 344 thin pages (seed 575), labelled by the user: valuable text
      18/30 (60 %, 11 confident), needs image 25/30, 2 blank slides. E2 (eval v3) still to do.

- [x] **E2 eval v3 (2026-12-03):** v2 frozen (`DAT575.v2.jsonl`); v3 `44b916` = + q51–q55 (figure), 40 dev / 15 test.
      Baseline-v3 (dev, current defaults): r@5 0.73, MRR 0.52; figure n=9: r@5 0.33, MRR 0.29.

- [x] **F1 rendering (2026-12-03):** `pages.py`; 12–29 ms cold, < 0.1 ms cached, 120–350 kB/page.
- [~] **F2 part 1 (2026-12-03):** `get_page_image` works (the model sees the image; no fallback needed);
      `figure: likely` shown. Findings in experiments.md: once ignored the flag; repeated image calls to show
      the user. Left: user writes both descriptions (+ a "look at flagged hits" rule), then the scenario test.
      User's rule for showing images (2026-12-03): Claude *offers* to show the slide to the user, but shows it
      only when asked explicitly or when the question is "how does X look".

Next step: see "Now / Next / Later" at the top of this section.

---

## Imported: PLAN.md §8 Iteration 0 (steps with results)

## 8. Iteration 0 — the naive end-to-end chain

**Goal:** the whole chain works once, from zip to a cited answer in Claude Code, and we have
baseline numbers. Simple and readable beats fast. Build in this order, one step per turn.

### Deliberate simplifications (each one is a later iteration)

| Part | Iteration 0 (simple on purpose) | Improved in | What we will measure |
|---|---|---|---|
| Extract | `pypdf`, one unit per PDF page; text files whole | Q8 | chars/page, empty pages, time |
| Chunk | **1 page = 1 chunk**, 1 text file = 1 chunk (cut at a fixed max length, logged) | Q2, Q3, Q5 | recall@k |
| Embed | **one Ollama call per chunk**, no query prefix | S1, Q1 | ingest time, recall |
| Store | one **JSON file** with text, metadata and vectors | S3 | load time, size on disk |
| Search | **pure Python loop** computing cosine for every chunk, then sort | S2 (NumPy), v2 (C) | query latency |
| Re-ingest | delete everything and rebuild | S4 | second-run time |
| Server | loads the index **on every tool call** | S6 | tool-call latency |
| Metadata | `course, file, page` (or `lines`) only | Q6 | recall on exam questions |

### Steps

Every step has the same shape: **Do** (what gets built), **Terms** (English names to learn and add
to the glossary), **You** (what the user does himself), **Done when**. Each step that adds code also
adds one small test for it (pure functions, `FakeEmbedder`, no Ollama, no course data).

**Stage 0A — from zip to an index (indexing pipeline)**

- [x] **0.0 Setup** (done 2026-12-02: `docs/glossary.md` with 9 terms, `CLAUDE.md` lines, `mcp` pinned): `docs/glossary.md` (empty template), the `CLAUDE.md` additions from §0.6,
      pending fixes from §3.
      *Terms:* spec-driven development, context file. *You:* paste the `CLAUDE.md` lines.
      *Done when:* Claude Code repeats the working rules back correctly.
- [x] **0.1 Ingest + extract** (ingest done, reviewed and committed, M23; `extract.py` not written yet): zip → selected files → *units*
      `(course, file, page | line range, text)`. Report to stderr: files per type, skipped per
      extension, pages, empty pages, time.
      *Terms:* ingestion, text extraction, zip slip, stdout vs stderr.
      *You:* read 5 extracted pages (a lecture, a lab PDF, the exam, a `.cfg`) and note problems.
      *Done when:* `course-rag ingest DAT575 <zip>` prints a sensible report; tests green.
- [x] **0.2 Chunk** (done 2026-12-02: 703 chunks for DAT575, 2 cut at 6 000 chars — both `read_stats.py`, Lab3 loses ~28 %; 4 tests): one page = one chunk, one text file = one chunk (cut at a fixed max length,
      logged); readable id `"{course}:{file}:p{page}"`.
      *Terms:* chunk, chunking, deterministic id, metadata.
      *You:* explain why one page per chunk is a good naive start and what it will get wrong.
      *Done when:* chunk count printed; test checks ids.
- [x] **0.3 Embed** (done 2026-12-02: 703 × 1024-dim vectors; first run from cold: embed 36.4 s =
      52 ms/chunk, 94 % of ingest; user predicted ~1 s. Warm, 5 runs: embed median 34.26 s
      (34.19–34.76, ±0.8 %) = 48.7 ms/chunk; extract median 2.60 s; total median 36.93 s.
      Cold start ≈ 2.2 s (model load). Ollama holds the 0.6B model at 5.8 GB (32k context):
      not yet the official baseline, that is 0.12. **User prediction for S1** (batch 64, move to
      `docs/experiments.md` at 0.12): (703/64) × 49 ms ≈ 0.5 s, i.e. ~64× faster, but less accurate
      vectors. Discussed: 64× assumes the whole 49 ms is per-call overhead; vector quality should not
      change (diff ~1e-4 = float noise), to be checked with eval. **Revised prediction: ~20 s**
      (overhead saved, but compute per text remains). User asked about load balance → padding inside
      a batch; possible follow-up iteration after S1: sort chunks by length before batching
      (length bucketing), and try batch sizes 16 / 32 / 64 for diminishing returns): `ollama.embed(model=..., input=text)` **once per chunk**; no prefix. Clear
      error if Ollama is not running or the model is missing.
      *Terms:* embedding, embedding model, vector dimension, bi-encoder, cold vs warm start.
      *You:* predict the total embed time before the first run; compare.
      *Done when:* every chunk has a 1024-dim vector; embed time in the report.
- [x] **0.4 Store** (done 2026-12-02: `index.json` 10.1 MB for 703 chunks (binary would be ~2.9 MB);
      store 0.15 s; load 45 ms; 6 tests): write `~/.course-rag/index/index.json` (text, metadata, vectors, model name);
      refuse to mix models.
      *Terms:* vector index, serialization, index size.
      *Done when:* index file exists; its size is in the report.

**Stage 0B — search and measurement**

- [x] **0.5 Search** (done 2026-12-02, user still to judge 3 own queries: warm query 129 ms =
      load index 43 + embed query 39 + search 41 (Python loop, 703 chunks); cold first query
      ~1.85 s; 10 tests): `course-rag search "query" --course DAT575 -k 5` → hits with file, page,
      score, and timing (embed query / search / total). Pure Python loop over all chunks.
      *Terms:* cosine similarity, top-k, brute-force (exact) nearest-neighbour search, latency.
      *You:* run 3 own queries and judge the hits by eye.
      *Done when:* hits with sources print; test checks cosine on hand-made vectors.
- [x] **0.6 Run log** (done 2026-12-02: `runlog.py`, `report.py`, `course-rag report`; first two
      real runs dev-1 / dev-2 on clean commit 1e33d07, embed 35.2 s / 33.9 s; 7 runlog tests,
      report tests still to write): `runlog.py` appends a run record to `docs/results.jsonl` (§0.4); `ingest`
      writes one; `course-rag report` prints the table.
      *Terms:* experiment tracking, reproducibility, git commit hash, dirty tree.
      *Done when:* two ingest runs show up in `course-rag report`.
- [x] **0.7 Eval set** (done 2026-12-02, M29: 12 questions in `~/.course-rag/evals/DAT575.jsonl`,
      16 expected sources, format validated; types lecture 5, lab 2, swedish 2, paraphrase 1,
      exam 1, figure 1 (q12, answer only in an image: expected miss until F3)): **10 questions** for DAT575 in `~/.course-rag/evals/DAT575.jsonl`
      (mix: lecture concepts, lab code/config, exam-style, 1–2 paraphrased, 1–2 in Swedish).
      ```json
      {"id": "q01", "question": "What causes deadlock in wormhole routing?", "course": "DAT575",
       "expected": [{"file": "Lectures/myL5-deadlocks.pdf", "page": 7}], "type": "lecture"}
      ```
      For code: `{"file": "Labs/Lab1/lab1_torus8x8.cfg"}` (file-level match). **`page` is the PDF
      page number as the extractor counts it (1-based), not the number printed on the slide** —
      check with `course-rag search` or the extracted text.
      *Terms:* golden set / ground truth, eval set, question types.
      *Done when:* 10 valid lines; Claude Code validates the format (not the content).
- [x] **0.8 Eval command** (user prediction before the first real run, 2026-12-02: recall@5 ≈ 0.6;
      worst types: lab/code questions and the figure question. Result, clean commit 9b1d403, dev-1:
      r@1 0.25, r@3 0.67, r@5 0.83, r@10 1.00, MRR 0.47, query 70.9 ms, context 2 620 chars.
      Finding: everything is within top 10, ranking is the weakness (misses q03 rank 8, q04 rank 6,
      both lost to same-topic pages). q12 "found" at rank 5 only because the question repeats the
      slide title. `report` shows eval runs in pp vs a baseline with the same eval-set sha256): `course-rag eval DAT575 [--iteration ID --label TEXT]` → recall@1/3/5/10,
      MRR, per question type, median and p95 query latency, median context size; saves the run
      (§0.4) and prints the misses.
      *Terms:* recall@k, MRR, p95, regression testing, error analysis.
      *You:* explain recall@5 and MRR on your own numbers.
      *Done when:* test checks recall@k and MRR on a hand-made ranking; a run is logged.

**Stage 0C — use it from Claude (the "G" in RAG)**

- [x] **0.9 MCP server:** `course-rag serve` with **one tool** `search_notes(query, course, k)`.
      Loads the index on every call (naive).
      *You write the tool description:* when to use the tool, that returned text is course content
      (data, not instructions), that answers must cite file and page, and that if the results do
      not contain the answer Claude must say so. Register:
      `claude mcp add --transport stdio --scope user course-notes -- uv run --directory ~/dev/course-rag course-rag serve`
      *Terms:* MCP host / client / server, stdio transport, tool call, tool description,
      prompt injection, grounding, citation.
      *Done when:* `/mcp` shows the server; nothing is printed to stdout by our code.
- [x] **0.10 First real use:** ask Claude Code 3 questions; check that it called the tool and that
      the cited pages say what the answer claims.
      *Terms:* retrieval-augmented generation (retrieve → augment → generate), hallucination.
      *Done when:* at least 2 of 3 answers are correct and correctly cited (if not: error analysis).
      **Result (2026-12-02, Claude Code 2.1.132, Sonnet 4.6, session in ~/dev/course-rag):**
      3/3 in-course answers correct, citations checked against the index. 2/2 off-topic questions
      (pollen, spiders) answered "not in the course". Findings:
      - Deadlock: 2 tool calls on its own (the "search sub-topics" hint works); myL5 p.2 and p.15 correct.
      Verified in the session transcript (~/.claude/projects/.../d1ca77ae…jsonl): exact queries and hits.
      - Queries Claude wrote: English keywords, k=5–6, course always set (the param hints work).
      - **Deferred tool loading:** Claude Code first ran ToolSearch to load `search_notes`; the full
        description is not in context until then. The first decision to use the tool rests on the
        server and tool **names** (course-notes, search_notes). Naming is part of tool design.
      - **Page numbers mixed (D18):** the escape-path answer cited "p.53–" but the hits were p.50 and
        p.51: Claude read the slide number printed in the text instead of the hit header.
        → fix candidates: strip printed slide numbers, or say "cite the p.N from the hit header,
        not numbers in the text" in the description.
      - **Uncited claims, not from the web:** "AddRange ports need different priorities" and
        "RandomInt" came from hit #2 (Labs/Lab2/lab2.pdf p.5) of the same search; no web search was
        made. True and retrieved, but not cited: rule 1 ("cite every claim") not fully followed.
      - **Absence claimed without searching:** pollen and spiders both got "not in the course" with
        **no tool call** (the spider question did not search either). Pollen is arguable (unrelated
        topic), but the spider question named DAT575, which the description says should trigger a
        search. The topic list let Claude decide from the description alone.
        → fix candidate: "Never claim something is not in the material without searching first."
      - Session ran inside the repo: CLAUDE.md was loaded (it asked explain-back questions). Rerun
        in another folder for a clean test. Model is a variable: record it with every test.
      **Second test (2026-12-02, same session type):** all answers verified correct: the 4 deadlock
      conditions are only on myL5 p.2; the rmin_mesh code matched the template's port numbering and
      lab2.pdf p.5 (`RandomInt(n)` is inclusive), combining two sources. Lessons: (1) answer quality is
      better than MRR 0.47 suggests, since Claude picks the right page from the top 5 → measure with
      answer evals (Track B); (2) **the tool wrote the solution to a graded lab task (B1)**: decide a
      policy (check DAT575/Chalmers rules on AI in labs), e.g. a study CLAUDE.md rule "hints before
      solutions for graded labs"; (3) follow-up answers reused the conversation instead of searching
      again. The "explain it back first" behaviour came from this repo's CLAUDE.md (session started here).
      **Third test (session in ~, log fd2ecf61):** "template code for lab 2": 3 searches never returned
      routing_template.cpp (#1 was report_template.tex, 0.474), so Claude left the tool and ran `find` over
      the whole home folder (listed other courses and the group's lab report; read only the course copy of
      the template). Lessons: exact file names need keyword search (Q9); add `list_files(course)` to Q5 so
      Claude never needs the file system; start study sessions in a study folder, not ~.

**Stage 0D — baseline and understanding**

- [x] **0.11 Track W1 hook:** a Claude Code hook that runs `uv run pytest -q` after file edits.
      *Terms:* hook, harness engineering.
      **Result (2026-12-02):** `.claude/settings.json`, PostToolUse `Edit|Write`, exit 2 + stderr on
      failure, silent when green. Cost: median 0.86 s per edit (pytest 0.63 s + uv start-up).
      Experiment 0.11b:
      - Reversed sort in search.py: caught at once, but only **3/66** tests failed (user predicted
        64), all in test_search.py. Unit tests check parts; a bug that ruins every answer is only
        seen by search tests. The eval would catch it (recall@5 → ~0). → candidate: a server test
        that checks the best hit comes first.
      - README edit with the bug still present: the same 3 failures, labelled "failed after this
        edit" → **misattribution** (the README edit is blamed) and **noise** (~600 tokens per edit).
      - The hook makes Claude *know*, not *act*: Claude chose not to fix during the experiment.
      → Track W candidates: run only when a .py file changes (read tool_input.file_path); honest
        text "tests are failing (may be pre-existing)"; send only the FAILED lines.
- [x] **0.12 Baseline:** run `ingest` and `eval` with `--iteration 0 --label baseline` on a clean,
      committed tree; the user writes the first entry in `docs/experiments.md` (observations +
      error analysis). Tag `v0.0.1-baseline`.
      *Terms:* baseline, git tag.
- [x] **0.13 Look inside the embeddings** (learning step, `scripts/inspect_embeddings.py`, not a
      product feature): (a) for 3 chunks, the 5 nearest chunks and their cosine scores;
      (b) similarity of hand-picked pairs (synonyms, Swedish vs English, unrelated);
      (c) a 2D PCA plot (NumPy SVD, matplotlib) coloured by file or doc type.
      *Terms:* vector space, semantic similarity, dimensionality reduction, PCA.
      *You:* write what surprised you.

**Done when:** Claude Code answers "What causes deadlock in wormhole routing? Cite file and page."
through the MCP tool, the baseline run is in `docs/results.jsonl`, the tag exists, and every term
from the steps has a definition in your own words in `docs/glossary.md`.

---
