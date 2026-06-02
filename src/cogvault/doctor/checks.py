import shutil
import sqlite3
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import orjson

from cogvault.paths import brain_home, jobs_dir, vault_dir
from cogvault.version import SCHEMA_VERSION, __version__


@dataclass
class CheckResult:
    name: str
    status: str  # "ok" | "warn" | "fail"
    detail: str
    fix_hint: str | None = None


def check_environment() -> CheckResult:
    py = ".".join(map(str, sys.version_info[:3]))
    return CheckResult("Environment", "ok", f"Python {py}, cogvault {__version__}")


def check_brain_home_writable() -> CheckResult:
    h = brain_home()
    try:
        h.mkdir(parents=True, exist_ok=True)
        probe = h / ".write-probe"
        probe.write_text("ok")
    except OSError as e:
        return CheckResult(
            "Brain home",
            "fail",
            str(e),
            fix_hint="check permissions or use --home",
        )
    # Write succeeded; the home is writable. Best-effort unlink so we
    # don't leave a stray probe behind, but tolerate AV / file-locker
    # races on Windows -- the check is about writeability, not cleanup.
    try:
        probe.unlink()
    except OSError:
        pass
    return CheckResult("Brain home", "ok", str(h))


def check_disk_space() -> CheckResult:
    h = brain_home()
    h.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(h)
    gb = usage.free / 1e9
    status = "ok" if gb >= 1.0 else "warn"
    return CheckResult("Disk", status, f"{gb:.1f} GB free")


def _load_registry():
    """Return parsed registry dict, or {} if missing/unreadable."""
    from cogvault.paths import registry_path

    p = registry_path()
    if not p.exists():
        return {}
    try:
        return orjson.loads(p.read_bytes())
    except Exception:
        return {}


def check_runner_availability() -> CheckResult:
    """At least one structured runner (claude or codex) should be available."""
    try:
        from cogvault.runners.claude_cli import ClaudeCliRunner
        from cogvault.runners.codex_cli import CodexCliRunner
    except Exception as e:
        return CheckResult(
            "Runners",
            "warn",
            f"runner import failed: {e}; script_runner remains",
        )
    claude_ok = False
    codex_ok = False
    try:
        claude_ok = ClaudeCliRunner().available()
    except Exception:
        pass
    try:
        codex_ok = CodexCliRunner().available()
    except Exception:
        pass
    if claude_ok or codex_ok:
        present = ", ".join(n for n, ok in (("claude", claude_ok), ("codex", codex_ok)) if ok)
        return CheckResult("Runners", "ok", f"available: {present}")
    return CheckResult(
        "Runners",
        "warn",
        "no claude/codex CLI; falling back to script_runner",
        fix_hint="install Claude Code or Codex CLI for higher-quality extraction",
    )


def _vault_names() -> list[str]:
    reg = _load_registry()
    return [v["name"] for v in reg.get("vaults", [])]


def check_schema_versions() -> CheckResult:
    """Per-vault db.sqlite must report SCHEMA_VERSION."""
    names = _vault_names()
    if not names:
        return CheckResult("Schema versions", "ok", "no vaults")
    bad: list[str] = []
    for n in names:
        db = vault_dir(n) / ".cogvault" / "db.sqlite"
        if not db.exists():
            bad.append(f"{n}: db missing")
            continue
        try:
            conn = sqlite3.connect(db)
            try:
                row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
                ver = (row[0] if row else 0) or 0
            finally:
                conn.close()
        except sqlite3.DatabaseError as e:
            bad.append(f"{n}: corrupt ({e})")
            continue
        except Exception as e:
            bad.append(f"{n}: {e}")
            continue
        if ver != SCHEMA_VERSION:
            bad.append(f"{n}: v{ver} != expected v{SCHEMA_VERSION}")
    if bad:
        return CheckResult(
            "Schema versions",
            "fail",
            "; ".join(bad),
            fix_hint="cogvault vault rebuild <name>",
        )
    return CheckResult(
        "Schema versions",
        "ok",
        f"{len(names)} vault(s) at v{SCHEMA_VERSION}",
    )


def check_index_integrity() -> CheckResult:
    """SQLite chunk count vs LanceDB row count per vault."""
    names = _vault_names()
    if not names:
        return CheckResult("Index integrity", "ok", "no vaults")
    issues: list[str] = []
    for n in names:
        db = vault_dir(n) / ".cogvault" / "db.sqlite"
        lance = vault_dir(n) / ".cogvault" / "lance"
        if not db.exists() or not lance.exists():
            continue
        try:
            conn = sqlite3.connect(db)
            try:
                sqlite_count = conn.execute(
                    "SELECT COUNT(*) FROM chunks WHERE valid_to IS NULL"
                ).fetchone()[0]
            finally:
                conn.close()
        except Exception:
            continue
        try:
            from cogvault.storage.lance_repo import LanceRepo

            lance_count = LanceRepo(lance).count()
        except Exception:
            continue
        if sqlite_count != lance_count:
            issues.append(f"{n}: sqlite={sqlite_count} lance={lance_count}")
    if issues:
        return CheckResult(
            "Index integrity",
            "warn",
            "; ".join(issues),
            fix_hint="cogvault reindex --vault <name> --scope vectors",
        )
    return CheckResult("Index integrity", "ok", f"{len(names)} vault(s) aligned")


def _live_entity_count(db) -> int | None:
    """Live (valid_to IS NULL) entity count, or None if the db is unreadable."""
    try:
        conn = sqlite3.connect(db)
        try:
            return conn.execute("SELECT COUNT(*) FROM entities WHERE valid_to IS NULL").fetchone()[
                0
            ]
        finally:
            conn.close()
    except Exception:
        return None


def check_graph_freshness() -> CheckResult:
    """graph.json stats.node_count vs live entities COUNT.

    Two failure modes are flagged:
    - snapshot present but node_count drifts from the live entity count;
    - snapshot MISSING while the vault has entities (v0.3.0 #5p) -- this is
      the signature of a structure chain that extracted entities but skipped
      build_graph (e.g. a swallowed structure_error), leaving an empty GRAPH
      tab the user would otherwise only discover by accident.
    """
    names = _vault_names()
    if not names:
        return CheckResult("Graph freshness", "ok", "no vaults")
    issues: list[str] = []
    for n in names:
        gj = vault_dir(n) / ".cogvault" / "graph.json"
        db = vault_dir(n) / ".cogvault" / "db.sqlite"
        if not db.exists():
            continue
        if not gj.exists():
            # No snapshot. Only a problem if entities exist but were never
            # rendered to graph.json.
            live_n = _live_entity_count(db)
            if live_n and live_n > 0:
                issues.append(f"{n}: graph.json missing but {live_n} live entities")
            continue
        try:
            snap = orjson.loads(gj.read_bytes())
            snap_n = int(snap.get("stats", {}).get("node_count", 0))
        except Exception:
            continue
        live_n = _live_entity_count(db)
        if live_n is None:
            continue
        if snap_n != live_n:
            issues.append(f"{n}: snapshot={snap_n} live={live_n}")
    if issues:
        return CheckResult(
            "Graph freshness",
            "warn",
            "; ".join(issues),
            fix_hint="cogvault build-graph --vault <name>",
        )
    return CheckResult("Graph freshness", "ok", "snapshots fresh")


def check_orphan_jobs() -> CheckResult:
    """Jobs in 'running' with state.json updated_at > 24h ago."""
    jdir = jobs_dir()
    if not jdir.exists():
        return CheckResult("Orphan jobs", "ok", "no jobs dir")
    threshold = datetime.now(UTC) - timedelta(hours=24)
    stale: list[str] = []
    for d in jdir.iterdir():
        if not d.is_dir():
            continue
        sf = d / "state.json"
        if not sf.exists():
            continue
        try:
            state = orjson.loads(sf.read_bytes())
        except Exception:
            continue
        if state.get("state") != "running":
            continue
        ts = state.get("updated_at")
        if not ts:
            continue
        try:
            updated = datetime.fromisoformat(ts)
        except ValueError:
            continue
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=UTC)
        if updated < threshold:
            stale.append(d.name)
    if stale:
        return CheckResult(
            "Orphan jobs",
            "warn",
            f"{len(stale)} stale: {', '.join(stale[:3])}",
            fix_hint="cogvault jobs cancel <id>",
        )
    return CheckResult("Orphan jobs", "ok", "no stale jobs")


def check_claude_artifacts() -> CheckResult:
    """~/.claude has expected agents/skills/commands counts."""
    try:
        from cogvault.claude_code.writer import claude_home
    except Exception as e:
        return CheckResult("Claude artifacts", "warn", f"writer import: {e}")
    home = claude_home()
    expected = {
        "agents": ("agents", 6),
        "skills": ("skills/cogvault", 25),
        "commands": ("commands/cogvault", 13),
    }
    issues: list[str] = []
    counts: list[str] = []
    for label, (sub, want) in expected.items():
        d = home / sub
        if not d.exists():
            issues.append(f"{label} missing")
            continue
        n = len(list(d.glob("*.md")))
        counts.append(f"{label}={n}/{want}")
        if n < want:
            issues.append(f"{label} {n}/{want}")
    if issues:
        return CheckResult(
            "Claude artifacts",
            "warn",
            "; ".join(issues),
            fix_hint="cogvault init --refresh",
        )
    return CheckResult("Claude artifacts", "ok", ", ".join(counts))


def check_registry_consistency() -> CheckResult:
    """Every registered vault has a matching directory under brain_home/vaults."""
    names = _vault_names()
    if not names:
        return CheckResult("Registry", "ok", "no vaults")
    missing: list[str] = []
    for n in names:
        if not vault_dir(n).exists():
            missing.append(n)
    if missing:
        return CheckResult(
            "Registry",
            "warn",
            f"registered but missing on disk: {', '.join(missing)}",
            fix_hint="cogvault vault delete <name> or restore from backup",
        )
    return CheckResult(
        "Registry",
        "ok",
        f"{len(names)} vault(s) consistent",
    )


def check_cache_health() -> CheckResult:
    """Placeholder for future cache-stats wiring."""
    return CheckResult("Cache", "warn", "cache diagnostics not implemented")


ALL_CHECKS = [
    check_environment,
    check_brain_home_writable,
    check_disk_space,
    check_runner_availability,
    check_schema_versions,
    check_index_integrity,
    check_graph_freshness,
    check_orphan_jobs,
    check_claude_artifacts,
    check_registry_consistency,
    check_cache_health,
]
