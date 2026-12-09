"""FastAPI service: /health, /ingest, /documents, /ask."""
from pathlib import Path
import shutil
import threading

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app import llm, store
from app.config import MAX_UPLOAD_MB, SUPPORTED_SUFFIXES, UPLOAD_DIR
from app.ingestion import index_documents
from app.rag import RAGApplication

app = FastAPI(title="Document Q&A RAG API", version="1.1.0")
_rag: RAGApplication | None = None
_lock = threading.Lock()


def get_rag() -> RAGApplication:
    global _rag
    with _lock:
        if _rag is None:
            _rag = RAGApplication()
        return _rag


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=10)
    history: list[Turn] = Field(default_factory=list)


@app.get("/health")
def health():
    ready, message = llm.provider_status()
    return {"status": "ok", "chunks_indexed": store.chunk_count(),
            "llm_ready": ready, "llm_status": message}


@app.get("/documents")
def documents():
    return {"documents": store.list_documents()}


@app.delete("/documents")
def clear_documents():
    store.clear_index()
    return {"status": "cleared"}


@app.post("/ingest")
async def ingest(file: UploadFile = File(...)):
    name = Path(file.filename or "upload").name
    if Path(name).suffix.lower() not in SUPPORTED_SUFFIXES:
        raise HTTPException(400, "Only PDF, TXT and MD files are supported.")
    destination = UPLOAD_DIR / name
    size = 0
    try:
        with destination.open("wb") as buffer:
            while chunk := file.file.read(1 << 20):
                size += len(chunk)
                if size > MAX_UPLOAD_MB * 1024 * 1024:
                    raise HTTPException(413, f"File exceeds {MAX_UPLOAD_MB} MB.")
                buffer.write(chunk)
    except HTTPException:
        destination.unlink(missing_ok=True)
        raise
    result = index_documents([destination])
    if result.files_failed:
        raise HTTPException(422, f"Ingestion failed: {result.files_failed[name]}")
    return {"filename": name, "chunks_indexed": result.chunks_indexed,
            "skipped_unchanged": bool(result.files_skipped)}


@app.post("/ask")
def ask(request: AskRequest):
    try:
        history = [t.model_dump() for t in request.history]
        return get_rag().ask(request.question, top_k=request.top_k, history=history)
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc
