import hashlib
import time
from collections import OrderedDict
from typing import Any


def make_query_key(question: str, vault: str, mode: str, k: int) -> str:
    h = hashlib.sha256()
    h.update(question.encode("utf-8"))
    h.update(b"|")
    h.update(vault.encode("utf-8"))
    h.update(b"|")
    h.update(mode.encode("utf-8"))
    h.update(b"|")
    h.update(str(k).encode("ascii"))
    return h.hexdigest()


class TTLCache:
    def __init__(self, max_entries: int = 5000, ttl_seconds: int = 3600):
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str):
        item = self._store.get(key)
        if not item:
            return None
        ts, value = item
        if time.time() - ts > self.ttl_seconds:
            self._store.pop(key, None)
            return None
        self._store.move_to_end(key)
        return value

    def set(self, key: str, value):
        self._store[key] = (time.time(), value)
        self._store.move_to_end(key)
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)

    def __len__(self):
        return len(self._store)

    def clear(self):
        self._store.clear()


def make_embedding_key(text: str, model: str) -> str:
    h = hashlib.sha256()
    h.update(model.encode("utf-8"))
    h.update(b"|")
    h.update(text.encode("utf-8"))
    return h.hexdigest()
