"""Tests for ``cogvault.runners.dispatch.build_request`` (v0.1.4 #5k).

Pre-v0.1.4 the CLI commands built ``RunnerRequest`` with just
``input={"text": chunk_text}``, so ClaudeCliRunner's
``_build_structured_flags`` returned ``(None, None)`` (no schema) and the
fallback ``_prompt_from_request`` handed claude a bare chunk -- which
claude treated as a chat turn and answered conversationally.

These tests pin the contract that the dispatch helper:
  1. Renders the persona's ``user_template`` and sets it as ``input["prompt"]``.
  2. Attaches the persona's ``system_prompt`` and ``expected_output_schema``.
  3. Loads ``RunnerRequest.schema`` from the persona's named schema file.
  4. Preserves the raw input fields so :class:`ScriptRunner` (which reads
     ``input["text"]`` / ``input["entities"]`` directly) still works.
"""

from __future__ import annotations

from cogvault.runners.dispatch import build_request
from cogvault.runners.script_runner import ScriptRunner


def test_build_request_includes_prompt_and_schema():
    req = build_request(
        "entity_extractor",
        {
            "text": "Jane Doe joined ACME",
            "vault_name": "v",
            "archetype": "general",
            "document_title": "test.md",
            "chunks_block": "## Chunk 0\nJane Doe joined ACME",
        },
    )
    assert "prompt" in req.input
    assert "system_prompt" in req.input
    assert req.input["expected_output_schema"] == "entity_set_v1"
    assert req.schema is not None
    # rendered prompt must have substituted the chunks_block placeholder
    assert "Jane Doe joined ACME" in req.input["prompt"]
    # raw text still present for ScriptRunner fallback
    assert req.input["text"] == "Jane Doe joined ACME"


def test_build_request_no_unfilled_placeholders():
    """All ``{placeholder}`` tokens in the rendered prompt must have been
    substituted -- if a CLI forgets an input_key the template falls back to
    "" via render_user, not a leftover ``{key}`` literal."""
    req = build_request(
        "entity_extractor",
        {
            "text": "x",
            "vault_name": "v",
            "archetype": "general",
            "document_title": "t",
            "chunks_block": "c",
        },
    )
    # crude but sufficient: no '{word}' style braces should survive
    import re

    leftovers = re.findall(r"\{[a-z_]+\}", req.input["prompt"])
    assert not leftovers, f"unfilled placeholders: {leftovers}"


def test_script_runner_still_works_with_build_request():
    req = build_request(
        "entity_extractor",
        {
            "text": "Jane Doe joined ACME",
            "vault_name": "v",
            "archetype": "general",
            "document_title": "x",
            "chunks_block": "x",
        },
    )
    res = ScriptRunner().invoke(req)
    assert res.error is None
    canonicals = {e["canonical"] for e in res.output["entities"]}
    assert "Jane Doe" in canonicals


def test_build_request_for_edge_inferrer_carries_entities_for_script_runner():
    """edge_inferrer ScriptRunner handler reads ``input['entities']`` --
    build_request must keep that key alongside the rendered pairs_block."""
    ents = [
        {"id": 1, "kind": "person", "canonical": "Jane"},
        {"id": 2, "kind": "org", "canonical": "ACME"},
    ]
    req = build_request(
        "edge_inferrer",
        {
            "vault_name": "v",
            "edge_types_block": "- works-at",
            "pairs_block": "0: Jane <-> ACME",
            "text": "Jane joined ACME",
            "entities": ents,
        },
    )
    assert req.input["entities"] == ents
    assert "pair" in req.input["prompt"].lower() or "works-at" in req.input["prompt"]
    assert req.input["expected_output_schema"] == "edge_set_v1"


def test_build_request_for_answerer():
    req = build_request(
        "answerer",
        {
            "question": "Who leads ACME?",
            "chunks_block": "[^1]\nJane leads ACME.",
            "chunks": [{"chunk_id": 1, "text": "Jane leads ACME."}],
        },
    )
    assert req.input["expected_output_schema"] == "chat_answer_v1"
    assert "Who leads ACME?" in req.input["prompt"]
    # raw chunks list preserved for ScriptRunner._answer
    assert req.input["chunks"][0]["chunk_id"] == 1


def test_build_request_for_dedup_proposer():
    ents = [
        {"id": 1, "kind": "person", "canonical": "Jane Doe"},
        {"id": 2, "kind": "person", "canonical": "Jane M Doe"},
    ]
    req = build_request(
        "dedup_proposer",
        {
            "entities_block": "1: (person) Jane Doe\n2: (person) Jane M Doe",
            "entities": ents,
        },
    )
    assert req.input["expected_output_schema"] == "dedup_proposals_v1"
    # ScriptRunner.dedup_proposer reads input['entities']
    assert req.input["entities"] == ents
    # rendered prompt has the entities_block content
    assert "Jane M Doe" in req.input["prompt"]
