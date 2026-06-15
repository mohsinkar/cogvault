"""`cogvault dashboard` -- start the local read-only HTTP status board."""

from __future__ import annotations

import secrets
import threading
import webbrowser

import typer

from cogvault.dashboard.server import is_loopback, make_server

_TOKEN_ENV = "COGVAULT_DASHBOARD_TOKEN"


def dashboard(
    port: int = typer.Option(7321, "--port", help="HTTP port to bind"),
    host: str = typer.Option("127.0.0.1", "--host", help="bind address (loopback by default)"),
    token: str | None = typer.Option(
        None,
        "--token",
        envvar=_TOKEN_ENV,
        help=(
            "bearer token required for /api/* when bound to a non-loopback "
            f"host (or set {_TOKEN_ENV}). Auto-generated if omitted."
        ),
    ),
    no_browser: bool = typer.Option(
        False, "--no-browser", help="don't auto-open the system browser"
    ),
    allow_remote: bool = typer.Option(
        False,
        "--allow-remote",
        help=(
            "permit binding to a non-loopback host (exposes ALL vault contents "
            "to the network). Required for any --host that is not loopback."
        ),
    ),
) -> None:
    """Start the read-only dashboard server. Ctrl-C to stop."""
    # The dashboard binds to 127.0.0.1 only by default. A non-loopback host
    # exposes the whole vault on the network, so it is refused unless the
    # operator explicitly opts in with --allow-remote; even then a bearer
    # token is required (auto-generated if not supplied).
    loopback = is_loopback(host)
    if not loopback and not allow_remote:
        typer.echo(
            f"cogvault dashboard: refusing to bind non-loopback host {host!r} "
            "without --allow-remote.\n"
            "  By default the dashboard binds to 127.0.0.1 only, so nothing is "
            "exposed to your network.\n"
            "  Re-run with --allow-remote to expose the vault on purpose (a "
            "bearer token will be required)."
        )
        raise typer.Exit(code=2)
    auth_token = (token or "").strip() or None
    if not loopback and auth_token is None:
        auth_token = secrets.token_urlsafe(32)

    try:
        server = make_server(host, port, token=auth_token)
    except OSError as exc:
        typer.echo(f"cogvault dashboard: failed to bind {host}:{port} -- {exc}")
        raise typer.Exit(code=1) from exc

    url = f"http://{host}:{port}"
    typer.echo(f"cogvault dashboard listening at {url}")
    if not loopback:
        typer.echo(
            "WARNING: binding to a non-loopback address exposes ALL vault "
            "contents to the network. The /api/* endpoints now require a "
            "bearer token; the bundled browser UI cannot send it, so use an "
            "API client with the header below."
        )
        typer.echo(f"  bearer token: {auth_token}")
        typer.echo(f"  example: Authorization: Bearer {auth_token}")
    typer.echo("press Ctrl-C to stop")

    if not no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("\nshutting down")
    finally:
        try:
            server.shutdown()
        except Exception:  # noqa: BLE001
            pass
        try:
            server.server_close()
        except Exception:  # noqa: BLE001
            pass
