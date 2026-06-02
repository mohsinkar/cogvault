from cogvault.retrieval.planner import plan_query


def test_lookup_uses_fts():
    p = plan_query("how many contracts did we sign in 2024?")
    assert p.mode == "fts"


def test_relationship_with_entity_uses_graph():
    p = plan_query("tell me about Jane Doe", available_entity_names=["Jane Doe"])
    assert p.mode == "graph"


def test_relationship_without_entity_falls_back_to_default():
    p = plan_query("tell me about acquisitions")
    assert p.mode == "hybrid"


def test_short_question_uses_vector():
    p = plan_query("what is RFP?")
    assert p.mode == "vector"


def test_default_is_hybrid():
    p = plan_query("write me a summary of the latest proposals")
    assert p.mode == "hybrid"
