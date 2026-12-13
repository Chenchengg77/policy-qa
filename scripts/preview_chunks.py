"""预览切块结果：python scripts/preview_chunks.py data/docs/差旅管理办法.md"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.chunk import chunk_structure  # noqa: E402
from src.parse import parse  # noqa: E402

if len(sys.argv) < 2:
    raise SystemExit("用法：python scripts/preview_chunks.py data/docs/xxx.md")

p = Path(sys.argv[1])
chunks = chunk_structure(parse(p), p.name)
for c in chunks:
    print(f"[{c['section'] or '正文'}] {len(c['text'])} 字")
print(f"\n共 {len(chunks)} 块")