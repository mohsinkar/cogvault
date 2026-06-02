import orjson
import typer

from cogvault.config import load_vault_config
from cogvault.paths import vault_dir
from cogvault.retrieval.cache import TTLCache, make_query_key
from cogvault.retrieval.fts import fts_search
from cogvault.retrieval.graph_walk import graph_walk, seed_entity_ids_from_text
from cogvault.retrieval.hybrid import fuse
from cogvault.retrieval.planner import plan_query
from cogvault.retrieval.vector import vector_search
from cogvault.storage.sqlite_repo import VaultRepo

_QUERY_CACHE = TTLCache(max_entries=2000, ttl_seconds=600)


def query(
    question: str = typer.Argument(...),
    vault: str = typer.Option(..., "--vault"),
    mode: str | None = typer.Option(None, "--mode"),
    k: int = typer.Option(12, "--k"),
    no_cache: bool = typer.Option(False, "--no-cache"),
):
    """Run a retrieval query and print top-k chunks as JSON."""
    cfg = load_vault_config(vault)
    rcfg = cfg["retrieval"]
    vd = vault_dir(vault)
    db = vd / ".cogvault" / "db.sqlite"
    lance = vd / ".cogvault" / "lance"
    repo = VaultRepo(db)
    repo.init()

    # available entity names -> planner
    ent_names = [e["canonical"] for e in repo.list_entities()]
    plan = plan_query(
        question,
        default_mode=rcfg.get("default_mode", "hybrid"),
        default_k=k,
        available_entity_names=ent_names,
    )
    if mode:
        plan.mode = mode

    cache_key = make_query_key(question, vault, plan.mode, plan.k)
    if not no_cache:
        hit = _QUERY_CACHE.get(cache_key)
        if hit is not None:
            typer.echo(orjson.dumps({"mode": plan.mode, "cached": True, "results": hit}).decode())
            return

    if plan.mode == "fts":
        results = fts_search(db, question, k=plan.k)
    elif plan.mode == "vector":
        from cogvault.ingest.embedder import Embedder

        e = Embedder(cfg["ingest"]["embed_model"])
        vec = e.embed([question])[0]
        results = vector_search(db, lance, vec, k=plan.k)
    elif plan.mode == "graph":
        seeds = seed_entity_ids_from_text(db, question)
        results = graph_walk(db, seeds, hops=1, k=plan.k)
    else:  # hybrid
        from cogvault.ingest.embedder import Embedder

        e = Embedder(cfg["ingest"]["embed_model"])
        vec = e.embed([question])[0]
        rankings = {
            "vector": vector_search(db, lance, vec, k=plan.k),
            "fts": fts_search(db, question, k=plan.k),
        }
        seeds = seed_entity_ids_from_text(db, question)
        if seeds:
            rankings["graph"] = graph_walk(db, seeds, hops=1, k=plan.k)
        weights = rcfg.get("hybrid_weights", {"vector": 0.55, "fts": 0.35, "graph": 0.10})
        results = fuse(rankings, weights, k=plan.k)

    if not no_cache:
        _QUERY_CACHE.set(cache_key, results)
    typer.echo(orjson.dumps({"mode": plan.mode, "cached": False, "results": results}).decode())
