from rich.console import Console
from rich.table import Table

GLYPHS = {"ok": "[green]✓[/green]", "warn": "[yellow]⚠[/yellow]", "fail": "[red]✗[/red]"}


def print_report(results):
    console = Console()
    table = Table.grid(padding=(0, 2))
    for r in results:
        glyph = GLYPHS.get(r.status, "?")
        line = f"{glyph} {r.name:25} {r.detail}"
        table.add_row(line)
        if r.fix_hint:
            table.add_row(f"  [dim]→ {r.fix_hint}[/dim]")
    console.print(table)
