"""Run the RAG pipeline over a question file and write the RAGAS input file.

Input  (data/evaluation/questions.jsonl): {"question": "...", "ground_truth": "..."}
Output (data/evaluation/ragas_input.jsonl): question, answer, contexts, ground_truth
"""
import argparse
import json
from pathlib import Path

from app.config import EVAL_DIR
from app.rag import RAGApplication


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--questions", type=Path, default=EVAL_DIR / "questions.jsonl")
    parser.add_argument("--output", type=Path, default=EVAL_DIR / "ragas_input.jsonl")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    if not args.questions.exists():
        raise FileNotFoundError(
            f"Create {args.questions} (see questions_example.jsonl) with one "
            '{"question": ..., "ground_truth": ...} object per line.')
    rows = [json.loads(l) for l in args.questions.read_text(encoding="utf-8").splitlines() if l.strip()]
    rag = RAGApplication()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        for n, row in enumerate(rows, 1):
            result = rag.ask(row["question"], top_k=args.top_k)
            if not result["llm_used"]:
                raise RuntimeError("No LLM answer was generated - set an API key in .env first.")
            out.write(json.dumps({
                "question": row["question"],
                "answer": result["answer"],
                "contexts": result["contexts"],
                "ground_truth": row["ground_truth"],
            }, ensure_ascii=False) + "\n")
            print(f"[{n}/{len(rows)}] {row['question'][:70]}")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
