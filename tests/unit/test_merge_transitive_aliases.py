"""Transitive alias preservation across dedupe merge chains (v0.1.2 #5i).

Pre-fix ``merge_entities(keeper, drop)`` carried only the drop's
canonical to the keeper. Chain: seed three duplicates, propose 15->14 +
14->13, apply: after 15->14, entity 14 holds alias "Jane M. Doe"; then
14->13 fires and keeper 13 only inherits "Jane M Doe" (14's canonical),
losing "Jane M. Doe". The fix unions the drop's existing aliases too.
"""

from __future__ import annotations

from cogvault.storage.sqlite_repo import VaultRepo


def test_merge_unions_drop_aliases_into_keeper(tmp_path):
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    a = repo.upsert_entity("person", "Jane Doe")
    b = repo.upsert_entity("person", "Jane M Doe", aliases=["JD"])

    repo.merge_entities(a, b)

    surviving = [e for e in repo.list_entities() if e["id"] == a][0]
    aliases = (surviving["aliases"] or "").split(",")
    assert "Jane M Doe" in aliases
    assert "JD" in aliases  # drop's existing alias preserved


def test_merge_chain_preserves_all_canonicals(tmp_path):
    """Seed three duplicates; chain two merges; assert keeper accumulates
    ALL the dropped canonicals (transitively)."""
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    e13 = repo.upsert_entity("person", "Jane Doe")
    e14 = repo.upsert_entity("person", "Jane M Doe")
    e15 = repo.upsert_entity("person", "Jane M. Doe")

    # First: drop 15 into 14.
    repo.merge_entities(e14, e15)

    # Then: drop 14 into 13. Keeper 13 should now hold BOTH
    # "Jane M Doe" (14's canonical) AND "Jane M. Doe" (14's alias from
    # the earlier merge).
    repo.merge_entities(e13, e14)

    surviving = [e for e in repo.list_entities() if e["id"] == e13][0]
    aliases = (surviving["aliases"] or "").split(",")
    assert "Jane M Doe" in aliases
    assert "Jane M. Doe" in aliases, f"transitive alias lost; got aliases={aliases!r}"


def test_merge_dedups_and_skips_keeper_canonical(tmp_path):
    """Merging should not duplicate aliases or insert the keeper's own
    canonical as an alias of itself."""
    repo = VaultRepo(tmp_path / "v.db")
    repo.init()
    a = repo.upsert_entity("person", "Jane Doe", aliases=["JD", "Jane M Doe"])
    b = repo.upsert_entity("person", "Jane M Doe", aliases=["JD", "Jane Doe"])

    repo.merge_entities(a, b)
    surviving = [e for e in repo.list_entities() if e["id"] == a][0]
    aliases = [s for s in (surviving["aliases"] or "").split(",") if s]
    # No duplicates.
    assert sorted(aliases) == sorted(set(aliases))
    # Keeper's own canonical never becomes one of its own aliases.
    assert "Jane Doe" not in aliases
