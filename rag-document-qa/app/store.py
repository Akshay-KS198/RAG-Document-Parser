"""Thin wrapper around the persistent ChromaDB collection."""
from collections import defaultdict
from functools import lru_cache

import chromadb
from chromadb.config import Settings

from app.config import CHROMA_COLLECTION, CHROMA_DIR


@lru_cache(maxsize=1)
def _client():
    return chromadb.PersistentClient(
        path=str(CHROMA_DIR), settings=Settings(anonymized_telemetry=False)
    )


def get_collection():
    return _client().get_or_create_collection(
        CHROMA_COLLECTION, metadata={"hnsw:space": "cosine"}
    )


def chunk_count() -> int:
    return get_collection().count()


def list_documents() -> list[dict]:
    """One row per indexed source file: name, chunk count, page count."""
    metadatas = get_collection().get(include=["metadatas"])["metadatas"] or []
    chunks: dict[str, int] = defaultdict(int)
    pages: dict[str, set] = defaultdict(set)
    for meta in metadatas:
        source = meta.get("source", "unknown")
        chunks[source] += 1
        if "page" in meta:
            pages[source].add(meta["page"])
    return [
        {"source": s, "chunks": chunks[s], "pages": len(pages[s]) or None}
        for s in sorted(chunks)
    ]


def clear_index() -> None:
    try:
        _client().delete_collection(CHROMA_COLLECTION)
    except Exception:          # collection did not exist yet - nothing to clear
        pass
    get_collection()
