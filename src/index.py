"""Chroma 持久化索引：每种分块策略一个 collection，方便做消融对比。"""
from __future__ import annotations

import json

import chromadb

import config
from src.embed import encode

COLLECTION = "policy_{strategy}"


def _client():
    config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(config.CHROMA_DIR))


def chunks_cache(strategy: str):
    return config.DATA_DIR / "cache" / f"chunks_{strategy}.json"


def build(chunks: list[dict], strategy: str, reset: bool = True) -> int:
    """把块写入 Chroma（自定义 bge-m3 向量），同时把块落盘供 BM25 复用。"""
    cache = chunks_cache(strategy)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")

    client = _client()
    name = COLLECTION.format(strategy=strategy)
    if reset:
        try:
            client.delete_collection(name)
        except Exception:  # noqa: BLE001
            pass
    col = client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})

    vectors = encode([c["text"] for c in chunks])
    col.add(
        ids=[c["chunk_id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[{"doc": c["doc"], "section": c["section"]} for c in chunks],
        embeddings=vectors,
    )
    return col.count()


def load_chunks(strategy: str) -> list[dict]:
    p = chunks_cache(strategy)
    if not p.exists():
        raise SystemExit(f"没有 {strategy} 的索引，先跑：python scripts/build_index.py --strategy {strategy}")
    return json.loads(p.read_text(encoding="utf-8"))


def vector_search(query: str, strategy: str, k: int = 20) -> list[dict]:
    client = _client()
    col = client.get_collection(COLLECTION.format(strategy=strategy))
    vec = encode([query])[0]
    res = col.query(query_embeddings=[vec], n_results=min(k, max(1, col.count())))
    out = []
    for cid, text, meta, dist in zip(
        res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        out.append(
            {
                "chunk_id": cid,
                "text": text,
                "doc": meta.get("doc", ""),
                "section": meta.get("section", ""),
                "score": round(1 - float(dist), 4),
            }
        )
    return out