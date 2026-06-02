import re
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from cogvault.storage.sqlite_schema import init_db

_WS_RE = re.compile(r"\s+")

# Tiny stopword set + min-token length used to soften FTS5 query restriction.
# Mirrors `cogvault.answer.verifier._significant_tokens` so both retriever
# paths agree on what counts as a "real" term. Stopword list is intentionally
# small -- anything common enough to make a natural question parse to zero
# significant tokens. See v0.1.2 #5b-regression for the symptom.
_FTS_STOPWORDS = frozenset(
    "the a an and or of to in for with by on at is are was were be been "
    "being it this that these those what how who whom when where why which "
    "do does did has have had can could would should will shall may might "
    "i you he she they we us our your his her their them me him my so as "
    "if then than but not no yes only also into out over under up down "
    "about from any all some each many much most more less few".split()
)
_FTS_MIN_TOKEN_LEN = 3


def _now() -> str:
    return datetime.now(UTC).isoformat()


class VaultRepo:
    def __init__(self, path: Path):
        self.path = Path(path)

    def init(self):
        init_db(self.path)

    @contextmanager
    def _conn(self):
        """Open a connection, yield it, then commit (or rollback) and close.

        Pre-fix the bare `sqlite3.Connection` context manager committed but
        never closed the handle, leaking a file descriptor per repo call.
        On Windows that prevents `tmp_path` cleanup and exhausts handles in
        long-running ingest jobs. See v0.1.2 #7.
        """
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def upsert_source(
        self,
        path: str,
        content_hash: str,
        bytes: int,
        format: str,
        archetype: str | None = None,
    ) -> int:
        with self._conn() as c:
            existing = c.execute("SELECT id FROM sources WHERE path=?", (path,)).fetchone()
            if existing:
                return existing["id"]
            cur = c.execute(
                "INSERT INTO sources(path,content_hash,archetype,ingested_at,bytes,format) "
                "VALUES (?,?,?,?,?,?)",
                (path, content_hash, archetype, _now(), bytes, format),
            )
            return cur.lastrowid

    def source_by_hash(self, content_hash: str) -> dict | None:
        with self._conn() as c:
            r = c.execute(
                "SELECT * FROM sources WHERE content_hash=? AND valid_to IS NULL",
                (content_hash,),
            ).fetchone()
            return dict(r) if r else None

    def insert_chunk(
        self,
        source_id: int,
        seq: int,
        text: str,
        token_count: int,
        section_path: str | None = None,
        line_start: int | None = None,
        line_end: int | None = None,
    ) -> int:
        with self._conn() as c:
            cur = c.execute(
                "INSERT INTO chunks(source_id,seq,text,token_count,section_path,line_start,line_end) "
                "VALUES (?,?,?,?,?,?,?)",
                (source_id, seq, text, token_count, section_path, line_start, line_end),
            )
            return cur.lastrowid

    def list_chunks_for_source(self, source_id: int) -> list[dict]:
        with self._conn() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT * FROM chunks WHERE source_id=? AND valid_to IS NULL ORDER BY seq",
                    (source_id,),
                )
            ]

    def list_chunks(self, limit: int = 1000, offset: int = 0) -> list[dict]:
        with self._conn() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT * FROM chunks WHERE valid_to IS NULL ORDER BY id LIMIT ? OFFSET ?",
                    (limit, offset),
                )
            ]

    def count_chunks(self) -> int:
        with self._conn() as c:
            return c.execute("SELECT COUNT(*) FROM chunks WHERE valid_to IS NULL").fetchone()[0]

    def upsert_entity(self, kind: str, canonical: str, aliases: list[str] | None = None) -> int:
        """Insert or fetch an entity row by (kind, canonical).

        Normalizes the canonical string by collapsing any run of whitespace
        (including embedded newlines from regex matches that spanned a
        paragraph break) into a single space, then stripping. Rejects empty
        / single-character canonicals with -1 so callers can skip cleanly
        instead of poisoning the graph with degenerate nodes.
        """
        canonical = _WS_RE.sub(" ", canonical or "").strip()
        if len(canonical) < 2:
            return -1
        aliases = [_WS_RE.sub(" ", a).strip() for a in (aliases or []) if a]
        with self._conn() as c:
            existing = c.execute(
                "SELECT id FROM entities WHERE kind=? AND canonical=?",
                (kind, canonical),
            ).fetchone()
            if existing:
                return existing["id"]
            cur = c.execute(
                "INSERT INTO entities(kind,canonical,aliases,first_seen) VALUES (?,?,?,?)",
                (kind, canonical, ",".join(aliases), _now()),
            )
            return cur.lastrowid

    def update_entity_kind(self, entity_id: int, new_kind: str) -> None:
        """Reassign an entity's ``kind`` in place (kind-normalization, #5n).

        Used to fold a minority-kind entity onto the majority kind for the
        same normalized canonical. Callers must ensure no live (kind,
        canonical) collision results -- when one would, merge instead.
        """
        with self._conn() as c:
            c.execute("UPDATE entities SET kind=? WHERE id=?", (new_kind, entity_id))

    def list_entities(self) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM entities WHERE valid_to IS NULL")]

    def insert_edge(
        self,
        src_id: int,
        dst_id: int,
        kind: str,
        evidence_chunk_id: int | None = None,
    ) -> int:
        with self._conn() as c:
            existing = c.execute(
                "SELECT id FROM edges WHERE src_entity_id=? AND dst_entity_id=? "
                "AND kind=? AND valid_to IS NULL",
                (src_id, dst_id, kind),
            ).fetchone()
            if existing:
                return existing["id"]
            cur = c.execute(
                "INSERT INTO edges(src_entity_id,dst_entity_id,kind,evidence_chunk_id,valid_from) "
                "VALUES (?,?,?,?,?)",
                (src_id, dst_id, kind, evidence_chunk_id, _now()),
            )
            return cur.lastrowid

    def list_edges(self) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM edges WHERE valid_to IS NULL")]

    def get_source_by_path(self, path: str) -> dict | None:
        with self._conn() as c:
            r = c.execute(
                "SELECT * FROM sources WHERE path=? AND valid_to IS NULL", (path,)
            ).fetchone()
            if r:
                return dict(r)
            # try basename match
            r = c.execute(
                "SELECT * FROM sources WHERE path LIKE ? AND valid_to IS NULL",
                (f"%{path}",),
            ).fetchone()
            return dict(r) if r else None

    def soft_delete_source(self, source_id: int) -> list[int]:
        """Set valid_to=now on source + its chunks + edges whose evidence
        is in those chunks. Returns chunk_ids soft-deleted (for LanceDB)."""
        with self._conn() as c:
            now = _now()
            chunk_ids = [
                r["id"]
                for r in c.execute(
                    "SELECT id FROM chunks WHERE source_id=? AND valid_to IS NULL",
                    (source_id,),
                )
            ]
            c.execute("UPDATE sources SET valid_to=? WHERE id=?", (now, source_id))
            c.execute(
                "UPDATE chunks SET valid_to=? WHERE source_id=? AND valid_to IS NULL",
                (now, source_id),
            )
            if chunk_ids:
                placeholders = ",".join("?" * len(chunk_ids))
                c.execute(
                    f"UPDATE edges SET valid_to=? WHERE evidence_chunk_id IN ({placeholders}) "
                    f"AND valid_to IS NULL",
                    (now, *chunk_ids),
                )
            return chunk_ids

    def hard_delete_source(self, source_id: int) -> list[int]:
        """DELETE rows. Returns deleted chunk_ids."""
        with self._conn() as c:
            chunk_ids = [
                r["id"] for r in c.execute("SELECT id FROM chunks WHERE source_id=?", (source_id,))
            ]
            if chunk_ids:
                placeholders = ",".join("?" * len(chunk_ids))
                c.execute(
                    f"DELETE FROM edges WHERE evidence_chunk_id IN ({placeholders})",
                    chunk_ids,
                )
                c.execute("DELETE FROM chunks WHERE source_id=?", (source_id,))
            c.execute("DELETE FROM sources WHERE id=?", (source_id,))
            return chunk_ids

    def merge_entities(self, keeper_id: int, drop_id: int) -> int:
        """Rewrite edges so any reference to drop_id -> keeper_id, then
        soft-delete drop. Returns # edges rewritten.

        Aliases handling: union the drop's canonical AND its existing
        aliases into the keeper's alias list (dedup, preserving order). Pre-
        fix only the drop's canonical was carried over, so chain merges
        (15->14, 14->13) silently dropped intermediate aliases. See
        v0.1.2 #5i.
        """
        with self._conn() as c:
            r1 = c.execute(
                "UPDATE edges SET src_entity_id=? WHERE src_entity_id=?",
                (keeper_id, drop_id),
            ).rowcount
            r2 = c.execute(
                "UPDATE edges SET dst_entity_id=? WHERE dst_entity_id=?",
                (keeper_id, drop_id),
            ).rowcount
            c.execute("UPDATE entities SET valid_to=? WHERE id=?", (_now(), drop_id))
            drop = c.execute(
                "SELECT canonical, aliases FROM entities WHERE id=?", (drop_id,)
            ).fetchone()
            keeper = c.execute(
                "SELECT canonical, aliases FROM entities WHERE id=?", (keeper_id,)
            ).fetchone()
            if drop and keeper:
                keeper_aliases = keeper["aliases"].split(",") if keeper["aliases"] else []
                drop_aliases = drop["aliases"].split(",") if drop["aliases"] else []
                merged: list[str] = []
                seen: set[str] = set()
                # Preserve keeper's existing alias order first, then add the
                # drop's canonical, then the drop's own aliases. Skip the
                # keeper's own canonical (never an alias of itself).
                keeper_canonical = keeper["canonical"] or ""
                for a in list(keeper_aliases) + [drop["canonical"] or ""] + list(drop_aliases):
                    a = (a or "").strip()
                    if not a or a == keeper_canonical or a in seen:
                        continue
                    seen.add(a)
                    merged.append(a)
                c.execute(
                    "UPDATE entities SET aliases=? WHERE id=?",
                    (",".join(merged), keeper_id),
                )
            return (r1 or 0) + (r2 or 0)

    def fts_search(self, query: str, limit: int = 12) -> list[dict]:
        """Run an FTS5 search safely against arbitrary user input.

        FTS5 treats `?`, `:`, `-`, `*`, `(`, `)`, `"`, `^` as query
        operators -- a raw user question like "what is X?" raises
        SQLITE_ERROR: fts5: syntax error. We tokenize the query on
        non-word characters and wrap each surviving token in double quotes
        as a single-word phrase, joining with the implicit AND.

        Stopwords + tokens shorter than ``_FTS_MIN_TOKEN_LEN`` are dropped
        before AND-joining: natural-language questions like "how many years
        experience?" otherwise require literal "how"/"many" matches and
        return zero hits (see v0.1.2 #5b-regression). If filtering removes
        every token we fall back to the longest raw token so the query
        never becomes empty when the user typed something.
        """
        raw_tokens = [t for t in re.split(r"\W+", query or "") if t]
        if not raw_tokens:
            return []
        significant = [
            t
            for t in raw_tokens
            if len(t) >= _FTS_MIN_TOKEN_LEN and t.lower() not in _FTS_STOPWORDS
        ]
        if not significant:
            # Fall back to the longest raw token so a query of only short
            # / stopword tokens still does *something* rather than 0 hits.
            significant = [max(raw_tokens, key=len)]
        safe = " ".join(f'"{t}"' for t in significant)
        with self._conn() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT c.* FROM chunks_fts f JOIN chunks c ON c.id=f.rowid "
                    "WHERE chunks_fts MATCH ? AND c.valid_to IS NULL "
                    "ORDER BY bm25(chunks_fts) LIMIT ?",
                    (safe, limit),
                )
            ]
