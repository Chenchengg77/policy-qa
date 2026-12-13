"""命令行问答：python scripts/ask.py "出差住宿标准多少" """
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.qa import answer  # noqa: E402
from src.retrieve import Retriever  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--strategy", default="merged")
    ap.add_argument("--k", type=int, default=5)
    args = ap.parse_args()

    res = answer(args.question, Retriever(args.strategy), k=args.k)
    print(f"问：{args.question}\n")
    print(f"答：{res['answer']}\n")
    if res["citations"]:
        print("引用：")
        for c in res["citations"]:
            print(f"  - 《{c['doc']}》{c['section']}")
    print(f"\n[护栏] {res['guard']} | tokens={res['usage'].get('total_tokens', 0)}")


if __name__ == "__main__":
    main()