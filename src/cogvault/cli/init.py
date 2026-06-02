import typer

from cogvault.config import load_config
from cogvault.paths import brain_home, cache_dir, jobs_dir, logs_dir
from cogvault.storage.registry import Registry


def init(
    home: str | None = typer.Option(None, "--home", help="Override brain home path"),
    refresh: bool = typer.Option(False, "--refresh", help="Rewrite ~/.claude/ artifacts"),
    no_claude_files: bool = typer.Option(
        False, "--no-claude-files", help="Skip writing ~/.claude/ artifacts"
    ),
):
    """Create or refresh the brain home and ~/.claude/ artifacts."""
    if home:
        import os

        os.environ["COGVAULT_HOME"] = home
    h = brain_home()
    h.mkdir(parents=True, exist_ok=True)
    (h / "vaults").mkdir(exist_ok=True)
    jobs_dir().mkdir(exist_ok=True)
    logs_dir().mkdir(exist_ok=True)
    (cache_dir() / "query").mkdir(parents=True, exist_ok=True)
    (cache_dir() / "embeddings").mkdir(parents=True, exist_ok=True)
    load_config()  # writes default if missing
    Registry.load().save()  # writes empty registry if missing

    if not no_claude_files:
        from cogvault.claude_code.writer import write_all_artifacts

        write_all_artifacts(refresh=refresh)
    typer.echo(f"Brain home ready at {h}")
