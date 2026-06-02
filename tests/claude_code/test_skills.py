import re

from cogvault.claude_code.writer import _TEMPLATES_DIR  # type: ignore

REQUIRED = {
    "routing-intent",
    "summarizing-vault-state",
    "orchestrating-multi-vault",
    "ingesting-files",
    "parsing-documents",
    "chunking-strategy",
    "classifying-archetype",
    "routing-to-vault",
    "extracting-entities",
    "building-edges",
    "building-graph",
    "merging-entities",
    "planning-query",
    "hybrid-retrieval",
    "answering-with-citations",
    "verifying-citations",
    "deduplicating-vault",
    "forgetting-source",
    "rebuilding-indexes",
    "pruning-stale",
    "inventorying-vault",
    "reporting-status",
    "tracing-citations",
    "invoking-toolbelt",
    "streaming-job-progress",
}


def test_all_25_skills_present():
    skills_dir = _TEMPLATES_DIR / "skills"
    found = {p.stem for p in skills_dir.glob("*.md")}
    assert found == REQUIRED, f"missing: {REQUIRED - found}, extra: {found - REQUIRED}"


def test_skills_have_required_frontmatter():
    skills_dir = _TEMPLATES_DIR / "skills"
    for p in skills_dir.glob("*.md"):
        text = p.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
        assert m, f"{p.name} missing frontmatter"
        fm_text = m.group(1)
        for key in ("name", "description", "agent", "version"):
            assert f"{key}:" in fm_text, f"{p.name} missing {key}"
