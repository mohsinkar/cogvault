import re

from cogvault.claude_code.writer import _TEMPLATES_DIR  # type: ignore


def _parse_frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    assert m, "no frontmatter"
    fm: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm


EXPECTED = {
    "master-second-brain.md": ["cogvault", "vault", "knowledge"],
    "librarian.md": ["ingest", "import"],
    "cartographer.md": ["entit", "graph"],
    "oracle.md": ["ask", "question"],
    "curator.md": ["dedupe", "delete"],
    "scout.md": ["doctor", "status"],
}


def test_all_six_agents_present():
    agents_dir = _TEMPLATES_DIR / "agents"
    files = sorted(p.name for p in agents_dir.glob("*.md"))
    assert files == sorted(EXPECTED.keys())


def test_each_agent_description_has_trigger_phrases():
    agents_dir = _TEMPLATES_DIR / "agents"
    for name, phrases in EXPECTED.items():
        text = (agents_dir / name).read_text(encoding="utf-8")
        fm = _parse_frontmatter(text)
        assert "description" in fm
        desc = fm["description"].lower()
        for p in phrases:
            assert p.lower() in desc, f"{name} description missing '{p}'"
