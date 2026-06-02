"""`cogvault reindex` command.

Re-derive one or more vault indexes from the canonical SQLite rows:

  * fts      -- rebuild chunks_fts from chunks
  * entities -- re-run entity extraction (Lane 2 personas; defaults to the
                full runner pool, --script-only forces deterministic
                ScriptRunner for offline/CI use)
  * graph    -- rebuild the per-vault graph artifacts
  * vectors  -- drop LanceDB and re-embed all live chunks. Triggers a
                fastembed download if the model isn't cached -- gate with
                ``--no-download`` or ``COGVAULT_NO_NETWORK=1`` for offline.
  * all      -- fts -> entities -> graph -> vectors
"""

from __future__ import annotations

import os
import shutil

import orjson
import typer

from cogvault.paths import vault_dir

_SCOPES = ("vectors", "fts", "graph", "entities", "all")


def reindex(
    vault: str = typer.Option(..., "--vault"),
    scope: str = typer.Option("all", "--scope"),
    script_only: bool = typer.Option(
        False,
        "--script-only/--no-script-only",
        help="Force ScriptRunner for entity extraction (offline / CI).",
    ),
    no_download: bool = typer.Option(
        False,
        "--no-download",
        help="Skip the actual re-embed in --scope vectors (just drops the "
        "LanceDB dir). Also honored via COGVAULT_NO_NETWORK=1.",
    ),
):
    """Reindex a vault."""
    if scope not in _SCOPES:
        typer.echo(orjson.dumps({"error": "invalid scope", "valid": list(_SCOPES)}).decode())
        raise typer.Exit(code=2)
    vd = vault_dir(vault)
    out: dict = {"vault": vault, "scope": scope, "steps": []}

    def _do_fts() -> None:
        from cogvault.storage.sqlite_repo import VaultRepo

        repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
        repo.init()
        with repo._conn() as c:
            c.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('delete-all')")
            c.execute(
                "INSERT INTO chunks_fts(rowid, text) "
                "SELECT id, text FROM chunks WHERE valid_to IS NULL"
            )
        out["steps"].append("fts:rebuilt")

    def _do_entities() -> None:
        from cogvault.cli.entities import extract_entities_for_vault

        s = extract_entities_for_vault(vault, script_only=script_only)
        out["steps"].append({"entities": s})

    def _do_graph() -> None:
        from cogvault.graph.builder import build_graph

        g = build_graph(vault)
        out["steps"].append({"graph": g["stats"]})

    def _do_vectors() -> None:
        from cogvault.config import load_vault_config
        from cogvault.storage.lance_repo import LanceRepo
        from cogvault.storage.sqlite_repo import VaultRepo

        lance_path = vd / ".cogvault" / "lance"
        if lance_path.exists():
            shutil.rmtree(lance_path)

        offline = no_download or bool(os.environ.get("COGVAULT_NO_NETWORK"))
        if offline:
            out["steps"].append("vectors:dropped (re-embed skipped: no-download)")
            return

        # Re-embed all live chunks. Local import keeps Embedder optional
        # for users who don't have the [ingest] extras installed: the
        # --no-download path above lets them still drop the index.
        from cogvault.ingest.embedder import Embedder

        cfg = load_vault_config(vault)
        repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
        repo.init()
        embedder = Embedder(
            cfg["ingest"]["embed_model"],
            batch_size=cfg["ingest"]["embed_batch_size"],
        )
        lance = LanceRepo(lance_path)
        lance.init(dim=embedder.dim)

        offset = 0
        batch_size = 256
        total = 0
        while True:
            chunks = repo.list_chunks(limit=batch_size, offset=offset)
            if not chunks:
                break
            vecs = embedder.embed([c["text"] for c in chunks])
            lance.upsert(
                [
                    {"chunk_id": c["id"], "source_id": c["source_id"], "vector": v}
                    for c, v in zip(chunks, vecs, strict=True)
                ]
            )
            offset += len(chunks)
            total += len(chunks)
        out["steps"].append(f"vectors:reembedded ({total} chunks)")

    if scope == "fts":
        _do_fts()
    elif scope == "graph":
        _do_graph()
    elif scope == "entities":
        _do_entities()
    elif scope == "vectors":
        _do_vectors()
    else:  # all
        _do_fts()
        _do_entities()
        _do_graph()
        _do_vectors()

    typer.echo(orjson.dumps(out).decode())
