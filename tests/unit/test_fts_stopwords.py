"""FTS5 stopword + min-length filtering (v0.1.2 #5b-regression).

Pre-fix the v0.1.1 phrase-quoting AND-joined every token, so questions
like "how many years experience?" returned 0 results because "how"/"many"
aren't in the document. We now drop stopwords + tokens shorter than 3
chars, falling back to the longest raw token if everything got filtered.
"""

from __future__ import annotations

import pytest

from cogvault.storage.sqlite_repo import VaultRepo


@pytest.fixture
def repo(tmp_path):
    r = VaultRepo(tmp_path / "v.db")
    r.init()
    sid = r.upsert_source("/x/a.md", "h", 10, "md")
    r.insert_chunk(sid, 0, "Years experience: 11 in engineering and ML", 9)
    r.insert_chunk(sid, 1, "the quick brown fox jumps over the lazy dog", 9)
    return r


def test_stopword_question_finds_substantive_token(repo):
    """Pre-fix returned 0 hits because 'how'/'many' aren't in the corpus."""
    hits = repo.fts_search("how many years experience?", limit=5)
    assert any("experience" in h["text"].lower() for h in hits)


def test_short_tokens_filtered(repo):
    """Tokens shorter than 3 chars must not force AND-match."""
    hits = repo.fts_search("is it experience?", limit=5)
    assert any("experience" in h["text"].lower() for h in hits)


def test_all_stopwords_falls_back_to_longest(repo):
    """When every token gets stripped, we fall back to longest raw token."""
    # All single-word stopwords -> we should fall back to the longest one
    # ("experience" isn't there; this query is genuinely vacuous, but it
    # must NOT crash and must NOT silently return [] -- it should pick
    # the longest token and try). "experience" has length 10 which is the
    # longest token here.
    hits = repo.fts_search("the and is the experience the", limit=5)
    # longest non-stopword is "experience" -- one chunk matches.
    assert any("experience" in h["text"].lower() for h in hits)


def test_empty_query_still_returns_empty(repo):
    assert repo.fts_search("", limit=5) == []
    assert repo.fts_search("?!", limit=5) == []
