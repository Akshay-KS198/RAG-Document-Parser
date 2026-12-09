from langchain_core.documents import Document

from app.ingestion import split_documents


def test_split_documents_keeps_source_and_ids():
    docs = [Document(page_content="This is a test sentence. " * 80, metadata={"source": "sample.txt"})]
    chunks = split_documents(docs)
    assert len(chunks) > 1
    assert all(c.metadata["source"] == "sample.txt" for c in chunks)
    assert [c.metadata["chunk_id"] for c in chunks] == list(range(len(chunks)))


def test_chunk_ids_restart_per_source():
    docs = [Document(page_content="Alpha text. " * 100, metadata={"source": "a.txt"}),
            Document(page_content="Beta text. " * 100, metadata={"source": "b.txt"})]
    chunks = split_documents(docs)
    assert min(c.metadata["chunk_id"] for c in chunks if c.metadata["source"] == "b.txt") == 0


def test_blank_chunks_dropped():
    assert split_documents([Document(page_content="   \n\n  ", metadata={"source": "x"})]) == []
