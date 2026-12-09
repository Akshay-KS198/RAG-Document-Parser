"""Hybrid retrieval: dense vectors + BM25, fused with RRF, then cross-encoder reranking."""
from collections import defaultdict
import re

from rank_bm25 import BM25Okapi

from app import models, store
from app.config import BM25_CANDIDATES, RERANK_TOP_K, VECTOR_CANDIDATES


def tokenize(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())


def reciprocal_rank_fusion(*ranked_lists: list[str], k: int = 60) -> list[str]:
    """Merge several rankings; items ranked high in any list float to the top."""
    scores: dict[str, float] = defaultdict(float)
    for ranked in ranked_lists:
        for rank, item_id in enumerate(ranked, 1):
            scores[item_id] += 1.0 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


class HybridRetriever:
    def __init__(self):
        self._bm25 = None
        self._corpus: dict[str, dict] = {}
        self._corpus_key = None

    def _lexical_index(self, collection):
        """Build the BM25 index once and rebuild only when the indexed chunks change."""
        ids = collection.get(include=[])["ids"]
        key = hash(tuple(sorted(ids)))
        if key != self._corpus_key:
            data = collection.get(include=["documents", "metadatas"])
            self._corpus = {
                i: {"id": i, "text": t, "metadata": m}
                for i, t, m in zip(data["ids"], data["documents"], data["metadatas"])
            }
            self._corpus_ids = list(self._corpus)
            tokenized = [tokenize(self._corpus[i]["text"]) for i in self._corpus_ids]
            self._bm25 = BM25Okapi(tokenized) if tokenized else None
            self._corpus_key = key
        return self._bm25

    def retrieve(self, question: str, top_k: int = RERANK_TOP_K) -> list[dict]:
        if not question.strip():
            raise ValueError("Question cannot be empty.")
        collection = store.get_collection()
        total = collection.count()
        if total == 0:
            return []

        # 1) dense retrieval
        query_vector = models.get_encoder().encode([question], normalize_embeddings=True).tolist()[0]
        vector = collection.query(
            query_embeddings=[query_vector],
            n_results=min(VECTOR_CANDIDATES, total),
            include=[],
        )
        vector_ids = vector["ids"][0]

        # 2) lexical retrieval (BM25)
        bm25 = self._lexical_index(collection)
        bm25_ids: list[str] = []
        if bm25 is not None:
            scores = bm25.get_scores(tokenize(question))
            best = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:BM25_CANDIDATES]
            bm25_ids = [self._corpus_ids[i] for i in best if scores[i] > 0]

        # 3) fuse
        fused_ids = reciprocal_rank_fusion(vector_ids, bm25_ids)
        candidates = []
        for item_id in fused_ids:
            if item_id not in self._corpus:       # chunk added after BM25 snapshot
                continue
            item = dict(self._corpus[item_id])
            found_by = []
            if item_id in vector_ids:
                found_by.append("vector")
            if item_id in bm25_ids:
                found_by.append("bm25")
            item["found_by"] = found_by
            candidates.append(item)
        if not candidates:
            return []

        # 4) cross-encoder rerank
        scores = models.get_reranker().predict([[question, c["text"]] for c in candidates])
        for item, score in zip(candidates, scores):
            item["rerank_score"] = float(score)
        candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        return candidates[:top_k]
