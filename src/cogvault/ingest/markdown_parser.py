import re

from cogvault.ingest.parsers import ParseResult


def parse_markdown(p):
    text = p.read_text(encoding="utf-8", errors="replace")
    sections = []
    for i, line in enumerate(text.splitlines(), start=1):
        m = re.match(r"^(#{1,6})\s+(.+)$", line)
        if m:
            sections.append((m.group(2).strip(), i))
    return ParseResult(text=text, format="md", sections=sections)
