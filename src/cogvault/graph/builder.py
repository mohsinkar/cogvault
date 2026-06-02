import orjson

from cogvault.paths import vault_dir
from cogvault.storage.sqlite_repo import VaultRepo


def build_graph(vault_name: str) -> dict:
    """Build deterministic graph.json snapshot from SQLite entities + edges."""
    vd = vault_dir(vault_name)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    ents = repo.list_entities()
    edges = repo.list_edges()
    nodes = [
        {
            "id": e["id"],
            "kind": e["kind"],
            "canonical": e["canonical"],
            "aliases": (e["aliases"] or "").split(",") if e["aliases"] else [],
            "first_seen": e["first_seen"],
        }
        for e in ents
    ]
    edge_dicts = [
        {
            "id": e["id"],
            "src": e["src_entity_id"],
            "dst": e["dst_entity_id"],
            "kind": e["kind"],
            "evidence_chunk_id": e["evidence_chunk_id"],
            "valid_from": e["valid_from"],
        }
        for e in edges
    ]
    out = {
        "vault": vault_name,
        "nodes": nodes,
        "edges": edge_dicts,
        "stats": {"node_count": len(nodes), "edge_count": len(edge_dicts)},
    }
    target = vd / ".cogvault" / "graph.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_bytes(orjson.dumps(out, option=orjson.OPT_INDENT_2))
    tmp.replace(target)  # atomic on POSIX, near-atomic on Windows
    return out
