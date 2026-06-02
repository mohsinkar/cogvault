import shutil
from pathlib import Path

import orjson
import typer

from cogvault.config import load_config
from cogvault.ingest.embedder import Embedder
from cogvault.paths import vault_dir
from cogvault.storage.lance_repo import LanceRepo
from cogvault.storage.registry import Registry
from cogvault.storage.sqlite_repo import VaultRepo

vault_app = typer.Typer(help="Vault management commands")


@vault_app.command("create")
def create(name: str, archetype: str = typer.Option("general", "--archetype")):
    vd = vault_dir(name)
    vd.mkdir(parents=True, exist_ok=True)
    (vd / "notes").mkdir(exist_ok=True)
    (vd / ".cogvault").mkdir(exist_ok=True)
    repo = VaultRepo(vd / ".cogvault" / "db.sqlite")
    repo.init()
    cfg = load_config()
    embedder = Embedder(cfg["ingest"]["embed_model"])
    LanceRepo(vd / ".cogvault" / "lance").init(dim=embedder.dim)
    Registry.load().add_vault(name, archetype)
    typer.echo(f"vault '{name}' created at {vd}")


@vault_app.command("list")
def list_vaults():
    for v in Registry.load().vaults():
        typer.echo(f"{v['name']}\t{v.get('archetype', '-')}\t{v.get('created_at', '-')}")


@vault_app.command("rebuild")
def rebuild(name: str):
    """Re-derive indexes from existing data. For v0 this is reindex --scope all."""
    from cogvault.cli.reindex import reindex

    reindex(vault=name, scope="all", script_only=True)


@vault_app.command("export")
def export(name: str, out: str = typer.Option(..., "--out")):
    """Copy a vault directory to <out>."""
    src = vault_dir(name)
    dst = Path(out)
    if not src.exists():
        typer.echo(orjson.dumps({"error": "vault not found"}).decode())
        raise typer.Exit(code=1)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    typer.echo(orjson.dumps({"exported": name, "to": str(dst)}).decode())


@vault_app.command("link")
def link(a: str, b: str):
    """Link two vaults in the global registry."""
    Registry.load().add_link(a, b)
    typer.echo(orjson.dumps({"linked": [a, b]}).decode())


@vault_app.command("delete")
def delete(name: str, purge: bool = typer.Option(False, "--purge")):
    """Remove a vault from the registry. With --purge also rm -rf the dir."""
    Registry.load().remove_vault(name)
    if purge:
        vd = vault_dir(name)
        if vd.exists():
            shutil.rmtree(vd)
    typer.echo(orjson.dumps({"removed": name, "purged": purge}).decode())
