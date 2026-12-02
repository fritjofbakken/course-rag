import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from course_rag import server
from course_rag.chunk import Chunk
from course_rag.embed import FakeEmbedder
from course_rag.index import save_index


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
    assert "f.pdf | p." in text                   # file and page for the citation


def test_unknown_course_is_rejected(mcp):
    with pytest.raises(ToolError, match="A"):    # the error names the valid course
        call(mcp, {"query": "x", "course": "B"})


def test_k_out_of_range_is_rejected(mcp):
    with pytest.raises(ToolError):
        call(mcp, {"query": "x", "k": 50})
