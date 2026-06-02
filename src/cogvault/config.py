from copy import deepcopy

try:
    import tomllib  # Python 3.11+ stdlib
except ImportError:  # pragma: no cover - fallback for older Pythons
    import tomli as tomllib  # type: ignore

import tomli_w

from cogvault.paths import config_path, vault_dir
from cogvault.storage.atomic import write_atomic
from cogvault.version import SCHEMA_VERSION

_DEFAULT = {
    "brain": {"schema_version": SCHEMA_VERSION},
    "runners": {
        "preferred": ["claude", "codex"],
        "claude_path": "claude",
        "codex_path": "codex",
        "claude_concurrency": 4,
        "codex_concurrency": 6,
        "runner_timeout_seconds": 120,
        "runner_retries": 2,
    },
    "ingest": {
        "default_workers": 0,
        "embed_model": "BAAI/bge-small-en-v1.5",
        "embed_batch_size": 64,
        "chunk_target_tokens": 400,
        "chunk_overlap_tokens": 50,
        "content_hash_skip": True,
        "detach_threshold_files": 200,
    },
    "retrieval": {
        "default_mode": "hybrid",
        "default_k": 12,
        "hybrid_weights": {"vector": 0.55, "fts": 0.35, "graph": 0.10},
        "query_cache_ttl_seconds": 3600,
        "cache_max_entries": 5000,
    },
    "graph": {
        "debounce_seconds": 30,
        "low_confidence_threshold": 0.6,
        "subagent_fanout_max": 5,
        "subagent_fanout_min_batch": 10,
    },
    "logs": {"level": "INFO", "rotate_mb": 10, "keep": 5},
}


def default_config() -> dict:
    return deepcopy(_DEFAULT)


def load_config() -> dict:
    p = config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        cfg = default_config()
        write_atomic(p, tomli_w.dumps(cfg).encode("utf-8"))
        return cfg
    return tomllib.loads(p.read_text(encoding="utf-8"))


def _deep_merge(base: dict, overlay: dict) -> dict:
    out = deepcopy(base)
    for k, v in overlay.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_vault_config(vault_name: str) -> dict:
    base = load_config()
    vp = vault_dir(vault_name) / ".cogvault" / "vault.toml"
    if vp.exists():
        return _deep_merge(base, tomllib.loads(vp.read_text(encoding="utf-8")))
    return base
