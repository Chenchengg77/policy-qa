"""建索引：python scripts/build_index.py --strategy merged"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from src import index as idx  # noqa: E402
from src.chunk import (  # noqa: E402
    chunk_fixed,
    chunk_semantic,
    chunk_structure,
    chunk_structure_merged,
)
from src.embed import enabled  # noqa: E402
from src.parse import parse  # noqa: E402

BUILDERS = {
    "fixed": chunk_fixed,
    "struct": chunk_structure,
    "merged": chunk_structure_merged,
    "semantic": chunk_semantic,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", default="merged", choices=list(BUILDERS))
    args = ap.parse_args()

    if args.strategy == "semantic" and not enabled():
        raise SystemExit("语义切分需要 EMBEDDING_API_KEY，请先配置 .env")

    chunks = []
    for p in sorted(config.DOCS_DIR.glob("*.*")):
        if p.suffix.lower() not in (".md", ".markdown", ".docx", ".pdf"):
            continue
        chunks += BUILDERS[args.strategy](parse(p), p.name)

    print(f"策略 {args.strategy}：{len(chunks)} 块，开始编码并写入 Chroma ...")
    n = idx.build(chunks, args.strategy)
    print(f"完成：collection policy_{args.strategy} 共 {n} 条")


if __name__ == "__main__":
    main()