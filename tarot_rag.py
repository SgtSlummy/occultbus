"""Local, standard-library RAG for Tarot Router.

SQLite FTS5 keeps retrieval local. Snippets are bounded before prompts are built,
which lowers repeated-context token use without sending the whole knowledge base.
"""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Iterable

TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".toml", ".csv"}
SENSITIVE_NAME_FRAGMENTS = {".env", "credential", "secret", "token", "oauth", "private", "id_rsa", "apikey", "api_key"}
SENSITIVE_CONTENT_FRAGMENTS = {"client_secret", "api_key", "access_token", "refresh_token", "private_key", "password", "authorization"}


def is_safe_index_file(path: Path) -> bool:
    """Reject likely credential material even when a caller supplied it directly."""
    name = path.name.lower()
    return not any(fragment in name for fragment in SENSITIVE_NAME_FRAGMENTS)


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE IF NOT EXISTS documents (path TEXT PRIMARY KEY, digest TEXT NOT NULL)")
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path UNINDEXED, chunk_no UNINDEXED, content)")
    return con


def chunk_text(text: str, size: int = 900, overlap: int = 120) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    result, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = text.rfind(" ", start + size // 2, end)
            if boundary > start:
                end = boundary
        result.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return result


def iter_files(paths: Iterable[Path]) -> Iterable[Path]:
    for source in paths:
        source = source.resolve()
        if source.is_file() and source.suffix.lower() in TEXT_SUFFIXES and is_safe_index_file(source):
            yield source
        elif source.is_dir():
            for item in source.rglob("*"):
                if item.is_file() and item.suffix.lower() in TEXT_SUFFIXES and is_safe_index_file(item) and "__pycache__" not in item.parts and ".git" not in item.parts:
                    yield item


def index_paths(db_path: Path, paths: Iterable[Path]) -> dict[str, int]:
    con = connect(db_path)
    added = changed = skipped = chunks_added = 0
    try:
        for item in iter_files(paths):
            try:
                raw = item.read_text(encoding="utf-8", errors="replace")
            except OSError:
                skipped += 1
                continue
            if any(fragment in raw.lower() for fragment in SENSITIVE_CONTENT_FRAGMENTS):
                skipped += 1
                continue
            digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            existing = con.execute("SELECT digest FROM documents WHERE path=?", (str(item),)).fetchone()
            if existing and existing[0] == digest:
                skipped += 1
                continue
            con.execute("DELETE FROM chunks WHERE path=?", (str(item),))
            pieces = chunk_text(raw)
            con.executemany("INSERT INTO chunks(path, chunk_no, content) VALUES (?,?,?)", [(str(item), n, piece) for n, piece in enumerate(pieces)])
            con.execute("INSERT INTO documents(path,digest) VALUES (?,?) ON CONFLICT(path) DO UPDATE SET digest=excluded.digest", (str(item), digest))
            chunks_added += len(pieces)
            if existing: changed += 1
            else: added += 1
        con.commit()
    finally:
        con.close()
    return {"added": added, "changed": changed, "skipped": skipped, "chunks": chunks_added}


def query_terms(query: str) -> str:
    terms = [token for token in "".join(ch if ch.isalnum() else " " for ch in query.lower()).split() if len(token) > 1]
    return " OR ".join(dict.fromkeys(terms[:12]))


def retrieve(db_path: Path, query: str, limit: int = 5, char_budget: int = 3200) -> list[dict[str, str]]:
    if not db_path.exists() or not query_terms(query):
        return []
    con = connect(db_path)
    try:
        rows = con.execute("SELECT path, chunk_no, content, bm25(chunks) AS score FROM chunks WHERE chunks MATCH ? ORDER BY score LIMIT ?", (query_terms(query), max(limit * 20, 50))).fetchall()
    except sqlite3.OperationalError:
        rows = []
    finally:
        con.close()
    result, used = [], 0
    # Curated operating material is preferred over implementation/test noise when both match.
    rows.sort(key=lambda row: float(row[3]) - (100.0 if "knowledge" in Path(row[0]).parts else 0.0))
    for path, number, content, score in rows:
        remaining = char_budget - used
        if remaining <= 0 or len(result) >= limit:
            break
        excerpt = content[:remaining].strip()
        if not excerpt:
            continue
        result.append({"source": Path(path).name, "path": path, "chunk": str(number), "excerpt": excerpt, "score": f"{score:.3f}"})
        used += len(excerpt)
    return result


def format_context(items: list[dict[str, str]]) -> str:
    if not items:
        return ""
    return "\n".join(f"[Local RAG: {item['source']}#{item['chunk']}] {item['excerpt']}" for item in items)


def stats(db_path: Path) -> dict[str, int]:
    if not db_path.exists():
        return {"documents": 0, "chunks": 0}
    con = connect(db_path)
    try:
        return {"documents": con.execute("SELECT count(*) FROM documents").fetchone()[0], "chunks": con.execute("SELECT count(*) FROM chunks").fetchone()[0]}
    finally:
        con.close()
