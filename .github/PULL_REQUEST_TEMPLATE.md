<!--
Thanks for contributing to cogvault — a second brain that never leaves your machine.
Keep this PR focused. Fill in the sections below and check every box before requesting review.
-->

## Summary

<!-- What does this PR change, and why? Link any related issues (e.g. "Closes #123"). -->



## Type of change

- [ ] Bug fix (non-breaking change that fixes an issue)
- [ ] New feature (non-breaking change that adds functionality)
- [ ] Breaking change (fix or feature that changes existing behavior)
- [ ] Performance / refactor (no functional change)
- [ ] Documentation only
- [ ] Build / CI / tooling

## Checklist

- [ ] PR title follows [Conventional Commits](https://www.conventionalcommits.org/) (e.g. `feat:`, `fix:`, `docs:`, `perf:`).
- [ ] Tests added or updated to cover the change.
- [ ] `pytest -q` is green locally (401 passed, 8 skipped on a clean tree).
- [ ] `ruff check .` and `ruff format --check .` are clean.
- [ ] Documentation updated where behavior or interfaces changed (README, docstrings, CLI help).
- [ ] No cloud LLM API calls introduced — all AI work is delegated to the locally installed `claude` / `codex` CLIs, with the deterministic script runner as fallback.
- [ ] No execution of ingested code — repositories and documents are treated as data (static analysis only).
- [ ] No secrets, credentials, or personal data committed.

## Notes for reviewers

<!-- Anything reviewers should pay special attention to: migrations, env var changes
     (COGVAULT_*), runner/persona behavior, schema/bi-temporal changes, etc. -->
