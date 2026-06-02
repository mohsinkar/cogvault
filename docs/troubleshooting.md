# Troubleshooting

If anything's wrong, start here:

```
cogvault doctor
```

The 11 checks are designed to localize the problem in one run. Each
failing check carries a `fix_hint`. Try `cogvault doctor --fix` for the
non-destructive auto-fixes (brain home create, claude artifact
rewrite).

## Common errors

### "no claude/codex CLI; falling back to script_runner"

The `Runners` check warns when neither `claude` nor `codex` is on your
`PATH`. cogvault still works -- entity extraction and answering switch
to a deterministic regex/keyword implementation -- but quality drops.

Fix: install [Claude Code](https://docs.claude.com/en/docs/claude-code)
or Codex CLI.

### "schema versions: vN != expected vM"

A vault's `db.sqlite` was created by an older cogvault. Run
`cogvault vault rebuild <name>` to re-apply migrations and re-derive
indexes from the markdown and source files.

### "schema versions: corrupt (...)"

The vault's `db.sqlite` failed to open. Usually disk corruption or an
interrupted write. Try:

1. `cogvault vault export <name> --out /tmp/<name>-backup`
2. `cogvault vault delete <name> --purge`
3. `cogvault vault create <name>`
4. `cogvault ingest /path/to/original/sources --vault <name>`

If you have the markdown notes but not the original sources, the
markdown alone is still useful as a backup -- it's standard markdown.

### "index integrity: sqlite=N lance=M"

The SQLite chunk count and LanceDB row count diverged. Usually means an
ingest was killed mid-batch. Fix: `cogvault reindex --vault <name>
--scope vectors`.

### "graph freshness: snapshot=N live=M"

The on-disk `graph.json` is stale relative to the live entities table.
Fix: `cogvault build-graph --vault <name>`.

### "orphan jobs: N stale"

Jobs marked `running` whose `state.json` hasn't been touched in 24h.
Usually the parent process crashed or was killed. Find them with
`cogvault jobs list`, cancel with `cogvault jobs cancel <id>`. Cancel
is cooperative -- it writes a flag the next stage will see -- so a
truly hung process may need a manual kill plus a re-run of the source
ingest.

### "claude artifacts: agents N/6"

Some of the bundled `~/.claude/` artifacts went missing (or `~/.claude`
was deleted). Fix: `cogvault init --refresh`. Note that `--refresh`
overwrites files even if you've edited them; if you have local edits,
back them up first.

### "registry: registered but missing on disk"

A vault is in `registry.json` but its directory under
`<brain_home>/vaults/` is gone. Either restore the dir from a backup
or run `cogvault vault delete <name>` to drop the orphaned registry
entry.

### Ingest reports `failed[]` with "unsupported"

The file format wasn't recognized (currently: `.md`, `.txt`, `.pdf`,
`.docx`, common code extensions). It's not an error per se -- just
nothing to ingest. Either convert the file, or ignore the entry.

### Ingest hangs on first run

`fastembed` downloads the embedding model (~140 MB for
`BAAI/bge-small-en-v1.5`) the first time. That's a one-time cost. If
your network is slow, prefetch it with:

```
python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"
```

## Where to file issues

GitHub issue tracker on the cogvault repo. Include:

- `cogvault version` output
- `cogvault doctor` output (full, including warnings)
- The smallest reproducer you can manage (a vault export + the command
  that fails is usually enough)
- Your OS + Python version
