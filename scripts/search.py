"""命令行检索：python scripts/search.py "出差住宿标准多少" --strategy merged"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.retrieve import Retriever  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--strategy", default="merged")
    ap.add_argument("--k", type=int, default=5)
    args = ap.parse_args()

    r = Retriever(args.strategy)
    hits = r.search(args.query, k=args.k)
    print(f"query: {args.query}  (strategy={args.strategy})\n")
    for i, h in enumerate(hits, 1):
        score = h.get("rerank_score", h.get("rrf_score", h.get("score", "-")))
        print(f"{i}. [{score}] {h['doc']} | {h['section']}")
        print(f"   {h['text'][:90].replace(chr(10), ' ')}")


if __name__ == "__main__":
    main()