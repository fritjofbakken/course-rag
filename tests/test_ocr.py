import pypdfium2 as pdfium

from course_rag.chunk import Chunk
from course_rag.ocr import add_ocr_text, cached_ocr_text, ocr_page


class FakeOcr:
    """Counts calls instead of reading pixels: no OCR model needed in tests or CI."""
    name = "fake"

    def __init__(self) -> None:
        self.calls = 0

    def read(self, image) -> str:
        self.calls += 1
        return f"text {self.calls} ({image.width} px)"


def make_pdf(tmp_path, monkeypatch):
    monkeypatch.setenv("COURSE_RAG_HOME", str(tmp_path))
    path = tmp_path / "courses" / "A" / "L1.pdf"
    path.parent.mkdir(parents=True)
    doc = pdfium.PdfDocument.new()
    doc.new_page(720, 540)  # a 4:3 slide in points
    doc.save(path)


def test_ocr_renders_at_2x_and_caches(tmp_path, monkeypatch):
    make_pdf(tmp_path, monkeypatch)
    engine = FakeOcr()
    first = ocr_page("A", "L1.pdf", 1, engine)
    assert first == "text 1 (1440 px)"  # 720 pt at scale 2
    assert ocr_page("A", "L1.pdf", 1, engine) == first  # second call comes from the cache
    assert engine.calls == 1


def test_only_thin_pdf_pages_get_ocr_text(tmp_path, monkeypatch):
    make_pdf(tmp_path, monkeypatch)
    footer = "DAT575 - Lecture 1"
    chunks = [
        Chunk("a", "A", "L1.pdf", f"{'real text ' * 15}\n{footer}", page=1),  # 150 chars: not thin
        Chunk("b", "A", "L1.pdf", f"Router Pipeline\n{footer}", page=1),  # title + footer: thin
        Chunk("c", "A", "L1.pdf", f"Crossbar\n{footer}", page=1),  # thin
        Chunk("d", "A", "run.cfg", "k = 8;", line_start=1, line_end=1),  # not a PDF page: never OCR
    ]
    texts = [c.text for c in chunks]
    engine = FakeOcr()
    out, n = add_ocr_text("A", chunks, texts, engine)
    assert n == 2
    assert out[0] == texts[0] and out[3] == texts[3]
    assert out[1] == f"{texts[1]}\n\ntext 1 (1440 px)"
    assert engine.calls == 1  # b and c point at the same page here, so the second comes from the cache


def test_cached_ocr_text_reads_the_cache_and_never_runs_an_engine(tmp_path, monkeypatch):
    make_pdf(tmp_path, monkeypatch)
    assert cached_ocr_text("A", "L1.pdf", 1) is None  # never OCR'd (e.g. ingest --ocr 0)
    ocr_page("A", "L1.pdf", 1, FakeOcr())
    assert cached_ocr_text("A", "L1.pdf", 1) == "text 1 (1440 px)"
    assert cached_ocr_text("A", "gone.pdf", 1) is None  # PDF missing: no crash
