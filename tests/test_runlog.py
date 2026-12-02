import json
import subprocess

import pytest

from course_rag import runlog
from course_rag.config import results_path


def git(repo, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A tiny git repo with src/, docs/ and one commit; runlog runs git inside it."""
    (tmp_path / "src").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "src/code.py").write_text("x = 1\n")
    (tmp_path / "docs/results.jsonl").write_text("")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "first")
    monkeypatch.setattr(runlog, "PACKAGE_DIR", tmp_path / "src")
    return tmp_path


def test_clean_repo_is_not_dirty(repo):
    info = runlog.git_info()
    assert info["git_dirty"] is False
    assert len(info["git_commit"]) >= 7


def test_changed_code_is_dirty(repo):
    (repo / "src/code.py").write_text("x = 2\n")
    assert runlog.git_info()["git_dirty"] is True


def test_changed_run_log_or_docs_is_not_dirty(repo):
    (repo / "docs/results.jsonl").write_text('{"run": 1}\n')
    (repo / "docs/glossary.md").write_text("notes")
    assert runlog.git_info()["git_dirty"] is False


def test_no_git_repo_gives_none_instead_of_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(runlog, "PACKAGE_DIR", tmp_path)
    assert runlog.git_info() == {"git_commit": None, "git_dirty": None}


def test_record_has_code_version_config_and_metrics(repo):
    record = runlog.make_record("ingest", "DAT575", {"model": "m"}, {"embed_s": 34.3},
                                iteration="0", label="baseline")
    assert record["run_id"].endswith(record["git_commit"])
    assert (record["kind"], record["iteration"], record["label"]) == ("ingest", "0", "baseline")
    assert record["config"] == {"model": "m"} and record["metrics"] == {"embed_s": 34.3}


def test_append_adds_one_json_line_and_keeps_old_runs(tmp_path):
    path = tmp_path / "docs/results.jsonl"
    runlog.append_record(path, {"run": 1})
    runlog.append_record(path, {"run": 2})
    assert [json.loads(line) for line in path.read_text().splitlines()] == [{"run": 1}, {"run": 2}]


def test_results_path_env_var_keeps_tests_away_from_the_real_file(tmp_path, monkeypatch):
    monkeypatch.setenv("COURSE_RAG_RESULTS", str(tmp_path / "r.jsonl"))
    assert results_path() == tmp_path / "r.jsonl"
