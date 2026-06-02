from cogvault.paths import brain_home, jobs_dir, vault_dir


def test_brain_home_uses_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    assert brain_home() == tmp_path


def test_vault_dir_under_home(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    assert vault_dir("work") == tmp_path / "vaults" / "work"


def test_jobs_dir_under_home(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    assert jobs_dir() == tmp_path / "jobs"
