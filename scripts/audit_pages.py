"""F0 figure audit: which PDF pages have almost no text once the repeated footer is removed?

Those pages are probably figures (content as pixels, invisible to pypdf and to search). This only
MEASURES: the index is read, never changed (removing boilerplate before embedding is Q12).
Run: uv run python scripts/audit_pages.py [threshold]   (default 50 chars)
Output: a table per file on stdout, the flagged pages in ~/.course-rag/inspect/near_empty.txt (private).
"""

import sys
from collections import Counter, defaultdict

from course_rag.config import data_dir, index_path
from course_rag.index import load_index

THRESHOLD = int(sys.argv[1]) if len(sys.argv) > 1 else 50  # chars left = "near-empty" below this
REPEATED = 0.5  # a line on at least half of a file's pages counts as boilerplate (footer, header)


def lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def boilerplate(pages: list[str]) -> set[str]:
    """Lines repeated on most pages of one file (computed per file: each lecture has its own footer)."""
    counts = Counter(line for text in pages for line in set(lines(text)))
    return {line for line, n in counts.items() if n >= REPEATED * len(pages)}


def content(text: str, repeated: set[str]) -> str:
    """The page text without boilerplate lines and bare page numbers ("23")."""
    return " ".join(line for line in lines(text) if line not in repeated and not line.isdigit())


def main() -> None:
    by_file = defaultdict(list)  # file -> [(page, text)] for PDF chunks only
    for chunk in load_index(index_path())["chunks"]:
        if chunk["page"] is not None:
            by_file[chunk["file"]].append((chunk["page"], chunk["text"]))

    flagged, total_pages, total_flagged = [], 0, 0
    print(f"{'file':<45} {'pages':>5} {'near-empty':>10} {'share':>6}   (threshold {THRESHOLD} chars)")
    for file, pages in sorted(by_file.items()):
        repeated = boilerplate([text for _, text in pages])
        empty = [(page, content(text, repeated)) for page, text in sorted(pages)
                 if len(content(text, repeated)) < THRESHOLD]
        flagged += [f"{file} p.{page}: {left!r}" for page, left in empty]
        total_pages, total_flagged = total_pages + len(pages), total_flagged + len(empty)
        print(f"{file:<45} {len(pages):>5} {len(empty):>10} {len(empty) / len(pages):>6.0%}")
    print(f"{'TOTAL':<45} {total_pages:>5} {total_flagged:>10} {total_flagged / total_pages:>6.0%}")

    out = data_dir() / "inspect" / "near_empty.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(flagged) + "\n")
    print(f"\nFlagged pages (with the text that is left) -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
