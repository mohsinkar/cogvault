from cogvault.ingest.parsers import ParseResult


def parse_code(p):
    return ParseResult(text=p.read_text(encoding="utf-8", errors="replace"), format="code")
