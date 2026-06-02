import os
from pathlib import Path

from platformdirs import user_data_dir


def brain_home() -> Path:
    env = os.environ.get("COGVAULT_HOME")
    if env:
        return Path(env).expanduser()
    return Path(user_data_dir("cogvault", appauthor=False))


def vault_dir(name: str) -> Path:
    return brain_home() / "vaults" / name


def jobs_dir() -> Path:
    return brain_home() / "jobs"


def logs_dir() -> Path:
    return brain_home() / "logs"


def cache_dir() -> Path:
    return brain_home() / "cache"


def config_path() -> Path:
    return brain_home() / "config.toml"


def registry_path() -> Path:
    return brain_home() / "registry.json"
