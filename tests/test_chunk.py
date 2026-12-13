"""分块策略的基本测试。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.chunk import chunk_fixed, chunk_structure  # noqa: E402
from src.parse import parse  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "data" / "docs" / "差旅管理办法.md"


def test_structure_keeps_section_path():
    chunks = chunk_structure(parse(DOC), DOC.name)
    assert len(chunks) >= 6
    assert any("第二章 住宿标准" in c["section"] for c in chunks)
    assert all(c["doc"] == DOC.name for c in chunks)


def test_structure_chunks_reasonable():
    for c in chunk_structure(parse(DOC), DOC.name):
        assert len(c["text"]) > 20
        assert c["chunk_id"].startswith(DOC.name)


def test_fixed_produces_chunks():
    chunks = chunk_fixed(parse(DOC), DOC.name)
    assert len(chunks) >= 1
    assert all(len(c["text"]) <= 500 for c in chunks)