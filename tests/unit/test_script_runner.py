from cogvault.runners.base import RunnerRequest
from cogvault.runners.script_runner import ScriptRunner


def test_classifier_resume_by_filename():
    r = ScriptRunner()
    res = r.invoke(
        RunnerRequest(persona="classifier", input={"filename": "Jane_Doe_resume.pdf", "text": ""})
    )
    assert res.error is None
    assert res.output["archetype"] == "resume"


def test_classifier_code_by_ext():
    r = ScriptRunner()
    res = r.invoke(RunnerRequest(persona="classifier", input={"filename": "main.py", "text": "x"}))
    assert res.output["archetype"] == "code"


def test_classifier_default_general():
    r = ScriptRunner()
    res = r.invoke(
        RunnerRequest(persona="classifier", input={"filename": "notes.txt", "text": "x"})
    )
    assert res.output["archetype"] == "general"


def test_entity_extractor_finds_people_orgs_dates():
    r = ScriptRunner()
    text = "Jane Doe joined ACME in 2024 to work with John Smith."
    res = r.invoke(RunnerRequest(persona="entity_extractor", input={"text": text}))
    kinds = {(e["kind"], e["canonical"]) for e in res.output["entities"]}
    assert ("person", "Jane Doe") in kinds
    assert ("person", "John Smith") in kinds
    assert ("org", "ACME") in kinds
    assert ("date", "2024") in kinds


def test_edge_inferrer_creates_proximity_edges():
    r = ScriptRunner()
    text = "Jane Doe joined ACME in 2024."
    ents = [
        {"id": 1, "kind": "person", "canonical": "Jane Doe"},
        {"id": 2, "kind": "org", "canonical": "ACME"},
        {"id": 3, "kind": "date", "canonical": "2024"},
    ]
    res = r.invoke(RunnerRequest(persona="edge_inferrer", input={"text": text, "entities": ents}))
    edges = res.output["edges"]
    assert any(e["src_id"] == 1 and e["dst_id"] == 2 for e in edges)


def test_unknown_persona_returns_error():
    r = ScriptRunner()
    res = r.invoke(RunnerRequest(persona="nope", input={}))
    assert res.error is not None
