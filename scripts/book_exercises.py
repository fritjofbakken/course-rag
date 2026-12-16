"""One-off: list a textbook's chapters and extract their end-of-chapter exercises.

The PDF outline (bookmarks) only covers chapters 6 and 8, so chapters come from the printed table
of contents instead (layout-based structure extraction). Printed page + OFFSET = PDF page (1-based);
OFFSET is checked against the two bookmarks we do have, and the script stops if they disagree.
Exercises start at the "C.M Exercises" TOC entry and end where the next chapter starts; one exercise
= a line starting "C.N Title." (number, title, period), accepted only if N is the next number in order.

Output: the chapter table on stdout; exercises of COURSE_CHAPTERS -> OUT (private, never in git).
Run: uv run python scripts/book_exercises.py
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

from pypdf import PdfReader

BOOK = Path.home() / ".course-rag/courses/DAT575-bok/Principles and Practices of Interconnection Networks.pdf"
TOC_PAGES = range(8, 18)  # PDF pages 8-17
OFFSET = 27  # checked: bookmarks ch. 6 (111 -> 138) and ch. 8 (159 -> 186); running headers per chapter
CHAPTER = re.compile(r"^(?:Chapter (\d+)|Appendix \w) (.+?) (\d+)$", re.M)
EXERCISES = re.compile(r"^(\d+)\.\d+ Exercises (\d+)$", re.M)
COURSE_CHAPTERS = range(2, 23)  # user's choice: lectures L1-L11 cover ch. 1-22; 23-25 have no lecture
OUT = Path.home() / ".course-rag/exercises/DAT575-bok.json"
FIGURE = re.compile(r"\bFigures? \d+\.\d+")


def read_toc(reader: PdfReader) -> tuple[list[dict], int]:
    """Chapters (number, title, printed start, printed exercises start) and the first appendix page."""
    text = "\n".join(reader.pages[p - 1].extract_text() for p in TOC_PAGES)
    chapters = [{"chapter": int(m[1]), "title": m[2], "start": int(m[3]), "ex": None}
                for m in CHAPTER.finditer(text) if m[1]]
    end = next(int(m[3]) for m in CHAPTER.finditer(text) if not m[1])  # Appendix A ends chapter 25
    for m in EXERCISES.finditer(text):
        next(c for c in chapters if c["chapter"] == int(m[1]))["ex"] = int(m[2])
    return chapters, end


def check_offset(reader: PdfReader, chapters: list[dict]) -> None:
    """Every outline entry "Chapter N." must land on TOC page + OFFSET, or we stop."""
    for item in reader.outline:
        m = re.match(r"Chapter (\d+)\.", getattr(item, "title", ""))
        if m:
            c = next(c for c in chapters if c["chapter"] == int(m[1]))
            got = reader.get_destination_page_number(item) + 1
            print(f"offset check: chapter {m[1]} bookmark p.{got}, TOC {c['start']} + {OFFSET} = "
                  f"{c['start'] + OFFSET}", file=sys.stderr)
            if got != c["start"] + OFFSET:
                sys.exit("error: offset does not match the bookmarks; stopping")


def check_headers(reader: PdfReader, chapters: list[dict]) -> None:
    """The page after each chapter's first page must start with its running header "<page> CHAPTER <n>"."""
    for c in chapters:
        page = c["start"] + 1
        head = reader.pages[page + OFFSET - 1].extract_text()[:40]
        if not head.startswith(f"{page} CHAPTER {c['chapter']}"):
            sys.exit(f"error: chapter {c['chapter']}: PDF p.{page + OFFSET} starts {head!r}, "
                     f"expected '{page} CHAPTER {c['chapter']}'; stopping")
    print(f"header check: all {len(chapters)} chapters match OFFSET {OFFSET}", file=sys.stderr)


def join_lines(lines: list[str]) -> str:
    """One paragraph; a word hyphenated at a line break ("aver-" + "age") is joined again."""
    out = ""
    for line in lines:
        if out.endswith("-") and line[:1].islower():
            out = out[:-1] + line
        else:
            out = f"{out} {line}" if out else line
    return out


def extract_exercises(reader: PdfReader, c: dict, stop: int) -> list[dict]:
    """Exercises 'C.N Title.' from the Exercises heading to the next chapter, with their start page."""
    n = c["chapter"]
    header = re.compile(rf"^(\d+ CHAPTER {n} |{n}\.\d+ Exercises \d+$)")  # running header at page top
    start = re.compile(rf"^{n}\.(\d+) [A-Z][^\n]*?\.")
    found, inside = [], False
    for p in range(c["ex"] + OFFSET, stop + OFFSET):
        lines = unicodedata.normalize("NFKC", reader.pages[p - 1].extract_text()).splitlines()
        if lines and header.match(lines[0]):
            lines = lines[1:]
        for line in lines:
            if not inside:
                inside = bool(re.fullmatch(rf"{n}\.\d+ Exercises", line))  # skip the previous section
                continue
            m = start.match(line)
            if m and int(m[1]) == len(found) + 1:  # only the next number counts as a new exercise
                found.append({"chapter": n, "chapter_title": c["title"], "number": f"{n}.{m[1]}",
                              "lines": [], "pdf_page": p})
            if found:
                found[-1]["lines"].append(line)
    for e in found:
        e["text"] = join_lines(e.pop("lines"))
        e["mentions_figure"] = bool(FIGURE.search(e["text"]))
    return found


def main() -> None:
    reader = PdfReader(BOOK)
    chapters, appendix = read_toc(reader)
    for c in chapters:
        c["title"] = unicodedata.normalize("NFKC", c["title"])  # "Butterfly", not the ligature
    check_offset(reader, chapters)
    check_headers(reader, chapters)
    print(f"{'ch':>3}  {'title':<48} {'PDF p.':>7} {'ex p.':>6} {'#ex':>4} {'fig':>4}")
    selected = []
    for i, c in enumerate(chapters):
        stop = chapters[i + 1]["start"] if i + 1 < len(chapters) else appendix
        ex = extract_exercises(reader, c, stop) if c["ex"] else []
        if c["chapter"] in COURSE_CHAPTERS:
            selected += ex
        ex_page = c["ex"] + OFFSET if c["ex"] else "-"
        mark = "" if c["chapter"] in COURSE_CHAPTERS else "  (not in course)"
        print(f"{c['chapter']:>3}  {c['title']:<48} {c['start'] + OFFSET:>7} {ex_page:>6} {len(ex):>4} "
              f"{sum(e['mentions_figure'] for e in ex):>4}{mark}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(selected, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(selected)} exercises -> {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
