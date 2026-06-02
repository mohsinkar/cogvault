import sys

# Reconfigure stdout/stderr to UTF-8 as early as possible so Rich glyphs +
# UTF-8 vault content render correctly on Windows consoles defaulting to
# cp1252. Without this, cogvault doctor / answer can hard-crash with
# UnicodeEncodeError. Safe no-op on POSIX where stdout is already UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import typer

from cogvault.version import __version__


def _version_callback(value: bool) -> None:
    if value:
        from cogvault.version import SCHEMA_VERSION

        typer.echo(f"cogvault {__version__} (schema v{SCHEMA_VERSION})")
        raise typer.Exit()


app = typer.Typer(no_args_is_help=True, help="Claude-Code-native second brain.")


@app.callback(invoke_without_command=True)
def _root(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        help="Show cogvault version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """cogvault root callback (ensures subcommand mode + --version flag)."""


@app.command()
def version():
    """Show cogvault and schema versions."""
    from cogvault.version import SCHEMA_VERSION

    typer.echo(f"cogvault {__version__} (schema v{SCHEMA_VERSION})")


from cogvault.cli.init import init as init_cmd

app.command(name="init")(init_cmd)

from cogvault.cli.doctor import doctor as doctor_cmd

app.command(name="doctor")(doctor_cmd)

from cogvault.cli.ingest import ingest as ingest_cmd
from cogvault.cli.vault import vault_app

app.add_typer(vault_app, name="vault")
app.command(name="ingest")(ingest_cmd)

from cogvault.cli.entities import extract_entities as extract_entities_cmd

app.command(name="extract-entities")(extract_entities_cmd)

from cogvault.cli.graph import build_graph_cmd

app.command(name="build-graph")(build_graph_cmd)

from cogvault.cli.normalize import normalize_kinds as normalize_kinds_cmd

app.command(name="normalize-kinds")(normalize_kinds_cmd)

from cogvault.cli.query import query as query_cmd

app.command(name="query")(query_cmd)

from cogvault.cli.answer import answer as answer_cmd

app.command(name="answer")(answer_cmd)

from cogvault.cli.forget import forget as forget_cmd

app.command(name="forget")(forget_cmd)

from cogvault.cli.reindex import reindex as reindex_cmd

app.command(name="reindex")(reindex_cmd)

from cogvault.cli.dedupe import dedupe as dedupe_cmd

app.command(name="dedupe")(dedupe_cmd)

from cogvault.cli.jobs import jobs_app

app.add_typer(jobs_app, name="jobs")

from cogvault.cli.dashboard import dashboard as dashboard_cmd

app.command(name="dashboard")(dashboard_cmd)

if __name__ == "__main__":
    app()
