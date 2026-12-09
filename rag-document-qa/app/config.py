"""Central configuration. Everything can be overridden from a .env file."""
from pathlib import Path
import os

from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent


def env_path(name: str, default: str) -> Path:
    p = Path(os.getenv(name, default))
    return p if p.is_absolute() else (BASE_DIR / p).resolve()


# --- LLM -------------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")

# --- Retrieval models ----------------------------------------------------------
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

# --- Chunking / retrieval knobs ---------------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
VECTOR_CANDIDATES = int(os.getenv("VECTOR_CANDIDATES", "8"))
BM25_CANDIDATES = int(os.getenv("BM25_CANDIDATES", "8"))
RERANK_TOP_K = int(os.getenv("RERANK_TOP_K", "5"))
HISTORY_TURNS = int(os.getenv("HISTORY_TURNS", "4"))  # past Q/A pairs used for follow-ups

# --- Storage -------------------------------------------------------------------
CHROMA_DIR = env_path("CHROMA_DIR", "./storage/chroma")
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "documents")
DOCUMENT_DIR = env_path("DOCUMENT_DIR", "./data/documents")   # <- put your PDFs/TXTs here
UPLOAD_DIR = env_path("UPLOAD_DIR", "./data/uploads")
EVAL_DIR = env_path("EVAL_DIR", "./data/evaluation")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))

SUPPORTED_SUFFIXES = {".pdf", ".txt", ".md"}

for _directory in (CHROMA_DIR, DOCUMENT_DIR, UPLOAD_DIR, EVAL_DIR):
    _directory.mkdir(parents=True, exist_ok=True)
