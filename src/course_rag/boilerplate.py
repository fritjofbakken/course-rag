"""Q12: remove boilerplate (repeated footers and headers) from the text that is EMBEDDED.

Every slide in a lecture carries the same footer ("DAT575 - Lecture 3 / this lecture used slides
from ... / 34"), and every lab page the same header and "Version 1.2" line. That repeated text
dilutes each page's vector (semantic dilution) and makes all pages of one file look alike.

Detection is per file: a line is boilerplate when it appears on at least `min_share` of the file's
pages. Lines are compared after normalization, with digits removed, because pypdf often glues
the page number onto the footer ("24DAT575 - Lecture 1", found in F0), so the raw line differs on
every page. The original text is kept for display and citations; only the embedded text changes.
"""

from __future__ import annotations

import re
from collections import Counter

MIN_SHARE = 0.5  # on at least half of the file's pages
MIN_PAGES = 3  # with fewer pages, "repeated" means nothing (a single code file is one unit)


def normalize(line: str) -> str:
    """Compare lines without digits, case or extra spaces: "24DAT575 - Lecture 1" ~ "DAT575 - Lecture 3"."""
    return " ".join(re.sub(r"\d+", "", line).lower().split())


def find_boilerplate(pages: list[str], min_share: float = MIN_SHARE) -> set[str]:
    """Normalized lines that appear on at least `min_share` of these pages (one file)."""
    if len(pages) < MIN_PAGES:
        return set()
    counts = Counter(key for text in pages for key in {normalize(line) for line in text.splitlines()})
    counts.pop("", None)  # a line that was only digits (a page number) is handled in strip_boilerplate
    return {key for key, n in counts.items() if n >= min_share * len(pages)}


def strip_boilerplate(text: str, boilerplate: set[str]) -> str:
    """The text without boilerplate lines and without bare page-number lines ("34")."""
    kept = [line for line in text.splitlines()
            if normalize(line) not in boilerplate and not line.strip().isdigit()]
    return "\n".join(kept).strip()


def clean_by_file(files: list[str], texts: list[str]) -> list[str]:
    """Texts to embed, in the same order: boilerplate is detected within each file separately.

    A page with nothing left (a figure-only slide: only the footer was text) keeps its original
    text (decision A, Q12): it then behaves as before, and OCR (F3a) can give it real text later."""
    pages_of: dict[str, list[str]] = {}
    for file, text in zip(files, texts):
        pages_of.setdefault(file, []).append(text)
    found = {file: find_boilerplate(pages) for file, pages in pages_of.items()}
    return [strip_boilerplate(text, found[file]) or text for file, text in zip(files, texts)]
