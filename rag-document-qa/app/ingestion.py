"""Document loading, chunking, embedding and (incremental) indexing."""
import argparse
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app import models, store
from app.config import (
    CHUNK_OVERLAP, CHUNK_SIZE, DOCUMENT_DIR, SUPPORTED_SUFFIXES,
)


@dataclass
class IndexResult:
    chunks_indexed: int = 0
    files_indexed: list[str] = field(default_factory=list)
    files_skipped: list[str] = field(default_factory=list)   # unchanged since last run
    files_failed: dict[str, str] = field(default_factory=dict)


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_file(path: Path) -> list[Document]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        docs = PyPDFLoader(str(path)).load()
    elif suffix in {".txt", ".md"}:
        docs = TextLoader(str(path), encoding="utf-8", autodetect_encoding=True).load()
    else:
        raise ValueError(f"Unsupported file type: {path.suffix}")
    docs = [d for d in docs if d.page_content.strip()]   # drop blank / scanned pages
    for doc in docs:
        doc.metadata["source"] = path.name
    return docs


def split_documents(documents: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = [c for c in splitter.split_documents(documents) if c.page_content.strip()]
    counters: dict[str, int] = {}
    for chunk in chunks:                       # chunk_id restarts for every source file
        source = chunk.metadata.get("source", "")
        chunk.metadata["chunk_id"] = counters.get(source, 0)
        counters[source] = chunk.metadata["chunk_id"] + 1
    return chunks


def stable_id(text: str, metadata: dict) -> str:
    raw = (f"{metadata.get('source', '')}:{metadata.get('page', '')}:"
           f"{metadata.get('chunk_id', '')}:{text}")
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _already_indexed(collection, name: str, digest: str) -> bool:
    existing = collection.get(where={"source": name}, include=["metadatas"])["metadatas"]
    return bool(existing) and all(m.get("file_hash") == digest for m in existing)


def index_documents(paths: list[Path], force: bool = False) -> IndexResult:
    """Index files. Unchanged files are skipped; changed files replace their old chunks."""
    result = IndexResult()
    collection = store.get_collection()
    for path in paths:
        path = Path(path)
        try:
            digest = file_hash(path)
            if not force and _already_indexed(collection, path.name, digest):
                result.files_skipped.append(path.name)
                continue
            docs = load_file(path)
            chunks = split_documents(docs)
            if not chunks:
                raise ValueError("no extractable text (scanned PDF? OCR is not supported)")
            ids, texts, metadatas = [], [], []
            for chunk in chunks:
                chunk.metadata["file_hash"] = digest
                ids.append(stable_id(chunk.page_content, chunk.metadata))
                texts.append(chunk.page_content)
                metadatas.append({
                    k: v if isinstance(v, (str, int, float, bool)) else str(v)
                    for k, v in chunk.metadata.items() if v is not None
                })
            vectors = models.get_encoder().encode(texts, normalize_embeddings=True).tolist()
            collection.delete(where={"source": path.name})      # drop stale chunks of old version
            collection.upsert(ids=ids, documents=texts, metadatas=metadatas, embeddings=vectors)
            result.chunks_indexed += len(chunks)
            result.files_indexed.append(path.name)
        except Exception as exc:                                  # keep going on a bad file
            result.files_failed[path.name] = str(exc)
    return result


def ingest_directory(directory: Path = DOCUMENT_DIR, force: bool = False) -> IndexResult:
    directory = Path(directory)
    paths = sorted(p for p in directory.rglob("*")
                   if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES)
    if not paths:
        print(f"No PDF/TXT/MD documents found in {directory}")
        return IndexResult()
    result = index_documents(paths, force=force)
    print(f"Indexed {result.chunks_indexed} chunks from {len(result.files_indexed)} file(s); "
          f"skipped {len(result.files_skipped)} unchanged.")
    for name, reason in result.files_failed.items():
        print(f"  FAILED {name}: {reason}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index documents into ChromaDB.")
    parser.add_argument("--directory", type=Path, default=DOCUMENT_DIR)
    parser.add_argument("--force", action="store_true", help="re-index even unchanged files")
    args = parser.parse_args()
    ingest_directory(args.directory, force=args.force)
