# Install

## Python

cogvault requires **Python 3.11+**. Anything older will fail at install
time -- the package uses 3.11 typing features (`X | Y` unions, etc.) in
its public surface.

## pipx (recommended)

> cogvault is **not on PyPI yet** — install from source for now. Once the
> first release lands, `pipx install "cogvault[ingest]"` will work.

```
pipx install "cogvault[ingest] @ git+https://github.com/mohsinkar/cogvault.git"
```

`pipx` keeps cogvault isolated in its own venv so its dependencies
(typer, rich, fastembed, lancedb, pyarrow) don't collide with anything
else on your system. If you don't have `pipx`:

```
python -m pip install --user pipx
python -m pipx ensurepath
```

Then re-open your shell and run the source-install command above.

## Direct pip (not recommended)

```
git clone https://github.com/mohsinkar/cogvault.git
cd cogvault
python -m pip install -e ".[ingest]"
```

Works, but you'll be on the hook for venv hygiene. Once cogvault is on
PyPI, `python -m pip install "cogvault[ingest]"` will install the release.

## Optional CLIs

cogvault delegates LLM work to locally installed CLIs. Without them,
the deterministic script-runner takes over (lower quality, still
functional). For best results install both:

- **Claude Code** (`claude`): <https://docs.claude.com/en/docs/claude-code>
- **Codex CLI** (`codex`): from the Codex distribution

After installation, run `cogvault doctor`. The "Runners" check reports
which CLIs were detected.

## First-run setup

```
cogvault init
```

This creates:

- The brain home (platform-specific; see below) with `vaults/`, `jobs/`,
  `logs/`, `cache/` subdirectories and an empty `registry.json`.
- A default `config.toml` (you can edit it; per-vault overrides go in
  `vaults/<name>/.cogvault/vault.toml`).
- `~/.claude/` artifacts: agents (6), skills (25), commands (13). Pass
  `--no-claude-files` to skip if you don't use Claude Code.

Re-running `cogvault init --refresh` rewrites the `~/.claude/`
artifacts. Files you've edited are detected by their managed-marker
header and preserved unless you pass `--refresh`.

## Platform paths

| OS | Brain home | Override |
|---|---|---|
| Windows | `%LOCALAPPDATA%\cogvault` | `COGVAULT_HOME` env var or `--home` |
| macOS | `~/Library/Application Support/cogvault` | same |
| Linux | `$XDG_DATA_HOME/cogvault` (default `~/.local/share/cogvault`) | same |

`~/.claude/` is always `~/.claude` unless you set `CLAUDE_HOME`.

## Verifying

```
cogvault version
cogvault doctor
```

`doctor` should report 11 checks. If anything is `fail` (red), fix it
before continuing. If anything is `warn` (yellow), read the hint -- it's
usually telling you to install a CLI or rebuild an index.
