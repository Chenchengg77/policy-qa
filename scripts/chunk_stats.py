"""对比三种分块策略：python scripts/chunk_stats.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from src.chunk import chunk_fixed, chunk_semantic, chunk_structure  # noqa: E402
from src.embed import enabled  # noqa: E402
from src.parse import parse  # noqa: E402


def stat(name: str, chunks: list[dict]) -> str:
    if not chunks:
        return f"{name:<12} {'-':>6} {'-':>8} {'-':>8}"
    lens = [len(c["text"]) for c in chunks]
    return f"{name:<12} {len(chunks):>6} {sum(lens) // len(lens):>8} {max(lens):>8}"


def main() -> None:
    docs = sorted(config.DOCS_DIR.glob("*.md"))
    if not docs:
        raise SystemExit(f"{config.DOCS_DIR} 里没有 .md 文档")

    all_fixed, all_struct, all_sem = [], [], []
    for p in docs:
        text = parse(p)
        all_fixed += chunk_fixed(text, p.name)
        all_struct += chunk_structure(text, p.name)
        if enabled():
            all_sem += chunk_semantic(text, p.name)

    print(f"文档数：{len(docs)}\n")
    print(f"{'策略':<12} {'块数':>6} {'平均字数':>8} {'最长块':>8}")
    print("-" * 40)
    print(stat("固定500", all_fixed))
    print(stat("结构切分", all_struct))
    if enabled():
        print(stat("语义切分", all_sem))
    else:
        print("语义切分     （未配置 EMBEDDING_API_KEY，跳过）")


if __name__ == "__main__":
    main()