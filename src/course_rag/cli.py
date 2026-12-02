"""Command-line entry point: `course-rag <command>`.

pyproject.toml maps the `course-rag` command to main() below. Each subcommand is a
thin wrapper: parse arguments, call library code, print the result. Human-readable
reports go to stderr so stdout stays clean (important later for the MCP server).
"""

import argparse
import sys
import time
from pathlib import Path

from course_rag.chunk import MAX_CHARS, make_chunks
from course_rag.config import courses_dir, index_path
from course_rag.embed import OllamaEmbedder
from course_rag.index import save_index
from course_rag.extract import TextUnit, extract_course
from course_rag.ingest import format_report, ingest_zip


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

    args = parser.parse_args(argv)

    if args.command == "ingest":
        if not args.zip.is_file():
            parser.error(f"zip not found: {args.zip}")
        try:
            # Chosen here and passed on (dependency injection). Checked first: fail fast.
            embedder = OllamaEmbedder()
        except RuntimeError as e:
            sys.exit(f"error: {e}")
        t0 = time.perf_counter()
        try:
            report = ingest_zip(args.zip, args.course, courses_dir())
        except ValueError as e:
            parser.error(str(e))
        t1 = time.perf_counter()
        units = extract_course(report.dest, args.course)
        t2 = time.perf_counter()
        chunks = make_chunks(units)
        t3 = time.perf_counter()
        vectors = embedder.embed_documents([c.text for c in chunks])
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

    return 0
