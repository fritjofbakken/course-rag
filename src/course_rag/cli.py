"""Command-line entry point: `course-rag <command>`.

pyproject.toml maps the `course-rag` command to main() below. Each subcommand is a
thin wrapper: parse arguments, call library code, print the result. Human-readable
reports go to stderr so stdout stays clean (important later for the MCP server).
"""

import argparse
import hashlib
import json
import resource
import sys
import time
from pathlib import Path

from course_rag.boilerplate import clean_by_file
from course_rag.chunk import MAX_CHARS, make_chunks
from course_rag.config import courses_dir, eval_set_path, index_path, results_path, runs_dir
from course_rag.evals import evaluate, load_eval_set, summarize
from course_rag.embed import DEFAULT_BATCH_SIZE, DEFAULT_PREFIX_VERSION, QUERY_TASKS, OllamaEmbedder
from course_rag.index import load_index, save_index
from course_rag.report import eval_table, ingest_table, load_runs, render, times_table
from course_rag.runlog import append_record, make_record
from course_rag.search import Hit, hybrid_search, search
from course_rag.extract import TextUnit, extract_course
from course_rag.ingest import format_report, ingest_zip
from course_rag.ocr import add_ocr_text, default_engine


def format_extract_report(units: list[TextUnit]) -> str:
    pages = [u for u in units if u.page is not None]  # PDF pages
    empty = sum(1 for u in pages if not u.text)
    chars_per_page = sum(len(u.text) for u in pages) / max(len(pages), 1)
    n_files = len({u.file for u in units})
    return "\n".join([
        f"Extracted {len(units)} units from {n_files} files",
        f"  PDF pages: {len(pages)}, empty: {empty}, chars/page: {chars_per_page:.0f}",
        f"  text/code/docx units: {len(units) - len(pages)}",
    ])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="course-rag", description="Local search over your course material."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="Extract a Canvas course zip.")
    ingest.add_argument("course", help="Course code, e.g. DAT575")
    ingest.add_argument("zip", type=Path, help="Path to the Canvas export .zip")
    ingest.add_argument("--iteration", help='Experiment this run belongs to, e.g. "0" or "S1" (a tag only)')
    ingest.add_argument("--label", help='Variant within the experiment, e.g. "batch=64" (a tag only)')
    ingest.add_argument("--batch", type=int, default=DEFAULT_BATCH_SIZE,
                        help=f"Chunks per Ollama call (S1; default {DEFAULT_BATCH_SIZE})")
    ingest.add_argument("--boilerplate", type=int, choices=(0, 1, 2), default=1,
                        help="1 = remove repeated footers/headers from the EMBEDDED text (Q12); "
                             "the stored text is unchanged. Default 1 (Q12-A, M40). "
                             "2 = the same, but AFTER OCR text is added, so footers inside the OCR text "
                             "are removed too (F3a, M39 rule 4)")
    ingest.add_argument("--ocr", type=int, choices=(0, 1), default=1,
                        help="1 = OCR thin PDF pages and add the text to the EMBEDDED text (F3a). "
                             "Needs the `ocr` dependency group; cached per page. Default 1 (M43)")

    find = commands.add_parser("search", help="Search the indexed course material.")
    find.add_argument("query", help='The question, in quotes, e.g. "What causes deadlock?"')
    find.add_argument("--course", help="Only search this course, e.g. DAT575")
    find.add_argument("-k", type=int, default=5, help="Number of hits (default 5)")
    find.add_argument("--hybrid", type=int, choices=(0, 1), default=0,
                        help="1 = hybrid search: vector + BM25 (page text + OCR), fused with RRF (Q9)")

    evaluate_cmd = commands.add_parser("eval", help="Measure retrieval quality on the eval set.")
    evaluate_cmd.add_argument("course", help="Course code, e.g. DAT575 (uses ~/.course-rag/evals/<COURSE>.jsonl)")
    evaluate_cmd.add_argument("--iteration", help='Experiment this run belongs to, e.g. "0" (a tag only)')
    evaluate_cmd.add_argument("--label", help='Variant within the experiment (a tag only)')
    evaluate_cmd.add_argument("--split", choices=("dev", "test", "all"), default="dev",
                              help="Which questions: dev (default, tune on these), test (rarely), or all")
    evaluate_cmd.add_argument("--note", help="Short public note stored in the run record (no course text)")
    evaluate_cmd.add_argument("--prefix", type=int, choices=sorted(QUERY_TASKS), default=DEFAULT_PREFIX_VERSION,
                              help="Query instruction version (Q1): 0 = none; see QUERY_TASKS in embed.py")
    evaluate_cmd.add_argument("--bm25-weight", type=float, default=1.0,
                              help="Weight of the BM25 list in RRF (Q9c); the vector list has weight 1")
    evaluate_cmd.add_argument("--hybrid", type=int, choices=(0, 1), default=0,
                        help="1 = hybrid search: vector + BM25 (page text + OCR), fused with RRF (Q9)")

    report_cmd = commands.add_parser("report", help="Show logged runs compared with the baseline.")
    report_cmd.add_argument("--markdown", action="store_true", help="Print a Markdown table (for the README)")
    report_cmd.add_argument("--times", action="store_true", help="Only ingest time per stage: where does the time go?")

    commands.add_parser("serve", help="Run the MCP server over stdio (started by Claude Code).")

    args = parser.parse_args(argv)

    # Dispatcher: main only picks the command; each command has its own handler (SRP).
    if args.command == "ingest":
        run_ingest(args)
    elif args.command == "search":
        run_search(args)
    elif args.command == "eval":
        run_eval(args)
    elif args.command == "report":
        run_report(args)
    elif args.command == "serve":
        from course_rag.server import serve  # imported here: only `serve` needs the MCP SDK
        serve()
    return 0


def run_eval(args: argparse.Namespace) -> None:
    path = eval_set_path(args.course)
    if not path.exists():
        sys.exit(f"error: no eval set at {path}: write the questions first (step 0.7).")
    questions = load_eval_set(path, None if args.split == "all" else args.split)
    index = load_index(index_path())
    try:
        embedder = OllamaEmbedder(index["model"], prefix_version=args.prefix)  # same model as the index
    except RuntimeError as e:
        sys.exit(f"error: {e}")

    results = evaluate(index, embedder, questions, hybrid=bool(args.hybrid), bm25_weight=args.bm25_weight)
    summary = summarize(results)

    not_scored = ", ".join(f"{s} {n}" for s, n in summary["n_not_scored"].items())
    print(f"{args.course} [{args.split}]: {summary['n']} scored questions (left out: {not_scored})   "
          + "   ".join(f"{key} {summary[key]:.2f}"
                       for key in ("recall@1", "recall@3", "recall@5", "recall@10", "mrr")))
    print(f"query latency median {summary['query_ms_median']} ms, p95 {summary['query_ms_p95']} ms; "
          f"context (top 5) median {summary['context_chars_median']:.0f} chars ≈ "
          f"{summary['context_chars_median'] / 4:.0f} tokens")
    groups = [("by source", summary["by_source"]), ("by style", summary["by_style"]),
              ("multi-hop", summary["multi_hop"])]
    for title, group in groups:
        print(f"\n{title}:")
        for name, s in group.items():
            print(f"  {name:<12} n={s['n']:<3} recall@5 {s['recall@5']:.2f}   mrr {s['mrr']:.2f}")
    print("\nMisses at k=5 (for error analysis; none questions are expected to miss):")
    by_id = {q["id"]: q for q in questions}
    for r in results:
        if r["source"] != "none" and (r["rank"] is None or r["rank"] > 5):
            q = by_id[r["id"]]
            wanted = ", ".join(f"{e['file']}" + (f" p.{e['page']}" if "page" in e else "") for e in q["expected"])
            print(f"  {r['id']} [{r['source']}] rank {r['rank'] or '-'}: {q['question']}\n"
                  f"     expected {wanted}\n     got      {', '.join(r['top_hits'][:3])}")

    # Public log: numbers only. Private details (question text, top hits) in ~/.course-rag/runs/.
    config = {"model": index["model"], "chunking": "page", "max_chars": MAX_CHARS, "prefix_version": args.prefix,
              "store": "json", "search": f"hybrid-rrf w={args.bm25_weight}" if args.hybrid else "python-loop", "k_max": 10}
    record = make_record("eval", args.course, config, summary, args.iteration, args.label)
    # split is part of the eval set's identity: the report only compares runs on the same questions.
    record["eval_set"] = {"n": len(questions), "split": args.split,
                          "sha256": hashlib.sha256(path.read_bytes()).hexdigest()[:12]}
    if args.note:
        record["note"] = args.note
    append_record(results_path(), record)
    runs_dir().mkdir(parents=True, exist_ok=True)
    (runs_dir() / f"{record['run_id']}.json").write_text(json.dumps({"questions": questions, "results": results}, indent=1))
    warning = "  WARNING: uncommitted code (git_dirty), this run cannot be reproduced" if record["git_dirty"] else ""
    print(f"\nRun logged: {record['run_id']} -> {results_path()}{warning}", file=sys.stderr)


def run_report(args: argparse.Namespace) -> None:
    runs = load_runs(results_path())
    if not runs:
        sys.exit(f"error: no runs logged yet in {results_path()}: run `course-rag ingest` first.")
    if args.times:
        views = (("Ingest time per stage", times_table(runs)),)
    else:
        views = (("Ingest runs", ingest_table(runs)), ("Eval runs", eval_table(runs)))
    for title, table in views:
        if table[1]:  # only show tables that have rows
            print(f"{title}\n{render(*table, markdown=args.markdown)}\n")


def run_ingest(args: argparse.Namespace) -> None:
    """zip -> extract -> chunk -> embed -> index.json, with a report and timings on stderr."""
    if not args.zip.is_file():
        sys.exit(f"error: zip not found: {args.zip}")
    try:
        # Chosen here and passed on (dependency injection). Checked first: fail fast.
        if args.batch < 1:
            sys.exit("error: --batch must be at least 1")
        embedder = OllamaEmbedder(batch_size=args.batch)
    except RuntimeError as e:
        sys.exit(f"error: {e}")
    t0 = time.perf_counter()
    try:
        report = ingest_zip(args.zip, args.course, courses_dir())
    except ValueError as e:
        sys.exit(f"error: {e}")
    t1 = time.perf_counter()
    units = extract_course(report.dest, args.course)
    t2 = time.perf_counter()
    chunks = make_chunks(units)
    t3 = time.perf_counter()
    texts = [c.text for c in chunks]
    files = [c.file for c in chunks]
    if args.boilerplate == 1:  # Q12: embed the cleaned text, store and show the original (citations unchanged)
        texts = clean_by_file(files, texts)
    engine = default_engine() if args.ocr else None
    if args.ocr and engine is None:
        print("warning: --ocr 1 but no OCR engine installed (uv sync --group ocr): continuing without OCR",
              file=sys.stderr)
    n_ocr = 0
    if engine:  # F3a: thin pages get the text that is only in the image
        texts, n_ocr = add_ocr_text(args.course, chunks, texts, engine)
        print(f"OCR ({engine.name}): text added to {n_ocr} thin pages in {time.perf_counter() - t3:.2f} s",
              file=sys.stderr)
    if args.boilerplate == 2:  # M39 rule 4: clean page text + OCR text together; < 100 chars left keeps all
        texts = clean_by_file(files, texts)
    t_ocr = time.perf_counter()
    vectors = embedder.embed_documents(texts)
    t4 = time.perf_counter()
    size = save_index(index_path(), args.course, chunks, vectors, embedder.name)
    t5 = time.perf_counter()
    n_cut = sum(1 for u in units if len(u.text) > MAX_CHARS)

    print(format_report(report), file=sys.stderr)
    print(format_extract_report(units), file=sys.stderr)
    print(f"Chunks: {len(chunks)} ({n_cut} cut at {MAX_CHARS} chars)", file=sys.stderr)
    if vectors:
        print(f"Embedded {len(vectors)} chunks with {embedder.name}: {len(vectors[0])} dims, "
              f"{(t4 - t3) / len(vectors) * 1000:.0f} ms/chunk", file=sys.stderr)
    print(f"Index: {size / 1e6:.1f} MB on disk ({len(chunks)} chunks for {args.course}) "
          f"-> {index_path()}", file=sys.stderr)
    print(f"Time: unzip {t1 - t0:.2f} s, extract {t2 - t1:.2f} s, chunk {t3 - t2:.2f} s, "
          f"embed {t4 - t3:.2f} s, store {t5 - t4:.2f} s, total {t5 - t0:.2f} s", file=sys.stderr)

    # Run log (§0.4): the settings the iterations will change, and what we measured. Numbers only.
    pages = [u for u in units if u.page is not None]
    config = {"model": embedder.name, "chunking": "page", "max_chars": MAX_CHARS,
              "batch_size": args.batch, "boilerplate": args.boilerplate, "store": "json",
              "ocr": engine.name if engine else 0}
    metrics = {
        "files": len({u.file for u in units}), "pdf_pages": len(pages),
        "empty_pages": sum(1 for u in pages if not u.text), "chunks": len(chunks), "chunks_cut": n_cut,
        "unzip_s": round(t1 - t0, 3), "extract_s": round(t2 - t1, 3), "chunk_s": round(t3 - t2, 3),
        "ocr_pages": n_ocr, "ocr_s": round(t_ocr - t3, 3), "embed_s": round(t4 - t_ocr, 3), "store_s": round(t5 - t4, 3), "total_s": round(t5 - t0, 3),
        "index_mb": round(size / 1e6, 2), "peak_mem_mb": peak_memory_mb(),
    }
    record = make_record("ingest", args.course, config, metrics, args.iteration, args.label)
    append_record(results_path(), record)
    warning = "  WARNING: uncommitted code (git_dirty), this run cannot be reproduced" if record["git_dirty"] else ""
    print(f"Run logged: {record['run_id']} -> {results_path()}{warning}", file=sys.stderr)


def peak_memory_mb() -> float:
    """Peak resident memory of this process. ru_maxrss is bytes on macOS but kilobytes on Linux."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / 1e6 if sys.platform == "darwin" else peak / 1e3, 1)


def format_hit(rank: int, hit: Hit) -> str:
    where = f"p.{hit.page}" if hit.page is not None else f"lines {hit.line_start}-{hit.line_end}"
    snippet = " ".join(hit.text.split())[:120]  # one line, whitespace collapsed
    return f"{rank}. [{hit.score:.3f}] {hit.course} · {hit.file} · {where}\n   {snippet}"


def run_search(args: argparse.Namespace) -> None:
    t0 = time.perf_counter()
    # ITER-0: the whole index is loaded for every search. Loaded once in the server in S6.
    index = load_index(index_path())
    if not index["chunks"]:
        sys.exit("error: the index is empty: run `course-rag ingest <COURSE> <zip>` first.")
    courses = sorted({c["course"] for c in index["chunks"]})
    if args.course and args.course not in courses:
        sys.exit(f"error: no course {args.course!r} in the index. Available: {', '.join(courses)}")
    t1 = time.perf_counter()
    try:
        embedder = OllamaEmbedder(index["model"])  # the query must use the index's model
    except RuntimeError as e:
        sys.exit(f"error: {e}")
    t2 = time.perf_counter()
    query_vector = embedder.embed_query(args.query)
    t3 = time.perf_counter()
    if args.hybrid:  # Q9
        hits = hybrid_search(index, query_vector, args.query, k=args.k, course=args.course)
    else:
        hits = search(index, query_vector, k=args.k, course=args.course)
    t4 = time.perf_counter()

    for rank, hit in enumerate(hits, start=1):
        print(format_hit(rank, hit))  # the result -> stdout
    ms = lambda a, b: f"{(b - a) * 1000:.0f} ms"
    print(f"Time: load index {ms(t0, t1)}, connect {ms(t1, t2)}, embed query {ms(t2, t3)}, "
          f"search {ms(t3, t4)}, total {ms(t0, t4)}", file=sys.stderr)
