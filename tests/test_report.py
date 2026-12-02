from course_rag.report import pick_baseline, times_table


def ingest_run(label, embed_s, total_s, iteration=None, dirty=False):
    metrics = {"unzip_s": 0.1, "extract_s": 2.0, "chunk_s": 0.0, "embed_s": embed_s,
               "store_s": 0.2, "total_s": total_s}
    return {"kind": "ingest", "run_id": "2026-12-02T00:00:00Z-abc", "git_commit": "abc",
            "git_dirty": dirty, "iteration": iteration, "label": label, "course": "A", "metrics": metrics}


def test_baseline_is_first_clean_iteration_0():
    runs = [ingest_run("dev", 30, 32), ingest_run("dirty", 30, 32, "0", dirty=True),
            ingest_run("baseline", 40, 44, "0")]
    assert pick_baseline(runs)["label"] == "baseline"


def test_times_shows_share_and_speedup_vs_baseline():
    runs = [ingest_run("baseline", 40.0, 50.0, "0"), ingest_run("batch", 10.0, 20.0, "S1")]
    header, rows = times_table(runs)
    row = dict(zip(header, rows[1]))
    assert row["embed %"] == "50%"            # 10 of 20 s
    assert row["embed vs base"] == "4.00×"    # 40 s -> 10 s
    assert row["total vs base"] == "2.50×"    # 50 s -> 20 s: Amdahl, the rest did not get faster
