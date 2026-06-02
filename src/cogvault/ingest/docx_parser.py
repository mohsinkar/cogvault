from cogvault.ingest.parsers import ParseResult

# Defensive limits to guard against hostile or pathologically large files.
MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MiB on disk
MAX_TEXT_CHARS = 50 * 1024 * 1024  # cap total extracted text length


def parse_docx(p):
    try:
        from docx import Document
    except ImportError as e:
        raise ImportError(
            "python-docx is required to parse DOCX files. "
            'Install the ingest extra: pip install "cogvault[ingest]"'
        ) from e

    size = p.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError(f"DOCX too large: {size} bytes exceeds limit of {MAX_FILE_BYTES} bytes")

    d = Document(p)
    paragraphs = []
    total_chars = 0
    for par in d.paragraphs:
        total_chars += len(par.text)
        if total_chars > MAX_TEXT_CHARS:
            raise ValueError(f"DOCX extracted text exceeds limit of {MAX_TEXT_CHARS} characters")
        paragraphs.append(par.text)

    text = "\n".join(paragraphs)
    return ParseResult(text=text, format="docx")
