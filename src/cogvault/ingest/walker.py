import hashlib
from collections.abc import Iterator
from pathlib import Path

IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".venv", "dist", "build", ".cogvault"}
SUPPORTED_EXT = {
    ".pdf",
    ".docx",
    ".md",
    ".markdown",
    ".txt",
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".go",
    ".rs",
    ".java",
    ".html",
    ".json",
}


def walk(root: Path) -> Iterator[Path]:
    root = Path(root)
    if root.is_file():
        if root.suffix.lower() in SUPPORTED_EXT and not root.name.startswith("."):
            yield root
        return
    root_resolved = root.resolve()
    for p in root.rglob("*"):
        if p.is_dir():
            continue
        if any(part in IGNORED_DIRS or part.startswith(".") for part in p.relative_to(root).parts):
            continue
        if p.suffix.lower() not in SUPPORTED_EXT:
            continue
        # Symlinks may point outside the vault root; skip any entry that
        # escapes the root once resolved (do not follow it).
        if not p.resolve().is_relative_to(root_resolved):
            continue
        yield p


def content_hash(path: Path, chunk_size: int = 1 << 16) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(chunk_size), b""):
            h.update(blk)
    return h.hexdigest()
