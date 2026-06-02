from cogvault.claude_code.writer import _TEMPLATES_DIR  # type: ignore

REQUIRED = {
    "init",
    "ingest",
    "ask",
    "status",
    "vaults",
    "graph",
    "forget",
    "reindex",
    "dedupe",
    "link",
    "export",
    "doctor",
    "help",
}


def test_all_13_commands_present():
    cmd_dir = _TEMPLATES_DIR / "commands"
    found = {p.stem for p in cmd_dir.glob("*.md")}
    assert found == REQUIRED, f"missing: {REQUIRED - found}, extra: {found - REQUIRED}"


def test_commands_reference_cogvault_subcommand():
    cmd_dir = _TEMPLATES_DIR / "commands"
    for p in cmd_dir.glob("*.md"):
        text = p.read_text(encoding="utf-8")
        if p.stem == "help":
            continue
        assert "cogvault" in text, f"{p.name} does not reference cogvault"
