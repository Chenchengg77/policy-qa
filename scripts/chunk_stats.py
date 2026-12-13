"""对比四种分块策略：python scripts/chunk_stats.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from src.chunk import (  # noqa: E402
    chunk_fixed,
    chunk_semantic,
    chunk_structure,
    chunk_structure_merged,
)
from src.embed import enabled  # noqa: E402
from src.parse import parse  # noqa: E402


def stat(name: str, chunks: list[dict]) -> str:
    if not chunks:
        return f"{name:<14} {'-':>6} {'-':>8} {'-':>8}"
    lens = [len(c["text"]) for c in chunks]
    return f"{name:<14} {len(chunks):>6} {sum(lens) // len(lens):>8} {max(lens):>8}"


def main() -> None:
    docs = sorted(config.DOCS_DIR.glob("*.md"))
    if not docs:
        raise SystemExit(f"{config.DOCS_DIR} 里没有 .md 文档")

    fixed, struct, merged, sem = [], [], [], []
    for p in docs:
        text = parse(p)
        fixed += chunk_fixed(text, p.name)
        struct += chunk_structure(text, p.name)
        merged += chunk_structure_merged(text, p.name)
        if enabled():
            sem += chunk_semantic(text, p.name)

    print(f"文档数：{len(docs)}\n")
    print(f"{'策略':<14} {'块数':>6} {'平均字数':>8} {'最长块':>8}")
    print("-" * 44)
    print(stat("固定500", fixed))
    print(stat("结构切分", struct))
    print(stat("结构+合并", merged))
    if enabled():
        print(stat("语义切分", sem))
    else:
        print("语义切分       （未配置 key，跳过）")


if __name__ == "__main__":
    main()