import os
import tempfile
import zlib
from pathlib import Path

import numpy as np
import pytest

# Isolated storage for the whole test session (must be set before importing app.config)
_TMP = tempfile.mkdtemp(prefix="rag_tests_")
os.environ.update({
    "CHROMA_DIR": f"{_TMP}/chroma", "DOCUMENT_DIR": f"{_TMP}/docs",
    "UPLOAD_DIR": f"{_TMP}/uploads", "EVAL_DIR": f"{_TMP}/eval",
    "OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": "",
})

from app import models, store  # noqa: E402
from app.retrieval import tokenize  # noqa: E402


class FakeEncoder:
    """Deterministic bag-of-words embedder so tests need no model download."""
    def encode(self, texts, normalize_embeddings=True, **_):
        vecs = np.zeros((len(texts), 256))
        for i, text in enumerate(texts):
            for tok in tokenize(text):
                vecs[i, zlib.crc32(tok.encode()) % 256] += 1
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs / np.where(norms == 0, 1, norms)


class FakeReranker:
    def predict(self, pairs):
        return [len(set(tokenize(q)) & set(tokenize(d))) for q, d in pairs]


@pytest.fixture(autouse=True)
def fake_models(monkeypatch):
    monkeypatch.setattr(models, "get_encoder", lambda: FakeEncoder())
    monkeypatch.setattr(models, "get_reranker", lambda: FakeReranker())
    store.clear_index()
    yield
    store.clear_index()


@pytest.fixture
def sample_files(tmp_path) -> list[Path]:
    a = tmp_path / "rag_overview.txt"
    a.write_text(
        "Retrieval-Augmented Generation (RAG) combines a retriever with a language model.\n\n"
        "The retriever finds relevant passages in a document collection. The language model "
        "then answers using only those passages, which reduces hallucination.\n\n" * 3,
        encoding="utf-8")
    b = tmp_path / "cooking.txt"
    b.write_text("Sourdough bread needs flour, water, salt and a mature starter. "
                 "Bake at 230 degrees Celsius for forty minutes.\n\n" * 3, encoding="utf-8")
    return [a, b]
