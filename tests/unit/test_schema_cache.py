"""v0.3.0 #5p: schemas must be cached at module-import, not read from disk on
every persona invocation.

The crash this prevents: shipping a package upgrade (pipx install --force) while
a long-running ingest job is in flight briefly removes/recreates the schemas
directory. Any in-flight ``build_request`` then did ``read_text()`` on a missing
file and the chunk crashed with ``[Errno 2] No such file or directory``.

These tests simulate that race by pointing ``_SCHEMAS_DIR`` at a missing
location AFTER import and asserting the cached copy still serves.
"""

from __future__ import annotations

from cogvault.runners.dispatch import build_request
from cogvault.runners.personas import ALL_PERSONAS, load_schema


def test_schemas_dict_cached_at_module_import():
    from cogvault.runners.personas import SCHEMAS

    assert isinstance(SCHEMAS, dict)
    for p in ALL_PERSONAS.values():
        assert p["schema_name"] in SCHEMAS, p["schema_name"]
        assert isinstance(SCHEMAS[p["schema_name"]], dict)


def test_load_schema_immune_to_schemas_dir_removal(monkeypatch, tmp_path):
    from cogvault.runners import personas as personas_mod

    # Simulate a package reinstall wiping the schemas dir mid-job.
    monkeypatch.setattr(personas_mod, "_SCHEMAS_DIR", tmp_path / "gone")
    schema = load_schema("entity_set_v1")
    assert isinstance(schema, dict)
    assert schema.get("required") == ["entities"]


def test_build_request_survives_schemas_dir_removal(monkeypatch, tmp_path):
    from cogvault.runners import personas as personas_mod

    monkeypatch.setattr(personas_mod, "_SCHEMAS_DIR", tmp_path / "gone")
    req = build_request("entity_extractor", {"text": "Jane Doe joined ACME."})
    assert isinstance(req.schema, dict)
    assert req.schema.get("required") == ["entities"]
