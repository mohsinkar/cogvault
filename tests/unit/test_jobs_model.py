def test_create_and_load_job(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    from cogvault.jobs.model import Job

    j = Job.create(kind="ingest", spec={"path": "/x"})
    assert j.state == "queued"
    j2 = Job.load(j.id)
    assert j2.spec["path"] == "/x"


def test_state_transitions(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    from cogvault.jobs.model import Job

    j = Job.create("ingest", {})
    j.set_state("running")
    j.set_state("done")
    j2 = Job.load(j.id)
    assert j2.state == "done"
