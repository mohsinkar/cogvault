from cogvault.runners.personas import ALL_PERSONAS, load_schema, render_user


def test_all_three_personas_registered():
    assert set(ALL_PERSONAS.keys()) == {
        "classifier",
        "entity_extractor",
        "edge_inferrer",
        "answerer",
        "dedup_proposer",
    }


def test_each_persona_has_required_fields():
    for name, p in ALL_PERSONAS.items():
        assert p["name"] == name
        assert isinstance(p["schema_name"], str) and p["schema_name"]
        assert isinstance(p["system_prompt"], str) and p["system_prompt"]
        assert isinstance(p["user_template"], str) and p["user_template"]
        assert isinstance(p["input_keys"], list)


def test_each_persona_schema_loads():
    for _name, p in ALL_PERSONAS.items():
        schema = load_schema(p["schema_name"])
        assert isinstance(schema, dict)
        # JSON schema basic sanity
        assert "type" in schema or "$schema" in schema or "properties" in schema


def test_render_user_substitutes_inputs():
    rendered = render_user(
        "classifier",
        {"filename": "main.py", "text": "def foo()", "mime_type": "text/x-python"},
    )
    assert "main.py" in rendered or "py" in rendered


def test_render_user_missing_keys_default_empty():
    # Should not raise if some input keys are missing
    rendered = render_user("entity_extractor", {})
    assert isinstance(rendered, str)
