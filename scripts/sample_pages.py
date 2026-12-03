"""F0+ (M41): draw a repeatable random sample of thin pages for the user to label by hand.

Thin page = less than MIN_REMAINING (100) chars left after boilerplate removal: the same rule that
Q12-A uses and that OCR (F3a) will run on, so the estimate is about exactly those pages.
The sample is drawn with a fixed seed and written down, so it can be repeated and checked.
Each sampled page is rendered to PNG (1024 px wide, as F2 will show it) so it can be viewed in VS Code.

Output (private, course content): ~/.course-rag/inspect/f0plus/
  sample.json   seed, population size, the sampled page ids
  labels.md     one entry per page: image link, extracted text, "valuable text: [ ] yes [ ] no"
  p*.png        the rendered pages
Run: uv run --group ocr python scripts/sample_pages.py
"""

import json
import random

import pypdfium2 as pdfium

from course_rag.boilerplate import MIN_REMAINING, find_boilerplate, strip_boilerplate
from course_rag.config import courses_dir, data_dir, index_path
from course_rag.index import load_index

SEED = 575  # same seed as the dev/test split (M36)
SAMPLE_SIZE = 30
WIDTH = 1024  # px, the display size planned for get_page_image (F2)


def thin_pages(chunks: list[dict]) -> list[dict]:
    by_file: dict[str, list[dict]] = {}
    for c in chunks:
        if c["page"] is not None:  # PDF pages only
            by_file.setdefault(c["file"], []).append(c)
    thin = []
    for file, pages in sorted(by_file.items()):
        found = find_boilerplate([c["text"] for c in pages])
        for c in sorted(pages, key=lambda c: c["page"]):
            left = strip_boilerplate(c["text"], found)
            if len(left) < MIN_REMAINING:
                thin.append({**c, "left": left})
    return thin


def main() -> None:
    chunks = load_index(index_path())["chunks"]
    population = thin_pages(chunks)
    sample = sorted(random.Random(SEED).sample(population, SAMPLE_SIZE), key=lambda c: (c["file"], c["page"]))

    out = data_dir() / "inspect" / "f0plus"
    out.mkdir(parents=True, exist_ok=True)
    (out / "sample.json").write_text(json.dumps({
        "seed": SEED, "rule": f"< {MIN_REMAINING} chars after boilerplate removal",
        "population": len(population), "sample": [c["id"] for c in sample]}, indent=1))

    lines = [f"# F0+ labels: {SAMPLE_SIZE} of {len(population)} thin pages (seed {SEED})\n\n",
             "For each page: look at the image. **Valuable text** = text in the image (not the title or footer)\n",
             "that would help answer a question if it could be searched (bullets, table, labels with meaning,\n",
             "a formula). Node numbers and axis ticks alone = no.\n"]
    for n, c in enumerate(sample, start=1):
        course, file, page = c["course"], c["file"], c["page"]
        name = f"p{n:02d}.png"
        pdf = pdfium.PdfDocument(courses_dir() / course / file)
        pdf_page = pdf[page - 1]
        pdf_page.render(scale=WIDTH / pdf_page.get_width()).to_pil().save(out / name)
        lines.append(f"\n## {n}. {file} p.{page}\n![]({name})\n\n"
                     f"Extracted text after boilerplate removal: `{' '.join(c['left'].split()) or '(nothing)'}`\n\n"
                     "- valuable text: [ ] yes [ ] no\n- note:\n")
    (out / "labels.md").write_text("".join(lines))
    print(f"{len(population)} thin pages; sampled {SAMPLE_SIZE} (seed {SEED}) -> {out / 'labels.md'}")


if __name__ == "__main__":
    main()
