"""`cogvault forget` command.

Soft-delete or hard-purge a source from a vault. Soft delete sets
``valid_to=now`` on the source, its chunks, and edges whose evidence is
in those chunks (bi-temporal model). Hard delete (``--purge``) removes
the rows outright. In both cases the matching vector rows in LanceDB are
deleted via ``delete_by_chunk_ids``.
"""

from __future__ import annotations

import orjson
import typer

from cogvault.paths import vault_dir
from cogvault.storage.lance_repo import LanceRepo
from cogvault.storage.sqlite_repo import VaultRepo


def forget(
    path: str = typer.Argument(...),
    vault: str = typer.Option(..., "--vault"),
    purge: bool = typer.Option(False, "--purge"),
):
    """Forget a source from a vault."""
    vd = vault_dir(vault)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    src = repo.get_source_by_path(path)
    if not src:
        typer.echo(orjson.dumps({"error": "source not found", "path": path}).decode())
        raise typer.Exit(code=1)
    if purge:
        chunk_ids = repo.hard_delete_source(src["id"])
    else:
        chunk_ids = repo.soft_delete_source(src["id"])
    if chunk_ids:
        lance = LanceRepo(vd / ".cogvault" / "lance")
        try:
            lance.delete_by_chunk_ids(chunk_ids)
        except Exception:
            # lance table may not exist if vault never ingested
            pass
    typer.echo(
        orjson.dumps(
            {
                "forgotten": src["path"],
                "chunks": len(chunk_ids),
                "mode": "purge" if purge else "soft",
            }
        ).decode()
    )
