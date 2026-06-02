"""FTS5 query injection guard: punctuation in user queries must not crash."""

import pytest

from cogvault.storage.sqlite_repo import VaultRepo


@pytest.fixture
def repo(tmp_path):
    r = VaultRepo(tmp_path / "v.db")
    r.init()
    sid = r.upsert_source("/x/a.md", "h", 10, "md")
    r.insert_chunk(sid, 0, "the quick brown fox jumps over the lazy dog", 9)
    r.insert_chunk(sid, 1, "Jane works at Northwind Labs on RFP analysis", 7)
    return r


def test_fts_question_mark_does_not_crash(repo):
    """Pre-fix: '?' triggered SQLITE_ERROR: fts5: syntax error."""
    hits = (
        repo.fts_search("what is this about?", k=5)
        if False
        else repo.fts_search("what is this about?", 5)
    )
    # No assertion on hit count -- just must not raise.
    assert isinstance(hits, list)


def test_fts_colon_does_not_crash(repo):
    hits = repo.fts_search("foo: bar baz", 5)
    assert isinstance(hits, list)


def test_fts_dash_does_not_crash(repo):
    hits = repo.fts_search("multi-word-token", 5)
    assert isinstance(hits, list)


def test_fts_star_paren_does_not_crash(repo):
    hits = repo.fts_search("foo (bar) * baz", 5)
    assert isinstance(hits, list)


def test_fts_embedded_double_quote_does_not_crash(repo):
    """Embedded double-quotes are stripped, not escaped, so phrase stays valid."""
    hits = repo.fts_search('say "hello" loudly', 5)
    assert isinstance(hits, list)


def test_fts_phrase_still_matches(repo):
    """Phrase-quoting must still return hits for real content."""
    hits = repo.fts_search("quick brown fox", 5)
    assert any("quick" in h["text"] for h in hits)
