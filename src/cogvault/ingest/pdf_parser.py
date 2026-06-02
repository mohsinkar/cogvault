from cogvault.ingest.parsers import ParseResult

# Defensive limits to guard against hostile or pathologically large files.
MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MiB on disk
MAX_PAGES = 5000  # refuse documents with absurd page counts
MAX_TEXT_CHARS = 50 * 1024 * 1024  # cap total extracted text length


def parse_pdf(p):
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise ImportError(
            "pypdf is required to parse PDF files. "
            'Install the ingest extra: pip install "cogvault[ingest]"'
        ) from e

    size = p.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError(f"PDF too large: {size} bytes exceeds limit of {MAX_FILE_BYTES} bytes")

    reader = PdfReader(p)
    n_pages = len(reader.pages)
    if n_pages > MAX_PAGES:
        raise ValueError(f"PDF has too many pages: {n_pages} exceeds limit of {MAX_PAGES}")

    pages = []
    total_chars = 0
    for page in reader.pages:
        text = page.extract_text() or ""
        total_chars += len(text)
        if total_chars > MAX_TEXT_CHARS:
            raise ValueError(f"PDF extracted text exceeds limit of {MAX_TEXT_CHARS} characters")
        pages.append(text)

    return ParseResult(text="\n\n".join(pages), format="pdf", pages=len(pages))
