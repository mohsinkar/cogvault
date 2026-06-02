from cogvault.config import default_config, load_config


def test_default_config_has_all_sections():
    c = default_config()
    for section in ("brain", "runners", "ingest", "retrieval", "graph", "logs"):
        assert section in c


def test_load_creates_file_if_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    tmp_path.mkdir(parents=True, exist_ok=True)
    c = load_config()
    assert (tmp_path / "config.toml").exists()
    assert c["brain"]["schema_version"] == 1


def test_per_vault_overrides_merge(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    tmp_path.mkdir(parents=True, exist_ok=True)
    vault = tmp_path / "vaults" / "rfps" / ".cogvault"
    vault.mkdir(parents=True)
    (vault / "vault.toml").write_text("[ingest]\nembed_batch_size = 32\n")
    from cogvault.config import load_vault_config

    c = load_vault_config("rfps")
    assert c["ingest"]["embed_batch_size"] == 32
    assert c["ingest"]["chunk_target_tokens"] == 400  # inherited default


def test_load_vault_config_no_vault_toml_returns_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    from cogvault.config import load_vault_config

    c = load_vault_config("nonexistent")
    assert c["ingest"]["chunk_target_tokens"] == 400
