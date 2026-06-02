"""Kind vocabulary normalization (v0.3.0 #5n).

Per-chunk entity extraction has no shared vocabulary, so the same canonical
name can be assigned different ``kind`` values in different chunks
("PostgreSQL" -> ``technology`` here, ``system`` there). dedupe refuses to
merge across kinds (correctly), leaving the vault with split nodes.

:func:`normalize_kinds_for_vault` groups entities by their *normalized*
canonical (lowercased, punctuation/whitespace collapsed) and, for any group
spanning more than one kind, folds the minority kinds into the majority kind.
The tiebreak when counts are equal is deterministic: the alphabetically-first
kind wins. Folding that would create an exact (kind, canonical) duplicate
merges the rows instead (preserving edges via ``VaultRepo.merge_entities``).

Cross-spelling reconciliation ("Postgres" vs "PostgreSQL", which normalize to
different keys) is intentionally left to dedupe -- but once their kinds agree,
dedupe is free to merge them.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

import orjson
import typer

from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo

_KEY_RE = re.compile(r"[^a-z0-9]+")


def _norm_key(canonical: str) -> str:
    """Collapse a canonical to a case/punctuation-insensitive grouping key."""
    return _KEY_RE.sub(" ", (canonical or "").lower()).strip()


def normalize_kinds_for_vault(vault: str) -> dict[str, int]:
    """Reconcile cross-kind canonical collisions in ``vault``.

    Returns a summary dict: ``groups_reconciled`` (normalized-canonical groups
    that spanned >1 kind), ``entities_updated`` (rows whose kind was folded in
    place), ``entities_merged`` (rows merged into a same-kind twin).
    """
    repo = VaultRepo(vault_dir(vault) / ".cogvault" / "db.sqlite")
    repo.init()

    ents = repo.list_entities()
    # (kind, canonical) -> id, kept in sync as we fold so collisions resolve.
    kc_to_id: dict[tuple[str, str], int] = {(e["kind"], e["canonical"]): e["id"] for e in ents}

    groups: dict[str, list[dict]] = defaultdict(list)
    for e in ents:
        groups[_norm_key(e["canonical"])].append(e)

    groups_reconciled = 0
    entities_updated = 0
    entities_merged = 0

    for key, members in groups.items():
        if not key:
            continue
        kinds = {m["kind"] for m in members}
        if len(kinds) < 2:
            continue
        groups_reconciled += 1
        counts = Counter(m["kind"] for m in members)
        top = max(counts.values())
        # Deterministic tiebreak: alphabetically-first kind among the winners.
        major = sorted(k for k, c in counts.items() if c == top)[0]
        for m in members:
            if m["kind"] == major:
                continue
            src_key = (m["kind"], m["canonical"])
            tgt_key = (major, m["canonical"])
            twin_id = kc_to_id.get(tgt_key)
            if twin_id is not None and twin_id != m["id"]:
                # An exact (major, canonical) row already exists -> merge.
                repo.merge_entities(twin_id, m["id"])
                kc_to_id.pop(src_key, None)
                entities_merged += 1
            else:
                repo.update_entity_kind(m["id"], major)
                kc_to_id.pop(src_key, None)
                kc_to_id[tgt_key] = m["id"]
                entities_updated += 1

    return {
        "groups_reconciled": groups_reconciled,
        "entities_updated": entities_updated,
        "entities_merged": entities_merged,
    }


def normalize_kinds(
    vault: str = typer.Option(..., "--vault"),
):
    """Reconcile cross-kind canonical collisions for a vault's entities."""
    summary = normalize_kinds_for_vault(vault)
    typer.echo(orjson.dumps(summary).decode())
