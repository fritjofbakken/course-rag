import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from course_rag import server
from course_rag.chunk import Chunk
from course_rag.embed import FakeEmbedder
from course_rag.index import save_index
from course_rag.search import Hit


@pytest.fixture
def mcp(tmp_path, monkeypatch):
    """A server over a tiny index in a temp folder, with FakeEmbedder instead of Ollama."""
    monkeypatch.setenv("COURSE_RAG_HOME", str(tmp_path))
    fake = FakeEmbedder()
    chunks = [Chunk(id=f"A:f.pdf:p{p}", course="A", file="f.pdf", text=f"page {p}",
                    page=p, line_start=None, line_end=None) for p in (1, 2, 3)]
    save_index(tmp_path / "index" / "index.json", "A", chunks, fake.embed_documents([c.text for c in chunks]), fake.name)
    monkeypatch.setattr(server, "OllamaEmbedder", lambda model: fake)
    return server.create_server()


def call(mcp, args):
    return asyncio.run(mcp.call_tool("search_notes", args))


def test_tool_is_listed_with_description_and_schema(mcp):
    tool = asyncio.run(mcp.list_tools())[0]
    assert tool.name == "search_notes"
    assert tool.description.startswith("Semantic search")  # docstring, indent stripped
    assert tool.input_schema["required"] == ["query"]
    assert tool.annotations.read_only_hint is True


def test_search_returns_cited_hits(mcp):
    text = call(mcp, {"query": "page 2", "course": "A", "k": 2}).content[0].text
    assert text.count("<course_text>") == 2      # k hits, each fenced as data
    assert "f.pdf · PDF page 2" in text           # T1: says explicitly that it is the PDF page
    assert "cite as: (f.pdf, p.2)" in text        # T1: a citation Claude can copy as is


def test_code_hits_are_cited_by_line_range():
    hit = Hit(score=0.5, id="A:run.cfg:L1-30", course="A", file="Labs/run.cfg", text="k = 8;",
                     page=None, line_start=1, line_end=30)
    text = server.format_hits([hit])
    assert "Labs/run.cfg · lines 1-30" in text and "cite as: (Labs/run.cfg, lines 1-30)" in text


def test_thin_pages_are_flagged_as_figures(mcp):
    text = call(mcp, {"query": "page 2", "course": "A", "k": 1}).content[0].text
    assert "· figure: likely" in text  # "page 2" is far below MIN_REMAINING chars of real text


def test_get_page_image_returns_text_and_a_png(mcp, tmp_path):
    import pypdfium2 as pdfium
    pdf = tmp_path / "courses" / "A" / "f.pdf"
    pdf.parent.mkdir(parents=True)
    doc = pdfium.PdfDocument.new()
    for _ in range(3):
        doc.new_page(720, 540)
    doc.save(pdf)
    content = asyncio.run(mcp.call_tool("get_page_image", {"course": "A", "file": "f.pdf", "page": 2})).content
    assert content[0].type == "text" and "cite as: (f.pdf, p.2)" in content[0].text
    assert content[1].type == "image" and content[1].mime_type == "image/png"


def test_get_page_image_rejects_a_missing_page(mcp):
    with pytest.raises(ToolError, match="pages 1-3"):
        asyncio.run(mcp.call_tool("get_page_image", {"course": "A", "file": "f.pdf", "page": 9}))


def test_unknown_course_is_rejected(mcp):
    with pytest.raises(ToolError, match="A"):    # the error names the valid course
        call(mcp, {"query": "x", "course": "B"})


def test_k_out_of_range_is_rejected(mcp):
    with pytest.raises(ToolError):
        call(mcp, {"query": "x", "k": 50})


def test_ocr_text_is_shown_labelled_inside_the_fence():
    hit = Hit(score=0.5, id="A:f.pdf:p2", course="A", file="f.pdf", text="Matrix Arbiter",
              page=2, line_start=None, line_end=None)
    text = server.format_hits([hit], frozenset({hit.id}), {hit.id: "Request 0\nGrant 0"})
    assert "Matrix Arbiter\n[OCR text, may contain errors]\nRequest 0\nGrant 0\n</course_text>" in text
    assert "[OCR text" not in server.format_hits([hit], frozenset({hit.id}))  # no OCR text: no label
