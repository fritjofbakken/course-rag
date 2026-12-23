"""Exercises and exam questions found in a course's material, at every ingest (A5; K12, K4 in part).

Heuristics only, no LLM. Quality before quantity: a book section whose numbering is broken gives 0
items, and a field that cannot be decided for sure is null, never a guess. Two detectors:
- book (doc_type "book"): an "Exercises" / "Problems" section; one item per line "C.N Title." with
  unbroken numbering 1, 2, 3 ... The PDF page is known from the text, so no table of contents is needed.
- exam (doc_type "exam"): "Question N" / "Problem N" / "Uppgift N" / "Fråga N" (or "QN."), with
  points, sub-tasks, max points from the cover page and the pages where a marked answer starts.
Figures: a reference ("Figure 14.13") is linked to the page with that figure's caption in the same
file. The app fetches the image with get_page_image; no images are stored here.
Output: <data dir>/exercises/<course>.json. Items marked reviewed (and hand edits) are kept.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from collections import defaultdict
from pathlib import PurePosixPath

from course_rag.boilerplate import MIN_REMAINING, find_boilerplate, strip_boilerplate
from course_rag.config import exercises_path
from course_rag.extract import TextUnit
from course_rag.index import write_lock

Line = tuple[int, str]  # (PDF page, one line of text)

JUNK = re.compile(r"[⎛-⎭-]")  # pieces of matrix brackets, private-use glyphs
BLANK_PAGE = re.compile(r"^\W*this page (?:is )?intentionally left blank\W*$", re.I)
RUNNING_HEADER = re.compile(r"^\d+\s+CHAPTER\s+\d+\b|^\d+(?:\.\d+)+\s+\S.{0,60}\s\d+$")  # page-top line
BOOK_HEADING = re.compile(r"^(?:(\d+)\.\d+\s+)?(?:Exercises|Problems|Övningar|Uppgifter)$")
BOOK_SECTION_END = re.compile(r"^(?:CHAPTER|Chapter|Kapitel)\s+\d+$|^(?:Bibliography|References|Index)$")
EXAM_FAMILIES = [re.compile(r"^(?:Question|Problem|Uppgift|Fråga)\s*(\d+)(?!\d)\s*[:.]?\s*(.*)$"),  # "Question 3Flow"
                 re.compile(r"^Q(\d+)[.:]\s+(.*)$")]  # tried in order; the first that finds question 1 wins
ANSWER = re.compile(r"^(?:(?:Sample|Example|Model|Suggested)\s+)?(?:Answer|Solution|Svar|Lösning)s?"
                    r"(?:\s*:\s*(.*)|\s*)$|^Grading\b.*:$")  # "Sample Answers", "Grading (10 points total):"
ANSWER_SHEET = re.compile(r"^(?:Multiple[- ]Choice\s+)?Answer Sheet\b", re.I)  # a blank form: the question is over
ANSWER_SECTION = re.compile(r"^(?:Question|Problem|Uppgift|Fråga)\s*(\d+)\.\d+\s*:\s*$")  # "Question 1.6:" at the end
ENDS_WITH_POINTS = re.compile(r"[(\[]\s*\d+(?:\s*[+x×]\s*\d+)*\s*(?:p|pt|pts|points?|poäng)\s*[)\]]\s*$", re.I)
MC_ANSWER = re.compile(r"^\(?[A-Da-d]\)")  # "Answer: (C)", "Answer: b) Cache decay": a one-line answer
POINTS = re.compile(r"[(\[]\s*(\d+(?:\s*[+x×]\s*\d+)*)\s*(?:p|pt|pts|points?|poäng)\s*[)\]]", re.I)
MAX_POINTS = [re.compile(r"\b(\d+)\s*(?:points|poäng)\s+(?:in total|totalt)", re.I),
              re.compile(r"maximum (?:grade|score|points)\b[^\n.]*?\bis\s+(\d+)\s*(?:points|poäng|p)\b", re.I)]
SUB_STYLES = [re.compile(r"^\(([a-h])\)\s"), re.compile(r"^([a-h])\)\s"), re.compile(r"^\(([ivx]{1,4})\)\s")]
SUB_SEQUENCES = ["abcdefgh", ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii"]]
LINE_LABEL = re.compile(r"^(?:Q?\d+\.\d+\.?\s|\(?[a-hA-D]\)\s|\([ivx]{1,4}\)\s)")  # "1.2.", "Q1.2", "a)", "A)", "(ii)"
FIG_REF = re.compile(r"\b(?:Figure|Fig\.)\s*(\d+(?:\.\d+)*)")
CAPTION = re.compile(r"^(?:Figure|FIGURE|Fig\.)\s*(\d+(?:\.\d+)*)\s+[A-Z0-9]")  # "Figure 6.11 Looping ..."
FIG_PHRASE = re.compile(r"\b(?:depicted|shown|illustrated|drawn)\s+(?:below|bellow|above)\b|"
                        r"\b(?:figure|diagram|graph|picture)\s+(?:below|bellow|above)\b|"
                        r"\bfollowing (?:figure|diagram|graph)\b", re.I)
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]


# --- page text -> clean lines ---------------------------------------------------------------

def file_pages(units: list[TextUnit]) -> dict[int, str]:
    return {u.page: unicodedata.normalize("NFKC", JUNK.sub("", u.text)) for u in units if u.page is not None}


def is_structure(line: str) -> bool:
    """Lines that mark structure; they repeat on many pages ("Answer", "(20 points)") but are never boilerplate."""
    return bool(ANSWER.match(line) or ANSWER_SHEET.match(line) or BOOK_HEADING.match(line) or POINTS.fullmatch(line)
                or any(f.match(line) for f in EXAM_FAMILIES))


def file_lines(pages: dict[int, str]) -> list[Line]:
    """Every non-empty line with its page; repeated headers/footers and page-top running headers removed."""
    found = find_boilerplate(list(pages.values()))
    lines: list[Line] = []
    for page in sorted(pages):
        kept = [line.strip() for line in pages[page].splitlines()
                if line.strip() and not BLANK_PAGE.match(line.strip())
                and (is_structure(line.strip()) or strip_boilerplate(line, found))]
        if kept and RUNNING_HEADER.match(kept[0]):
            kept = kept[1:]
        lines += [(page, line) for line in kept]
    return lines


def thin_pages(pages: dict[int, str]) -> set[int]:
    """Pages with little real text: probably a figure ("figure: likely", same rule as search_notes)."""
    found = find_boilerplate(list(pages.values()))
    return {p for p, text in pages.items() if len(strip_boilerplate(text, found)) < MIN_REMAINING}


def join_lines(lines: list[Line], hyphenated: set[str]) -> str:
    """One text. A word broken at a line end ("aver-" + "age") is joined, but the hyphen is kept when
    the file writes that word with a hyphen elsewhere ("deadlock-free"). A line that starts with a
    label (sub-task or option) starts a new line; other PDF line breaks are only wrapping: a space."""
    out = ""
    for _, line in lines:
        if out.endswith("-") and line[:1].islower():
            head, tail = re.search(r"(\w+)-$", out), re.match(r"\w+", line)
            keep = head and tail and f"{head[1]}-{tail[0]}".lower() in hyphenated
            out = out + line if keep else out[:-1] + line
        else:
            sep = "\n" if LINE_LABEL.match(line) else " "
            out = out + sep + line if out else line
    return out


def captions(lines: list[Line]) -> dict[str, int | None]:
    """Figure number -> the one page with its caption; None when it is on several pages (unsure)."""
    seen: dict[str, set[int]] = defaultdict(set)
    for page, line in lines:
        if m := CAPTION.match(line):
            seen[m[1]].add(page)
    return {num: next(iter(pages)) if len(pages) == 1 else None for num, pages in seen.items()}


def figure_fields(text: str, pages: list[int], caption_pages: dict, thin: set[int]) -> dict:
    refs = list(dict.fromkeys(FIG_REF.findall(text)))
    found = {caption_pages[r] for r in refs if caption_pages.get(r)}
    found |= {p for p in pages if p in thin}
    if FIG_PHRASE.search(text):  # "the arbiter depicted below": a figure without a number
        found.add(pages[0])
    return {"figure_refs": [f"Figure {r}" for r in refs], "figure_pages": sorted(found) or None,
            "has_figure": bool(refs or found)}


# --- detectors ------------------------------------------------------------------------------

def book_items(file: str, lines: list[Line], fig: dict, hyphenated: set[str]) -> tuple[list[dict], list[str]]:
    items, notes = [], []
    i = 0
    while i < len(lines):
        heading = BOOK_HEADING.match(lines[i][1])
        if not heading:
            i += 1
            continue
        ch = heading[1]
        start = re.compile(rf"^{ch}\.(\d+)\s+([A-Z].*?\.)" if ch else r"^(\d+)[.)]\s+([A-Z].*?\.)")
        j = i + 1
        while j < len(lines) and not (BOOK_SECTION_END.match(lines[j][1]) or BOOK_HEADING.match(lines[j][1])):
            j += 1
        found = numbered(lines[i + 1:j], start)
        if found is None:
            notes.append(f"{file}: '{lines[i][1]}' on p.{lines[i][0]}: numbering not unbroken, section skipped")
        for n, title, item_lines in found or []:
            text = join_lines(item_lines, hyphenated)
            pages = sorted({p for p, _ in item_lines})
            items.append(item(file, "book_exercise", f"{ch}.{n}" if ch else str(n), text, pages,
                              chapter=int(ch) if ch else None, title=title if len(title) <= 100 else None,
                              **figure_fields(text, pages, fig["captions"], fig["thin"])))
        i = j
    return items, notes


def numbered(section: list[Line], start: re.Pattern) -> list[tuple[int, str, list[Line]]] | None:
    """Split at lines that start the next number. A lower number is a reference (text); a jump means
    the section is not what we think it is: None (0 items, never a wrong split)."""
    found: list[tuple[int, str, list[Line]]] = []
    for page, line in section:
        m = start.match(line)
        if m and int(m[1]) == len(found) + 1:
            found.append((int(m[1]), m[2].rstrip("."), [(page, line)]))
            continue
        if m and int(m[1]) > len(found) + 1:
            return None
        if found:
            found[-1][2].append((page, line))
    return found


def answer_sections(lines: list[Line]) -> tuple[list[Line], dict[int, set[int]]]:
    """Solutions collected at the end under "Question N.M:" headings: take them out of the text and
    remember their pages per question N."""
    kept, pages, current = [], defaultdict(set), None
    for page, line in lines:
        if m := ANSWER_SECTION.match(line):
            current = int(m[1])
        elif current is not None and any(f.match(line) for f in EXAM_FAMILIES):
            current = None  # a real question again
        if current is None:
            kept.append((page, line))
        else:
            pages[current].add(page)
    return kept, pages


def exam_items(file: str, lines: list[Line], cover: str, fig: dict, hyphenated: set[str]) -> list[dict]:
    lines, section_pages = answer_sections(lines)
    blocks, gaps = [], []
    for family in EXAM_FAMILIES:
        blocks, gaps = split_questions(lines, family)
        if blocks:
            break
    max_points = None
    for pattern in MAX_POINTS:
        if m := pattern.search(cover):
            max_points = int(m[1])
            break
    solution_file = bool({"solution", "solutions", "answers", "withanswers"} &
                         set(re.split(r"[^a-z]+", PurePosixPath(file).name.lower())))
    items = [question(file, n, header, body, solution_file, fig, hyphenated, section_pages.get(n, set()))
             for n, header, body in blocks]
    exam_warnings = list(gaps)
    if max_points is None:
        exam_warnings.append("max points not found on the cover page")
    elif items and all(it["points"] is not None for it in items) and sum(it["points"] for it in items) != max_points:
        exam_warnings.append(f"points add up to {sum(it['points'] for it in items)}, the cover says {max_points}")
    for it in items:
        it["max_points"], it["exam_id"] = max_points, exam_id(file)
        it["warnings"] = exam_warnings + it["warnings"]
        it["confidence"] = "low" if it["warnings"] else "high"
    return items


def split_questions(lines: list[Line], family: re.Pattern) -> tuple[list, list[str]]:
    blocks: list[tuple[int, Line, list[Line]]] = []
    gaps: list[str] = []
    for page, line in lines:
        m = family.match(line)
        if m and (n := int(m[1])) > (blocks[-1][0] if blocks else 0) and (blocks or n == 1):
            if blocks and n != blocks[-1][0] + 1:
                gaps.append(f"question numbering jumps from {blocks[-1][0]} to {n}")
            blocks.append((n, (page, line), []))
        elif blocks:
            blocks[-1][2].append((page, line))
    return blocks, gaps


def question(file: str, n: int, header: Line, body: list[Line], solution_file: bool, fig: dict,
             hyphenated: set[str], section_pages: set[int]) -> dict:
    rest = next(f for f in EXAM_FAMILIES if f.match(header[1])).match(header[1])[2]
    if not POINTS.search(rest) and body and POINTS.fullmatch(body[0][1]):  # "(20 points)" on its own line
        rest, body = f"{rest} {body[0][1]}", body[1:]
    points = parse_points(rest)
    title = POINTS.sub("", rest).strip(" :-")
    # "Q1.2 ..." or "1.2. ..." / "1.2 ..." (number + space or dot: "1.25W" and "1.5," are not sub-tasks)
    sub_style = re.compile(rf"^(?:Q{n}\.|{n}\.(?=\d+\.?\s))(\d+)\b")
    asked, answer_pages, in_answer, warnings = [header], set(), False, []
    for page, line in body:  # keep the question, drop marked answers (until the next sub-task)
        if ANSWER_SHEET.match(line):
            break
        is_sub = sub_style.match(line) or any(s.match(line) for s in SUB_STYLES)
        if is_sub:
            in_answer = False
        if (a := ANSWER.match(line)) and not is_sub:
            answer_pages.add(page)
            in_answer = not MC_ANSWER.match(a[1] or "")
            continue
        if in_answer:
            answer_pages.add(page)
        else:
            asked.append((page, line))
    if solution_file and not answer_pages:  # no marker: a (sub-)question that ends with its points
        asked, answer_pages = split_at_points(asked, sub_style)
    answer_pages |= section_pages
    solution_in_text = solution_file and not answer_pages
    if solution_in_text:
        warnings.append("answers are not marked: the text may include the solution")
    subs, sub_points = sub_tasks(asked, sub_style, warnings)
    if points is None and sub_points:
        points = sum(sub_points)
    elif points is not None and sub_points and sum(sub_points) != points:
        warnings.append(f"sub-task points add up to {sum(sub_points)}, not {points}")
    if points is None:
        warnings.append("points not found")
    text = join_lines(asked, hyphenated)
    pages = sorted({p for p, _ in asked})
    return item(file, "exam_question", str(n), text, pages, title=title if 0 < len(title) <= 60 and ". " not in title else None,
                subs=subs, points=points, sub_points=sub_points,
                solution_pages=sorted(answer_pages) or None, solution_in_text=solution_in_text, warnings=warnings,
                **figure_fields(text, pages, fig["captions"], fig["thin"]))


def split_at_points(asked: list[Line], sub_style: re.Pattern) -> tuple[list[Line], set[int]]:
    """When a (sub-)question's last line ends with its points ("... Justify. (5 pts)"), what follows up
    to the next sub-task is the solution. Points at the start ("(a) (4 pts) What ...") give no boundary."""
    kept, answer_pages, in_answer = asked[:1], set(), False
    for page, line in asked[1:]:
        if sub_style.match(line) or any(s.match(line) for s in SUB_STYLES):
            in_answer = False
        if in_answer:
            answer_pages.add(page)
            continue
        kept.append((page, line))
        in_answer = bool(ENDS_WITH_POINTS.search(line))
    return kept, answer_pages


def sub_tasks(asked: list[Line], q_style: re.Pattern, warnings: list[str]) -> tuple[list | None, list | None]:
    """Labels like a, b, c (or i, ii; or 1.1, 1.2) at line starts, only if they come in order."""
    for style in [q_style, *SUB_STYLES]:
        starts = [(i, m[1]) for i, (_, line) in enumerate(asked) if (m := style.match(line))]
        if starts:
            break
    else:
        return None, None
    labels = [label for _, label in starts]
    if labels.count("a") > 1:  # a) b) c) d) again and again: multiple-choice options, not sub-tasks
        return None, None
    if style is q_style:
        expected = [str(k) for k in range(1, len(labels) + 1)]
    else:
        expected = next((list(seq[:len(labels)]) for seq in SUB_SEQUENCES if seq[0] == labels[0]), None)
    if labels != expected:
        warnings.append(f"sub-task labels not in order: {labels}")
        return None, None
    bounds = [i for i, _ in starts] + [len(asked)]
    points = [parse_points(" ".join(line for _, line in asked[a:b])) for a, b in zip(bounds, bounds[1:])]
    return labels, points if all(p is not None for p in points) else None


def parse_points(text: str) -> int | None:
    """"(10 points)" -> 10, "(5+5 pts)" -> 10, "(5 x 2 points)" -> 10; None if there is none."""
    if not (m := POINTS.search(text)):
        return None
    expr = m[1].replace("×", "x").replace(" ", "")
    return sum(eval_product(term) for term in expr.split("+"))


def eval_product(term: str) -> int:
    result = 1
    for factor in term.split("x"):
        result *= int(factor)
    return result


def exam_id(file: str) -> str | None:
    """A date from the file name: "..._240113_..." -> 2024-01-13, "January2025" -> 2025-01; else None."""
    name = PurePosixPath(file).stem
    for yy, mm, dd in re.findall(r"(?<!\d)(\d{2})(\d{2})(\d{2})(?!\d)", name):
        if 1 <= int(mm) <= 12 and 1 <= int(dd) <= 31:
            return f"20{yy}-{mm}-{dd}"
    if m := re.search(r"(" + "|".join(MONTHS) + r")[\s_-]*(\d{4})", name, re.I):
        return f"{m[2]}-{MONTHS.index(m[1].lower()) + 1:02d}"
    return None


def item(file: str, kind: str, number: str, text: str, pages: list[int], **fields) -> dict:
    """One item with every field of the format; fields not set are null."""
    base = {"id": f"{file}#{number}", "kind": kind, "file": file, "exam_id": None, "chapter": None,
            "chapter_title": None, "number": number, "title": None, "text": text, "subs": None, "points": None,
            "sub_points": None, "max_points": None, "pages": pages, "solution_pages": None, "figure_refs": [],
            "figure_pages": None, "has_figure": False, "solution_in_text": False, "confidence": "high",
            "warnings": [], "reviewed": False}
    base.update(fields)
    if kind == "book_exercise":
        base["confidence"] = "low" if base["warnings"] else "high"
    return base


# --- the whole course -----------------------------------------------------------------------

def find_items(units: list[TextUnit], files: list[dict]) -> tuple[list[dict], list[str]]:
    by_file: dict[str, list[TextUnit]] = defaultdict(list)
    for u in units:
        by_file[u.file].append(u)
    items, notes = [], []
    for row in files:
        if row["doc_type"] not in ("book", "exam") or not row["pages"]:
            continue
        pages = file_pages(by_file[row["file"]])
        lines = file_lines(pages)
        hyphenated = {w.lower() for text in pages.values() for w in re.findall(r"\b[A-Za-z]+-[A-Za-z]+\b", text)}
        fig = {"captions": captions(lines), "thin": thin_pages(pages)}
        if row["doc_type"] == "book":
            found, file_notes = book_items(row["file"], lines, fig, hyphenated)
            notes += file_notes
        else:
            found = exam_items(row["file"], lines, pages.get(min(pages), ""), fig, hyphenated)
            if not found:
                notes.append(f"{row['file']}: no questions found (question format not recognised)")
        items += found
    return items, notes


EXTRACTED = ("text", "pages", "points")  # what a new extraction is compared on


def load_items(course: str) -> list[dict]:
    """The course's items; [] when nothing was found yet. A list = the format before this module."""
    path = exercises_path(course)
    data = json.loads(path.read_text()) if path.exists() else {"items": []}
    return data if isinstance(data, list) else data["items"]


def save_items(course: str, items: list[dict]) -> None:
    """Atomic write (temp file + os.replace), like the index: a reader never sees half a file."""
    path = exercises_path(course)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"course": course, "items": items}, ensure_ascii=False, indent=1))
    os.replace(tmp, path)


def change_items(course: str, ids: list[str], change) -> list[dict]:
    """Apply change(item) to the items with these ids and mark them reviewed, under the write lock.
    The extraction as it was is kept in "extracted", so a later ingest only reports a conflict when
    the material itself changed. Raises KeyError with the unknown ids."""
    with write_lock(exercises_path(course)):
        items = load_items(course)
        by_id = {it.get("id"): it for it in items}
        if unknown := [i for i in ids if i not in by_id]:
            raise KeyError(", ".join(unknown))
        for i in ids:
            it = by_id[i]
            it.setdefault("extracted", {k: it.get(k) for k in EXTRACTED})
            change(it)
        save_items(course, items)
        return [by_id[i] for i in ids]


def update_course(course: str, units: list[TextUnit], files: list[dict]) -> dict:
    """Find the items, merge with the existing file (reviewed items win), write it atomically.
    Returns {"files": {file: n}, "conflicts": [...], "notes": [...]}."""
    items, notes = find_items(units, files)
    with write_lock(exercises_path(course)):
        return _merge_and_save(course, items, notes)


def _merge_and_save(course: str, items: list[dict], notes: list[str]) -> dict:
    old_items = load_items(course)
    titles = {(it.get("file"), it.get("chapter")): it["chapter_title"] for it in old_items if it.get("chapter_title")}
    reviewed = {(it["file"], it["number"]): it for it in old_items if it.get("reviewed")}
    merged, conflicts = [], []
    for it in items:
        if it["chapter"] is not None:  # chapter titles are not in the text: keep the ones we already have
            it["chapter_title"] = titles.get((it["file"], it["chapter"])) or titles.get((None, it["chapter"]))
        kept = reviewed.pop((it["file"], it["number"]), None)
        if kept and any((kept.get("extracted") or kept).get(k) != it[k] for k in EXTRACTED):
            conflicts.append({"id": it["id"], "reason": "reviewed item differs from the new extraction; kept yours"})
        merged.append(kept or it)
    for kept in reviewed.values():
        conflicts.append({"id": kept["id"], "reason": "reviewed item not found any more; kept yours"})
        merged.append(kept)
    save_items(course, merged)
    counts: dict[str, int] = defaultdict(int)
    for it in merged:
        counts[it["file"]] += 1
    return {"files": dict(counts), "conflicts": conflicts, "notes": notes}
