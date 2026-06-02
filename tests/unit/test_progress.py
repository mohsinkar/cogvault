def test_append_and_tail(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    from cogvault.jobs.model import Job
    from cogvault.jobs.progress import ProgressWriter, tail_progress

    j = Job.create("ingest", {})
    w = ProgressWriter(j)
    w.emit(stage="walk", done=10, total=100)
    w.emit(stage="parse", done=5, total=10)
    events = list(tail_progress(j.id, follow=False))
    assert len(events) == 2 and events[1]["stage"] == "parse"
