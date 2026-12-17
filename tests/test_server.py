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
    with pytest.raises(ToolError, match="No course 'B' in the index. Available: A"):
        call(mcp, {"query": "x", "course": "B"})
    with pytest.raises(ToolError, match="No course 'B' in the index. Available: A"):
        asyncio.run(mcp.call_tool("get_page_image", {"course": "B", "file": "f.pdf", "page": 1}))


def test_course_is_a_plain_string_in_the_schema(mcp):
    """A1: no enum of course codes in the tool schema, so the server names no course."""
    for tool in asyncio.run(mcp.list_tools()):
        if "course" in tool.input_schema["properties"]:
            assert "enum" not in str(tool.input_schema["properties"]["course"])


def test_course_ingested_after_start_is_found_without_restart(mcp, tmp_path):
    fake = FakeEmbedder()
    chunk = Chunk(id="B:g.pdf:p1", course="B", file="g.pdf", text="new course", page=1, line_start=None, line_end=None)
    save_index(tmp_path / "index" / "index.json", "B", [chunk], fake.embed_documents([chunk.text]), fake.name)
    text = call(mcp, {"query": "new course", "course": "B", "k": 1}).content[0].text
    assert "B · g.pdf · PDF page 1" in text


def test_k_out_of_range_is_rejected(mcp):
    with pytest.raises(ToolError):
        call(mcp, {"query": "x", "k": 50})


def test_ocr_text_is_shown_labelled_inside_the_fence():
    hit = Hit(score=0.5, id="A:f.pdf:p2", course="A", file="f.pdf", text="Matrix Arbiter",
              page=2, line_start=None, line_end=None)
    text = server.format_hits([hit], frozenset({hit.id}), {hit.id: "Request 0\nGrant 0"})
    assert "Matrix Arbiter\n[OCR text, may contain errors]\nRequest 0\nGrant 0\n</course_text>" in text
    assert "[OCR text" not in server.format_hits([hit], frozenset({hit.id}))  # no OCR text: no label


def test_list_courses_returns_counts_as_json(mcp, tmp_path):
    import json
    fake = FakeEmbedder()
    chunks = [Chunk(id="B:g.pdf:p1", course="B", file="g.pdf", text="x", page=1, line_start=None, line_end=None),
              Chunk(id="B:run.cfg:L1-30", course="B", file="run.cfg", text="k = 8;", page=None, line_start=1, line_end=30)]
    save_index(tmp_path / "index" / "index.json", "B", chunks, fake.embed_documents([c.text for c in chunks]), fake.name)
    result = asyncio.run(mcp.call_tool("list_courses", {}))
    expected = {"courses": [
        {"course": "A", "files": 1, "pages": 3, "chunks": 3},
        {"course": "B", "files": 2, "pages": 1, "chunks": 2},  # a code file has chunks but no pages
    ]}
    assert len(result.content) == 1 and json.loads(result.content[0].text) == expected  # what the app reads
    assert asyncio.run(mcp.list_tools())[2].annotations.read_only_hint is True


# --- A6/A7: add_material + ingest_status (synthetic files in a temporary home folder) ---

@pytest.fixture
def home(mcp, tmp_path, monkeypatch):
    """HOME points at a temp folder (only paths inside it may be added); run log and OCR stay out."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("COURSE_RAG_RESULTS", str(tmp_path / "results.jsonl"))
    monkeypatch.setattr("course_rag.ocr.default_engine", lambda: None)
    return home


def tool_json(mcp, name, args):
    import json
    return json.loads(asyncio.run(mcp.call_tool(name, args)).content[0].text)


def add_and_wait(mcp, course, path) -> dict:
    import time
    job_id = tool_json(mcp, "add_material", {"course": course, "path": str(path)})["job_id"]
    for _ in range(200):
        status = tool_json(mcp, "ingest_status", {"job_id": job_id})
        if status["state"] != "running":
            return status
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def course_chunks(tmp_path, course):
    import json
    index = json.loads((tmp_path / "index" / "index.json").read_text())
    return [c for c in index["chunks"] if c["course"] == course]


def test_add_material_creates_a_course_that_is_found_without_restart(mcp, home, tmp_path):
    (home / "lec.md").write_text("Credit-based flow control counts free buffers.\n")
    status = add_and_wait(mcp, "NEW", home / "lec.md")
    assert status["state"] == "done" and status["added"] == ["lec.md"] and status["error"] is None
    assert status["pages_done"] == status["pages_total"] > 0
    assert "NEW" in [c["course"] for c in tool_json(mcp, "list_courses", {})["courses"]]
    assert "NEW · lec.md" in call(mcp, {"query": "flow control", "course": "NEW", "k": 1}).content[0].text
    assert '"label": "add_material"' in (tmp_path / "results.jsonl").read_text()  # ingest row logged


def test_adding_keeps_existing_files_and_other_courses(mcp, home, tmp_path):
    before_a = course_chunks(tmp_path, "A")
    (home / "a.md").write_text("first file\n")
    add_and_wait(mcp, "C", home / "a.md")
    folder = home / "week2"
    folder.mkdir()
    (folder / "b.md").write_text("second file\n")
    (folder / "talk.mp4").write_bytes(b"\0")
    status = add_and_wait(mcp, "C", folder)
    assert status["added"] == ["week2/b.md"]
    assert {"file": "*.mp4 (1 files)", "reason": "unsupported file type"} in status["skipped"]
    assert {c["file"] for c in course_chunks(tmp_path, "C")} == {"a.md", "week2/b.md"}  # a.md still there
    assert course_chunks(tmp_path, "A") == before_a  # another course is untouched


def test_duplicate_is_skipped_and_a_name_clash_never_overwrites(mcp, home, tmp_path):
    (home / "a.md").write_text("same content\n")
    add_and_wait(mcp, "C", home / "a.md")
    (home / "copy").mkdir()
    (home / "copy" / "other.md").write_text("same content\n")
    status = add_and_wait(mcp, "C", home / "copy" / "other.md")
    assert status["added"] == [] and status["skipped"][0]["reason"] == "already in the course (same SHA-256)"
    (home / "new").mkdir()
    (home / "new" / "a.md").write_text("different content\n")
    status = add_and_wait(mcp, "C", home / "new" / "a.md")
    assert status["added"] == [] and "not overwritten" in status["skipped"][0]["reason"]
    assert (tmp_path / "courses" / "C" / "a.md").read_text() == "same content\n"


def test_add_from_zip_refuses_zip_slip(mcp, home, tmp_path):
    import zipfile
    with zipfile.ZipFile(home / "export.zip", "w") as zf:
        zf.writestr("files/ok.md", "fine\n")
        zf.writestr("../evil.md", "escape\n")
    status = add_and_wait(mcp, "Z", home / "export.zip")
    assert status["added"] == ["ok.md"]  # the common folder "files/" is stripped, as in ingest
    assert {"file": "../evil.md", "reason": "unsafe path in zip (refused)"} in status["skipped"]
    assert not list(tmp_path.rglob("evil.md"))


def test_add_material_rejects_bad_input_at_once(mcp, home, tmp_path):
    (home / "tool.exe").write_bytes(b"\0")
    with pytest.raises(ToolError, match="Unsupported file type .exe"):
        tool_json(mcp, "add_material", {"course": "C", "path": str(home / "tool.exe")})
    outside = tmp_path / "outside.md"
    outside.write_text("x\n")
    with pytest.raises(ToolError, match="inside your home folder"):
        tool_json(mcp, "add_material", {"course": "C", "path": str(outside)})
    (home / "link.md").symlink_to(outside)  # a symlink is followed, so it cannot sneak out of home
    with pytest.raises(ToolError, match="inside your home folder"):
        tool_json(mcp, "add_material", {"course": "C", "path": str(home / "link.md")})
    with pytest.raises(ToolError, match="Invalid course code"):
        tool_json(mcp, "add_material", {"course": "../C", "path": str(home)})
    with pytest.raises(ToolError, match="Invalid course code"):
        tool_json(mcp, "add_material", {"course": "X" * 41, "path": str(home)})
    with pytest.raises(ToolError, match="No job"):
        tool_json(mcp, "ingest_status", {"job_id": "nope"})


def test_interrupted_index_write_leaves_the_old_index_intact(mcp, home, tmp_path, monkeypatch):
    index_file = tmp_path / "index" / "index.json"
    before = index_file.read_bytes()
    def crash(src, dst):
        raise OSError("disk full")  # the process dies between writing the temp file and the swap
    monkeypatch.setattr("course_rag.index.os.replace", crash)
    (home / "a.md").write_text("new course\n")
    status = add_and_wait(mcp, "C", home / "a.md")
    assert status["state"] == "failed" and "disk full" in status["error"]
    assert index_file.read_bytes() == before                  # old index untouched
    assert not (tmp_path / "index" / "index.json.tmp").exists()  # no temp file left behind
    assert "f.pdf" in call(mcp, {"query": "page 1", "course": "A", "k": 1}).content[0].text  # search still works


def test_writing_tool_is_not_marked_read_only(mcp):
    tools = {t.name: t for t in asyncio.run(mcp.list_tools())}
    assert tools["add_material"].annotations.read_only_hint is False
    assert tools["ingest_status"].annotations.read_only_hint is True


# --- pick_path: the macOS dialog is mocked, no real dialog opens in tests ---

@pytest.fixture
def osascript(home, monkeypatch):
    """Fake subprocess.run: set .result to what osascript would answer (or an exception to raise)."""
    import subprocess

    class Fake:
        result = None
        args = None

        def __call__(self, args, **kwargs):
            Fake.args = args
            if isinstance(Fake.result, Exception):
                raise Fake.result
            return Fake.result

    monkeypatch.setattr("course_rag.server.sys.platform", "darwin")
    monkeypatch.setattr("course_rag.server.subprocess.run", Fake())
    Fake.done = lambda code, out="", err="": subprocess.CompletedProcess([], code, out, err)
    return Fake


def test_pick_path_returns_the_chosen_file(mcp, home, osascript):
    (home / "x.zip").write_bytes(b"")
    osascript.result = osascript.done(0, f"{home}/x.zip\n")
    assert tool_json(mcp, "pick_path", {"kind": "file"}) == {"path": f"{home}/x.zip", "kind": "file"}
    assert osascript.args[0] == "osascript" and "choose file" in osascript.args[2]  # argument list, no shell


def test_pick_path_strips_the_trailing_slash_of_a_folder(mcp, home, osascript):
    (home / "week3").mkdir()
    osascript.result = osascript.done(0, f"{home}/week3/\n")
    assert tool_json(mcp, "pick_path", {"kind": "folder"}) == {"path": f"{home}/week3", "kind": "folder"}


def test_pick_path_cancel_is_not_an_error(mcp, home, osascript):
    osascript.result = osascript.done(1, err="execution error: User canceled. (-128)")
    assert tool_json(mcp, "pick_path", {"kind": "file"}) == {"path": None, "cancelled": True}


def test_pick_path_outside_home_is_rejected(mcp, home, osascript, tmp_path):
    (tmp_path / "outside.md").write_text("x\n")
    osascript.result = osascript.done(0, f"{tmp_path}/outside.md\n")
    with pytest.raises(ToolError, match="inside your home folder"):
        tool_json(mcp, "pick_path", {"kind": "file"})


def test_pick_path_timeout_is_an_error(mcp, home, osascript):
    import subprocess
    osascript.result = subprocess.TimeoutExpired("osascript", 300)
    with pytest.raises(ToolError, match="within 5 minutes"):
        tool_json(mcp, "pick_path", {"kind": "file"})


def test_list_files_gives_doc_type_pages_and_sha256(mcp, home):
    import hashlib
    (home / "mat").mkdir()
    (home / "mat" / "Lectures").mkdir()
    (home / "mat" / "Lectures" / "intro.md").write_text("Welcome.\n")
    (home / "mat" / "tenta.md").write_text("Question 1\n")
    add_and_wait(mcp, "C", home / "mat")
    files = tool_json(mcp, "list_files", {"course": "C"})["files"]
    assert [(f["file"], f["doc_type"], f["pages"]) for f in files] == [
        ("mat/Lectures/intro.md", "lecture", None), ("mat/tenta.md", "exam", None)]
    assert files[1]["sha256"] == hashlib.sha256(b"Question 1\n").hexdigest()
    with pytest.raises(ToolError, match="No course 'Q'"):
        tool_json(mcp, "list_files", {"course": "Q"})


# --- A5: exercise tools (items written directly; detection is tested in test_exercises.py) ---

@pytest.fixture
def exercises(mcp):
    from course_rag.exercises import item, save_items
    save_items("A", [
        item("f.pdf", "exam_question", "1", "Question 1 Routing", [1], title="Routing", points=40, max_points=100),
        item("f.pdf", "exam_question", "2", "Question 2 Flow", [2], points=None, max_points=100),
        item("book.pdf", "book_exercise", "2.1", "2.1 Cost.", [3], chapter=2),
    ])


def test_list_exercises_filters_by_kind_and_review(mcp, exercises):
    assert len(tool_json(mcp, "list_exercises", {"course": "A"})["items"]) == 3
    assert [i["number"] for i in tool_json(mcp, "list_exercises", {"course": "A", "kind": "book_exercise"})["items"]] == ["2.1"]
    assert tool_json(mcp, "list_exercises", {"course": "A", "include_unreviewed": False})["items"] == []


def test_list_exercises_without_a_file_is_empty_not_an_error(mcp):
    assert tool_json(mcp, "list_exercises", {"course": "A"}) == {"items": []}
    with pytest.raises(ToolError, match="No course 'Q'"):
        tool_json(mcp, "list_exercises", {"course": "Q"})


def test_exam_weights_share_per_question(mcp, exercises):
    exam = tool_json(mcp, "exam_weights", {"course": "A"})["exams"][0]
    assert [(q["number"], q["points"], q["share"]) for q in exam["questions"]] == [("1", 40, 0.4), ("2", None, None)]
    assert exam["points_sum"] is None  # one question has no points: no sum rather than a wrong one


def test_mark_reviewed_and_edit_exercise_write_and_keep_the_extraction(mcp, exercises):
    from course_rag.exercises import load_items
    assert tool_json(mcp, "mark_reviewed", {"course": "A", "ids": ["f.pdf#1"]}) == {"updated": 1, "reviewed": True}
    edited = tool_json(mcp, "edit_exercise", {"course": "A", "id": "f.pdf#2", "points": 60, "text": "Fixed."})["item"]
    assert edited["points"] == 60 and edited["reviewed"] and edited["edited"] == ["points", "text"]
    saved = {i["id"]: i for i in load_items("A")}
    assert saved["f.pdf#1"]["reviewed"] and saved["f.pdf#2"]["extracted"]["text"] == "Question 2 Flow"
    with pytest.raises(ToolError, match="No exercise with id"):
        tool_json(mcp, "mark_reviewed", {"course": "A", "ids": ["nope"]})
    with pytest.raises(ToolError, match="Nothing to change"):
        tool_json(mcp, "edit_exercise", {"course": "A", "id": "f.pdf#1"})
    tools = {t.name: t for t in asyncio.run(mcp.list_tools())}
    assert tools["edit_exercise"].annotations.read_only_hint is False
    assert tools["list_exercises"].annotations.read_only_hint is True
