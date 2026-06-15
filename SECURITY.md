# Security Policy

cogvault is a local-first, Claude-Code-native second brain — *a second brain that
never leaves your machine*. Security is a defining property of the product, not an
afterthought, and this policy documents both the guarantees cogvault makes and how to
report a problem if one of them is broken.

## Security posture

cogvault is engineered so that your data stays on your machine.

- **No data ever leaves your machine.** cogvault does not upload your documents, code,
  notes, vault, graph, embeddings, or queries anywhere. All parsing, chunking,
  embedding, entity extraction, graph building, and question answering happen locally.
- **No cloud LLM calls.** cogvault never calls a hosted LLM API. All AI work is
  delegated to the AI CLIs you have installed locally — Claude Code (`claude`) and
  Codex (`codex`) — with a deterministic local script runner as the fallback. The
  runner pool prefers `claude`, then `codex`, then `script`, each with availability,
  timeout, retry, and structured-output validation.
- **No telemetry.** cogvault collects no usage analytics, sends no crash reports, and
  phones no home. You can set `COGVAULT_NO_NETWORK=1` to disable model/asset downloads
  entirely.
- **Ingested code is never executed.** Repositories and source files you drop in are
  treated strictly as data. cogvault performs static analysis only; it does not run,
  import, evaluate, or shell out to any code it ingests.
- **Local storage you control.** Data lives under your data directory (overridable via
  `COGVAULT_HOME`) as a plain-markdown vault, a SQLite knowledge graph,
  and a local vector index. Securing that directory (disk encryption, file
  permissions, backups) is the operator's responsibility.
- **Dashboard binds to loopback and is read-only — but unauthenticated.** `cogvault
  dashboard` binds to `127.0.0.1` (loopback) by default and only serves read-only views
  of your vault; it has no built-in authentication. Binding it to a non-loopback host
  (e.g. `--host 0.0.0.0`) exposes your vault contents — entities, graph, evidence text,
  and retrieval queries — to anyone on the network, so it is **refused unless you pass
  the explicit `--allow-remote` flag**, and even then a bearer token is required. Only
  expose it on a trusted network or behind your own authenticating proxy. The dashboard
  also sends a strict Content-Security-Policy and vendors all JavaScript locally, so it
  makes no third-party network requests.

These properties are guardrails of the engine itself. If you find a way to make
cogvault violate any of them — exfiltrate data, make an unexpected network call, or
execute ingested code — please treat it as a security vulnerability and report it
using the process below.

## Supported versions

Security fixes are provided for the latest released `0.3.x` line. Older versions are
not supported; please upgrade before reporting.

| Version | Supported          |
| ------- | ------------------ |
| 0.3.x   | :white_check_mark: |
| < 0.3   | :x:                |

## Reporting a vulnerability

**Please do not open a public issue for security problems, and do not include exploit
details in public discussions.**

Report vulnerabilities privately through GitHub Security Advisories:

> https://github.com/mohsinkar/cogvault/security/advisories/new

This opens a private advisory visible only to you and the maintainers. There is no
security email address — GitHub is the only intended reporting channel.

When reporting, please include:

- The cogvault version (`cogvault --version`) and how it was installed.
- Your OS and Python version (3.11 or 3.12 are supported).
- A clear description of the issue and its impact.
- Minimal steps to reproduce, including any sample input. Do not include real
  sensitive data in your report.
- Relevant configuration (e.g. which `COGVAULT_*` environment variables are set;
  please redact secrets and paths).

### Response expectations

- **Acknowledgement:** within 3 business days.
- **Initial assessment:** within 7 business days, including whether we consider the
  report in scope and a rough severity.
- **Fix and disclosure:** for confirmed, in-scope vulnerabilities we aim to ship a
  patched `0.3.x` release and publish the advisory within 90 days, coordinating timing
  with you. We are happy to credit reporters who wish to be acknowledged.

## Scope

**In scope**

- The cogvault Python package and its `cogvault` / `cogvaultctl` command-line tools.
- Defects that break the security posture above: data exfiltration, unexpected network
  activity, execution of ingested code, or sandbox/static-analysis escapes.
- Local privilege issues introduced by cogvault, such as insecure default file
  permissions on the data directory or unsafe handling of untrusted input during
  parsing.

**Out of scope**

- Vulnerabilities in third-party dependencies (e.g. `pypdf`, `python-docx`,
  `tree-sitter`, `fastembed`, `lancedb`, `pyarrow`) — report those to their respective
  projects. We will, however, upgrade pinned versions when an advisory affects us.
- Issues in the external AI CLIs (`claude`, `codex`) or their configuration; report
  those to their maintainers.
- Findings that require an already-compromised machine, physical access, or a
  malicious operator who has chosen to ingest hostile content and act on cogvault's
  output without review.
- Results produced by your locally installed AI CLIs (answer quality, hallucinated
  citations, etc.) — cogvault verifies citations against retrieved chunks but does not
  guarantee model correctness.

Thank you for helping keep cogvault and its users safe.
