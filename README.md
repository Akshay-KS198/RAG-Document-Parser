# Document Q&A Assistant using RAG

Ask natural-language questions over your own PDF / TXT / Markdown files and get grounded
answers with page-level citations.

**Stack:** Python · LangChain text splitters · Sentence-Transformers · ChromaDB · BM25 ·
cross-encoder reranking · OpenAI / Anthropic · FastAPI · Streamlit · RAGAS

## Architecture

```text
PDF / TXT / MD
   -> load + drop blank pages -> recursive chunking (900 chars, 150 overlap)
   -> embeddings (all-MiniLM-L6-v2) -> ChromaDB (cosine)          [skips unchanged files]

question (+ chat history -> LLM rewrites follow-ups into standalone queries)
   -> dense vector search  ┐
   -> BM25 keyword search  ┴-> Reciprocal Rank Fusion -> cross-encoder rerank -> top-k chunks
   -> LLM answers ONLY from those chunks (says "I don't know" otherwise) -> answer + sources
```

## Quick start

```bash
python -m venv .venv
# Windows:  .venv\Scripts\Activate.ps1        macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env        # (cp on macOS/Linux) then add ONE API key
```

1. Start the UI from the project root:
   ```bash
   streamlit run app/streamlit_app.py
   ```
2. Upload a PDF/TXT in the page. It is chunked, embedded and indexed automatically - then just ask.
   (Files already in `data/documents/`, or the folder set by `DOCUMENT_DIR` in `.env`, are indexed on startup.)

All tuning (chunk size, models, top-k) lives in `.env` / `app/config.py`, never in the UI.

First run downloads two small Hugging Face models (~170 MB) - needs internet once.
**No API key?** The UI still works in *retrieval-only mode*: it shows the retrieved,
reranked evidence so you can demo retrieval before adding a key.

Command-line indexing: `python -m app.ingestion` (add `--force` to re-index everything).

## REST API

```bash
uvicorn app.api:app --reload          # docs at http://127.0.0.1:8000/docs
curl -X POST http://127.0.0.1:8000/ingest -F "file=@sample.pdf"
curl -X POST http://127.0.0.1:8000/ask -H "Content-Type: application/json" \
     -d '{"question":"Summarize the document","top_k":5}'
```
Also: `GET /health`, `GET /documents`, `DELETE /documents`.

## Evaluation with RAGAS

1. Create `data/evaluation/questions.jsonl` (see `questions_example.jsonl`):
   `{"question": "...", "ground_truth": "..."}` per line - write ground truths yourself from the document.
2. `python -m app.build_eval_set` runs the pipeline and writes `ragas_input.jsonl`.
3. `python -m app.ragas_evaluation` scores faithfulness, answer relevancy, context precision and recall
   into `data/evaluation/ragas_scores.csv`. (Use an OpenAI judge for all four metrics; with an Anthropic
   judge `answer_relevancy` is skipped.)

Scores are diagnostic signals, not proof of correctness - read the failing rows by hand.
Record **your real numbers** here before quoting them anywhere.

## Tests

```bash
pytest -q        # 24 tests; use fake embedders, so no model download or API key needed
```

## Design decisions (good interview talking points)

- **Hybrid retrieval:** vectors catch paraphrases, BM25 catches exact terms/IDs/names; RRF merges
  rankings without needing comparable scores. Source badges in the UI show which retriever found each chunk.
- **Cross-encoder reranking:** cheap bi-encoder recall first, expensive pairwise precision second.
- **Grounding:** the prompt restricts the LLM to retrieved context and requires an "I don't know" otherwise.
- **Incremental indexing:** files are SHA-256 hashed; unchanged files are skipped, changed files replace
  their old chunks (no stale or duplicate chunks).
- **Follow-up questions:** history is condensed into a standalone query before retrieval.
- **BM25 cache:** the lexical index is rebuilt only when the set of chunks changes.

## Known limitations

No authentication, no OCR for scanned PDFs, BM25 is held in memory (fine for a demo corpus, swap for
OpenSearch/Elasticsearch at scale), no streaming responses, no tenant isolation.
