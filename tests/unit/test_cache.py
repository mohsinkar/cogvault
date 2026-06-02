import time

from cogvault.retrieval.cache import TTLCache, make_embedding_key, make_query_key


def test_query_key_deterministic():
    a = make_query_key("hi", "v", "hybrid", 12)
    b = make_query_key("hi", "v", "hybrid", 12)
    assert a == b
    assert a != make_query_key("hi", "v", "hybrid", 13)


def test_cache_set_get():
    c = TTLCache()
    c.set("k", {"x": 1})
    assert c.get("k") == {"x": 1}


def test_cache_ttl_expiry():
    c = TTLCache(ttl_seconds=0)
    c.set("k", "v")
    time.sleep(0.01)
    assert c.get("k") is None


def test_cache_lru_eviction():
    c = TTLCache(max_entries=3)
    for i in range(5):
        c.set(f"k{i}", i)
    assert len(c) == 3
    assert c.get("k0") is None
    assert c.get("k4") == 4


def test_embedding_key_includes_model():
    assert make_embedding_key("t", "m1") != make_embedding_key("t", "m2")
