from cogvault.answer.verifier import _significant_tokens, verify, verify_citations


def test_significant_tokens_filter_stopwords():
    toks = _significant_tokens("Jane joined ACME in 2024.")
    assert "jane" in toks
    assert "acme" in toks
    assert "the" not in toks


def test_verify_substring_match_returns_true():
    assert verify("Jane joined ACME", "Jane Doe joined ACME in 2024.") is True


def test_verify_off_topic_returns_false_without_embedder():
    assert verify("The ocean is blue", "Jane joined ACME.") is False


def test_verify_citations_counts_supported():
    answer = "Jane joined ACME [^1]. The sky was clear [^2]."
    chunks = {1: "Jane Doe joined ACME in 2024.", 2: "Foo bar."}
    v = verify_citations(answer, [1, 2], chunks)
    assert v["verified"] == 1
    assert v["unsupported"] == 1
    assert 0.4 < v["fraction_unsupported"] < 0.6


def test_verify_citations_all_supported():
    answer = "Jane joined ACME [^1]."
    chunks = {1: "Jane Doe joined ACME in 2024."}
    v = verify_citations(answer, [1], chunks)
    assert v["fraction_unsupported"] == 0.0
