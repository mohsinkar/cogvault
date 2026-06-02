from cogvault.storage.registry import Registry


def test_add_vault_then_list():
    r = Registry.load()
    r.add_vault("work", archetype="general")
    r.save()
    r2 = Registry.load()
    vs = r2.vaults()
    assert len(vs) == 1
    assert vs[0]["name"] == "work"


def test_add_link_between_vaults():
    r = Registry.load()
    r.add_vault("work")
    r.add_vault("rfps")
    r.add_link("work", "rfps")
    assert r.links_for("work") == ["rfps"]


def test_remove_vault_removes_links():
    r = Registry.load()
    r.add_vault("a")
    r.add_vault("b")
    r.add_link("a", "b")
    r.remove_vault("b")
    assert r.links_for("a") == []
