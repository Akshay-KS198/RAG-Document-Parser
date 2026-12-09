from fastapi.testclient import TestClient

from app.api import app

client = TestClient(app)


def test_health():
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["llm_ready"] is False


def test_ingest_ask_documents_roundtrip(sample_files):
    with sample_files[0].open("rb") as f:
        r = client.post("/ingest", files={"file": ("rag_overview.txt", f, "text/plain")})
    assert r.status_code == 200 and r.json()["chunks_indexed"] > 0
    assert client.get("/documents").json()["documents"][0]["source"] == "rag_overview.txt"
    answer = client.post("/ask", json={"question": "What is RAG?", "top_k": 3}).json()
    assert answer["sources"] and answer["llm_used"] is False


def test_rejects_bad_extension():
    r = client.post("/ingest", files={"file": ("x.exe", b"abc", "application/octet-stream")})
    assert r.status_code == 400


def test_validation_error_on_empty_question():
    assert client.post("/ask", json={"question": ""}).status_code == 422
