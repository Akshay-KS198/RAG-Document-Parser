from app.ingestion import index_documents
from app.retrieval import HybridRetriever, reciprocal_rank_fusion, tokenize


def test_tokenize():
    assert tokenize("RAG Systems, Python!") == ["rag", "systems", "python"]


def test_rrf_combines_rankings():
    result = reciprocal_rank_fusion(["a", "b", "c"], ["b", "a", "d"])
    assert set(result) == {"a", "b", "c", "d"}
    assert result[0] in {"a", "b"}


def test_rrf_empty():
    assert reciprocal_rank_fusion([], []) == []


def test_hybrid_retrieval_finds_relevant_source(sample_files):
    index_documents(sample_files)
    hits = HybridRetriever().retrieve("How does the retriever reduce hallucination?", top_k=3)
    assert hits and hits[0]["metadata"]["source"] == "rag_overview.txt"
    assert hits[0]["found_by"]
    assert hits == sorted(hits, key=lambda h: h["rerank_score"], reverse=True)


def test_empty_index_returns_nothing():
    assert HybridRetriever().retrieve("anything") == []


def test_bm25_rebuilds_when_index_changes(sample_files):
    retriever = HybridRetriever()
    index_documents(sample_files[:1])
    retriever.retrieve("retriever")
    first_key = retriever._corpus_key
    index_documents(sample_files[1:])
    hits = retriever.retrieve("sourdough starter")
    assert retriever._corpus_key != first_key
    assert hits[0]["metadata"]["source"] == "cooking.txt"
