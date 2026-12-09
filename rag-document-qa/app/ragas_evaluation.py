"""Score saved RAG answers with RAGAS (faithfulness, answer relevancy, context precision/recall).

RAGAS needs a judge LLM. It uses the provider in LLM_PROVIDER (override with --judge).
Embeddings for answer-relevancy run locally with the same sentence-transformers model.
"""
import argparse
import json
from pathlib import Path

from app import config
from app.config import EVAL_DIR


def build_judge(provider: str):
    from ragas.llms import LangchainLLMWrapper
    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return LangchainLLMWrapper(ChatOpenAI(model=config.OPENAI_MODEL, api_key=config.OPENAI_API_KEY, temperature=0))
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return LangchainLLMWrapper(ChatAnthropic(model=config.ANTHROPIC_MODEL, api_key=config.ANTHROPIC_API_KEY, temperature=0))
    raise ValueError("judge must be 'openai' or 'anthropic'")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=EVAL_DIR / "ragas_input.jsonl")
    parser.add_argument("--output", type=Path, default=EVAL_DIR / "ragas_scores.csv")
    parser.add_argument("--judge", choices=["openai", "anthropic"], default=config.LLM_PROVIDER)
    args = parser.parse_args()

    if not args.input.exists():
        raise FileNotFoundError(
            f"{args.input} not found. Run `python -m app.build_eval_set` first, or create it "
            "with question, answer, contexts and ground_truth fields.")
    rows = [json.loads(l) for l in args.input.read_text(encoding="utf-8").splitlines() if l.strip()]
    required = {"question", "answer", "contexts", "ground_truth"}
    for n, row in enumerate(rows, 1):
        missing = required - row.keys()
        if missing:
            raise ValueError(f"Row {n} missing: {sorted(missing)}")
        if not isinstance(row["contexts"], list):
            raise ValueError(f"Row {n}: contexts must be a list.")

    from datasets import Dataset
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from ragas import evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness

    metrics = [faithfulness, context_precision, context_recall]
    if args.judge == "openai":
        metrics.insert(1, answer_relevancy)   # needs n>1 generations, which Anthropic lacks
    else:
        print("Note: answer_relevancy is skipped with an Anthropic judge (multi-sample unsupported).")

    result = evaluate(
        Dataset.from_list(rows),
        metrics=metrics,
        llm=build_judge(args.judge),
        embeddings=LangchainEmbeddingsWrapper(HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL)),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_pandas().to_csv(args.output, index=False)
    print(result)
    print(f"Saved scores to {args.output}")


if __name__ == "__main__":
    main()
