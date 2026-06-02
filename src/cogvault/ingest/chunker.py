import re
from dataclasses import dataclass


@dataclass
class ChunkConfig:
    target_tokens: int = 400
    overlap_tokens: int = 50


@dataclass
class Chunk:
    text: str
    token_count: int
    seq: int


def _toks(text: str) -> list[str]:
    return text.split()


def chunk_text(text: str, cfg: ChunkConfig) -> list[Chunk]:
    paras = [p for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks: list[Chunk] = []
    buf: list[str] = []
    buf_count = 0
    seq = 0
    for para in paras:
        n = len(_toks(para))
        if buf_count + n > cfg.target_tokens and buf:
            chunks.append(Chunk(text="\n\n".join(buf), token_count=buf_count, seq=seq))
            seq += 1
            tail = _toks("\n\n".join(buf))[-cfg.overlap_tokens :]
            buf = [" ".join(tail), para]
            buf_count = len(tail) + n
        else:
            buf.append(para)
            buf_count += n
    if buf:
        chunks.append(Chunk(text="\n\n".join(buf), token_count=buf_count, seq=seq))
    return chunks or [Chunk(text=text, token_count=len(_toks(text)), seq=0)]
