from app import llm
from app.ingestion import index_documents
from app.rag import RAGApplication


def test_retrieval_only_mode_without_key(sample_files):
    index_documents(sample_files)
    result = RAGApplication().ask("What is RAG?")
    assert result["llm_used"] is False and result["notice"]
    assert result["sources"] and result["contexts"]


def test_no_documents_message():
    result = RAGApplication().ask("anything at all")
    assert "No indexed documents" in result["answer"]


def test_llm_path_and_followup_condensing(sample_files, monkeypatch):
    index_documents(sample_files)
    monkeypatch.setattr(llm, "provider_status", lambda p=None: (True, "stub ready"))
    monkeypatch.setattr(llm, "condense_question", lambda q, h, p=None: "What is RAG retriever?")
    monkeypatch.setattr(llm, "generate_answer", lambda q, c, p=None: f"ANSWER to: {q}")
    history = [{"role": "user", "content": "What is RAG?"}, {"role": "assistant", "content": "..."}]
    result = RAGApplication().ask("and the retriever?", history=history)
    assert result["llm_used"] and result["search_query"] == "What is RAG retriever?"
    assert result["answer"].startswith("ANSWER to: What is RAG retriever?")


def test_provider_status_reports_missing_key():
    ready, message = llm.provider_status("openai")
    assert not ready and "OPENAI_API_KEY" in message
