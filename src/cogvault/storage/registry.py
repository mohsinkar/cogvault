from dataclasses import dataclass, field
from datetime import UTC

import orjson

from cogvault.paths import registry_path
from cogvault.storage.atomic import write_atomic


@dataclass
class Registry:
    version: int = 1
    _vaults: list = field(default_factory=list)
    _links: list = field(default_factory=list)

    @classmethod
    def load(cls):
        p = registry_path()
        if not p.exists():
            return cls()
        data = orjson.loads(p.read_bytes())
        r = cls(version=data.get("version", 1))
        r._vaults = data.get("vaults", [])
        r._links = data.get("links", [])
        return r

    def save(self):
        p = registry_path()
        write_atomic(
            p,
            orjson.dumps(
                {"version": self.version, "vaults": self._vaults, "links": self._links},
                option=orjson.OPT_INDENT_2,
            ),
        )

    def add_vault(self, name: str, archetype: str = "general"):
        if any(v["name"] == name for v in self._vaults):
            return
        self._vaults.append({"name": name, "archetype": archetype, "created_at": _now()})
        self.save()

    def remove_vault(self, name: str):
        self._vaults = [v for v in self._vaults if v["name"] != name]
        self._links = [lk for lk in self._links if name not in (lk["a"], lk["b"])]
        self.save()

    def add_link(self, a: str, b: str):
        if {"a": a, "b": b} in self._links or {"a": b, "b": a} in self._links:
            return
        self._links.append({"a": a, "b": b})
        self.save()

    def vaults(self):
        return list(self._vaults)

    def links_for(self, name: str):
        out = []
        for lk in self._links:
            if lk["a"] == name:
                out.append(lk["b"])
            elif lk["b"] == name:
                out.append(lk["a"])
        return out


def _now():
    from datetime import datetime

    return datetime.now(UTC).isoformat()
