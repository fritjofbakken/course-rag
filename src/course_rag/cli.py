"""Command-line entry point: `course-rag <command>`.

pyproject.toml maps the `course-rag` command to main() below. Each subcommand is a
thin wrapper: parse arguments, call library code, print the result. Human-readable
reports go to stderr so stdout stays clean (important later for the MCP server).
"""

import argparse
import sys
from pathlib import Path

from course_rag.config import courses_dir
from course_rag.ingest import format_report, ingest_zip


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
            report = ingest_zip(args.zip, args.course, courses_dir())
        except ValueError as e:
            parser.error(str(e))
        print(format_report(report), file=sys.stderr)

    return 0
