import typer

from cogvault.graph.builder import build_graph


def build_graph_cmd(vault: str = typer.Option(..., "--vault")):
    """Build graph.json snapshot from SQLite entities + edges."""
    out = build_graph(vault)
    typer.echo(f"graph: {out['stats']['node_count']} nodes, {out['stats']['edge_count']} edges")
