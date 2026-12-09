"""Lazy, cached loaders for the local embedding model and cross-encoder reranker.

Loading is deferred so importing the app (e.g. for tests or the API docs page)
stays fast, and each model is loaded once per process.
"""
from functools import lru_cache

from app.config import EMBEDDING_MODEL, RERANKER_MODEL


@lru_cache(maxsize=1)
def get_encoder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def get_reranker():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(RERANKER_MODEL)
