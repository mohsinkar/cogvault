import pytest


@pytest.fixture(autouse=True)
def isolated_brain_home(tmp_path, monkeypatch):
    monkeypatch.setenv("COGVAULT_HOME", str(tmp_path))
    yield tmp_path
