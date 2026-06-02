import typer

from cogvault.doctor.checks import ALL_CHECKS
from cogvault.doctor.report import print_report


def doctor(
    vault: str | None = typer.Option(None, "--vault"),
    fix: bool = typer.Option(False, "--fix", help="Apply non-destructive fixes for failing checks"),
    quick: bool = typer.Option(False, "--quick", help="(reserved) skip slow checks"),
):
    """Run all health checks."""
    results = [c() for c in ALL_CHECKS]
    print_report(results)
    if fix:
        from cogvault.doctor.fixes import FIX_REGISTRY

        for r in results:
            if r.status != "fail":
                continue
            fixer = FIX_REGISTRY.get(r.name)
            if not fixer:
                continue
            try:
                applied = fixer(r)
            except Exception as exc:
                typer.echo(f"  fix: {r.name} - error: {exc}")
                continue
            typer.echo(f"  fix: {r.name} - {'applied' if applied else 'skipped'}")
    failed = [r for r in results if r.status == "fail"]
    raise typer.Exit(code=1 if failed else 0)
