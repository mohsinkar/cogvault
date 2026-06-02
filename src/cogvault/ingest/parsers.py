from dataclasses import dataclass
from pathlib import Path


@dataclass
class ParseResult:
    text: str
    format: str
    pages: int = 1
    sections: list[tuple[str, int]] | None = None


def parse_file(p: Path) -> ParseResult | None:
    ext = p.suffix.lower()
    if ext in (".md", ".markdown"):
        from cogvault.ingest.markdown_parser import parse_markdown

        return parse_markdown(p)
    if ext == ".txt":
        return ParseResult(text=p.read_text(encoding="utf-8", errors="replace"), format="txt")
    if ext == ".pdf":
        from cogvault.ingest.pdf_parser import parse_pdf

        return parse_pdf(p)
    if ext == ".docx":
        from cogvault.ingest.docx_parser import parse_docx

        return parse_docx(p)
    if ext in (".py", ".js", ".ts", ".tsx", ".go", ".rs", ".java", ".html", ".json"):
        from cogvault.ingest.code_parser import parse_code

        return parse_code(p)
    return None
