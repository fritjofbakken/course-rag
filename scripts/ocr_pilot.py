"""OCR pilot (M39): what do two OCR engines read on near-empty figure slides, and how fast?

Not part of the product: renders ~10 pages from the F0 list, runs both engines, writes the text
to ~/.course-rag/inspect/ocr_pilot.md (private: course text) and prints a summary table.
- ocrmac: Apple Vision, macOS only.
- rapidocr: ONNX models (PaddleOCR), macOS / Windows / Linux, pip only.
Run: uv run --group ocr python scripts/ocr_pilot.py
"""

import sys
import time

import pypdfium2 as pdfium

from course_rag.config import courses_dir, data_dir

COURSE = "DAT575"
PAGES = [  # (file, PDF page): figure slides from F0 and the figure questions q46-q50
    ("Lectures/myL6-routers.pdf", 3),       # Output Queue States: a table as an image
    ("Lectures/myL6-routers.pdf", 4),       # Router Pipeline (q46: RC)
    ("Lectures/myL6-routers.pdf", 39),      # Crossbar Utilization (q47: formula)
    ("Lectures/myL6-routers.pdf", 45),      # FastTrackNoC graph (q49)
    ("Lectures/myL5-deadlocks.pdf", 20),    # Packet Buffer Flow Control (q12)
    ("Lectures/myL5-deadlocks.pdf", 36),    # Resource classes (q50)
    ("Lectures/myL7-allocators.pdf", 53),   # Wavefront allocator
    ("Lectures/myL1-intro-basicnetwork.pdf", 5),  # Dragonfly topology
    ("Lectures/myL2-topologies.pdf", 76),   # only the footer is text
    ("Lectures/myL4-flowcontrol.pdf", 66),  # only the footer is text
]
SCALE = 2  # render at 2x (144 dpi): small labels need the pixels


def render(file: str, page: int):
    pdf = pdfium.PdfDocument(courses_dir() / COURSE / file)
    return pdf[page - 1].render(scale=SCALE).to_pil()  # PDF pages are 1-based in our index


def ocr_mac(image) -> str:
    from ocrmac import ocrmac
    return "\n".join(text for text, _conf, _box in ocrmac.OCR(image).recognize())


_rapid = None


def ocr_rapid(image) -> str:
    global _rapid
    if _rapid is None:
        from rapidocr_onnxruntime import RapidOCR
        _rapid = RapidOCR()
    import numpy as np
    result, _ = _rapid(np.array(image))
    return "\n".join(text for _box, text, _score in (result or []))


ENGINES = {"ocrmac": ocr_mac, "rapidocr": ocr_rapid} if sys.platform == "darwin" else {"rapidocr": ocr_rapid}


def main() -> None:
    images = [(f, p, render(f, p)) for f, p in PAGES]
    for name, engine in ENGINES.items():  # warm up: loading the models is not counted per page
        t0 = time.perf_counter()
        engine(images[0][2])
        print(f"{name}: first call (model load + 1 page) {time.perf_counter() - t0:.2f} s", file=sys.stderr)

    lines, rows = ["# OCR pilot (private: course text)\n"], []
    for file, page, image in images:
        lines.append(f"\n## {file} p.{page}\n")
        row = [f"{file.split('/')[-1]} p.{page}"]
        for name, engine in ENGINES.items():
            t0 = time.perf_counter()
            text = engine(image)
            seconds = time.perf_counter() - t0
            lines.append(f"\n### {name} ({len(text)} chars, {seconds:.2f} s)\n```\n{text}\n```\n")
            row += [f"{len(text):>5}", f"{seconds:.2f}"]
        rows.append(row)

    out = data_dir() / "inspect" / "ocr_pilot.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines))
    header = ["page"] + [f"{n} {c}" for n in ENGINES for c in ("chars", "s")]
    print("  ".join(f"{h:>14}" for h in header))
    for row in rows:
        print("  ".join(f"{c:>14}" for c in row))
    print(f"\nText per page and engine -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
