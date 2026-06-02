"""Validate bundled ~/.claude templates: skill set complete, $ARGUMENTS quoted."""

import re
from pathlib import Path

import pytest

from cogvault.claude_code import writer as w

SKILLS_DIR = w._TEMPLATES_DIR / "skills"
COMMANDS_DIR = w._TEMPLATES_DIR / "commands"
AGENTS_DIR = w._TEMPLATES_DIR / "agents"


# Claude Code surface contract:
# 6 agents own 23 skills + 2 shared = 25 total.
EXPECTED_SKILL_NAMES = {
    # Master (3)
    "routing-intent",
    "summarizing-vault-state",
    "orchestrating-multi-vault",
    # Librarian (5)
    "ingesting-files",
    "parsing-documents",
    "chunking-strategy",
    "classifying-archetype",
    "routing-to-vault",
    # Cartographer (4)
    "extracting-entities",
    "building-edges",
    "building-graph",
    "merging-entities",
    # Oracle (4)
    "planning-query",
    "hybrid-retrieval",
    "answering-with-citations",
    "verifying-citations",
    # Curator (4)
    "deduplicating-vault",
    "forgetting-source",
    "rebuilding-indexes",
    "pruning-stale",
    # Scout (3)
    "inventorying-vault",
    "reporting-status",
    "tracing-citations",
    # Shared (2)
    "invoking-toolbelt",
    "streaming-job-progress",
}


def test_skill_template_set_complete():
    """All 25 expected skill template files exist by canonical name."""
    have = {p.stem for p in SKILLS_DIR.glob("*.md")}
    missing = EXPECTED_SKILL_NAMES - have
    extra = have - EXPECTED_SKILL_NAMES
    assert not missing, f"missing skills: {sorted(missing)}"
    assert not extra, f"unexpected extra skills: {sorted(extra)}"
    assert len(have) == 25


# Match a bare $ARGUMENTS token NOT immediately preceded by a double quote.
# Patterns matched (bad):   foo $ARGUMENTS bar   --vault $ARGUMENTS
# Patterns ignored (good):  foo "$ARGUMENTS"
_UNQUOTED_RE = re.compile(r'(?<!")\$ARGUMENTS')


@pytest.mark.parametrize("path", sorted(COMMANDS_DIR.glob("*.md")), ids=lambda p: p.name)
def test_command_arguments_are_double_quoted(path: Path):
    """Slash-command templates must wrap $ARGUMENTS in double quotes so
    Windows paths with backslashes survive shell interpolation."""
    text = path.read_text(encoding="utf-8")
    bad = _UNQUOTED_RE.findall(text)
    assert not bad, (
        f"{path.name} contains unquoted $ARGUMENTS -- "
        'wrap as "$ARGUMENTS" to preserve Windows path backslashes'
    )


def test_command_template_count_is_13():
    cmds = list(COMMANDS_DIR.glob("*.md"))
    assert len(cmds) == 13


def test_agent_template_count_is_6():
    agents = list(AGENTS_DIR.glob("*.md"))
    assert len(agents) == 6
