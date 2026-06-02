from pathlib import Path

from cogvault.ingest.parsers import ParseResult, parse_file

FIX = Path(__file__).parent.parent / "fixtures"


def test_parse_markdown():
    r = parse_file(FIX / "sample-md" / "intro.md")
    assert isinstance(r, ParseResult)
    assert "Hello world" in r.text
    assert r.format == "md"


def test_parse_code():
    r = parse_file(FIX / "sample-code" / "example.py")
    assert "def add" in r.text
    assert r.format == "code"


def test_unsupported_returns_none(tmp_path):
    p = tmp_path / "ignored.bin"
    p.write_bytes(b"\x00")
    assert parse_file(p) is None
