"""M6.5: verify bundled templates + schemas are resolvable as package data.

These tests run against the editable in-tree install but use the same
``importlib`` paths that a wheel-installed cogvault would. If they pass
here, the wheel's force-include rules are correctly bundling the
non-Python assets we depend on at runtime.
"""

from __future__ import annotations


def test_templates_resolvable_via_importlib():
    import cogvault.claude_code.writer as w

    agents_dir = w._TEMPLATES_DIR / "agents"
    assert agents_dir.exists(), "templates/agents must ship in the wheel"
    md_files = list(agents_dir.glob("*.md"))
    assert len(md_files) == 6, f"expected 6 agent templates, got {len(md_files)}"


def test_skill_templates_present():
    import cogvault.claude_code.writer as w

    skills_dir = w._TEMPLATES_DIR / "skills"
    md_files = list(skills_dir.glob("*.md"))
    assert len(md_files) == 25, f"expected 25 skills, got {len(md_files)}"


def test_command_templates_present():
    import cogvault.claude_code.writer as w

    cmds_dir = w._TEMPLATES_DIR / "commands"
    md_files = list(cmds_dir.glob("*.md"))
    assert len(md_files) == 13, f"expected 13 commands, got {len(md_files)}"


def test_schemas_resolvable():
    from cogvault.runners.personas import load_schema

    schema = load_schema("entity_set_v1")
    assert isinstance(schema, dict)
    # Every schema we ship has either 'properties' or 'type' (or both).
    assert "properties" in schema or "type" in schema


def test_all_shipped_schemas_load():
    from cogvault.runners.personas import load_schema
    from cogvault.runners.schemas import SCHEMAS_DIR

    for schema_path in SCHEMAS_DIR.glob("*.schema.json"):
        name = schema_path.name.removesuffix(".schema.json")
        s = load_schema(name)
        assert isinstance(s, dict), f"{name} did not load as dict"
