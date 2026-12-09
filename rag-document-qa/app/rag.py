"""RAG orchestration: (condense follow-up) -> retrieve -> build context -> generate."""
import time

from app import llm
from app.retrieval import HybridRetriever


class RAGApplication:
    def __init__(self):
        self.retriever = HybridRetriever()

    def ask(self, question: str, top_k: int = 5, history: list[dict] | None = None,
            provider: str | None = None) -> dict:
        timings: dict[str, float] = {}
        ready, status_message = llm.provider_status(provider)
        search_query = question

        # follow-up questions are rewritten so retrieval sees a standalone query
        if history and ready:
            t0 = time.perf_counter()
            try:
                search_query = llm.condense_question(question, history, provider)
            except Exception:
                search_query = question
            timings["condense_s"] = time.perf_counter() - t0

        t0 = time.perf_counter()
        retrieved = self.retriever.retrieve(search_query, top_k=top_k)
        timings["retrieval_s"] = time.perf_counter() - t0

        context_parts, sources = [], []
        for item in retrieved:
            meta = item["metadata"]
            source = meta.get("source", "unknown")
            page = meta.get("page")
            page_label = int(page) + 1 if page is not None else None
            label = source + (f", page {page_label}" if page_label else "")
            context_parts.append(f"[Source: {label}]\n{item['text']}")
            sources.append({
                "source": source,
                "page": page_label,
                "chunk_id": meta.get("chunk_id"),
                "rerank_score": round(item["rerank_score"], 4),
                "found_by": item.get("found_by", []),
                "text": item["text"],
            })
        context = "\n\n---\n\n".join(context_parts)

        notice = None
        t0 = time.perf_counter()
        if not retrieved:
            answer = "No indexed documents matched. Index some documents first."
        elif not ready:
            answer = ("Retrieval-only mode: no LLM key is configured, so no answer was "
                      "generated. The most relevant evidence is listed below.")
            notice = status_message
        else:
            answer = llm.generate_answer(search_query, context, provider)
        timings["generation_s"] = time.perf_counter() - t0

        return {
            "question": question,
            "search_query": search_query,
            "answer": answer,
            "llm_used": bool(retrieved) and ready,
            "notice": notice,
            "sources": sources,
            "contexts": [item["text"] for item in retrieved],
            "timings": {k: round(v, 3) for k, v in timings.items()},
        }
