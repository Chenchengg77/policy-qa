"""向量编码：走 /embeddings 接口（bge-m3），带进程内缓存。"""
from __future__ import annotations

import hashlib
import json
import math
import urllib.request

import config

_CACHE: dict[str, list[float]] = {}


def enabled() -> bool:
    return bool(config.EMBEDDING_API_KEY and config.EMBEDDING_BASE_URL)


def _post(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {config.EMBEDDING_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def _key(text: str) -> str:
    return hashlib.sha1(f"{config.EMBEDDING_MODEL}:{text}".encode()).hexdigest()


def encode(texts: list[str]) -> list[list[float]]:
    """批量编码；命中缓存的直接复用，只请求新增文本。"""
    if not enabled():
        raise RuntimeError("未配置 EMBEDDING_API_KEY / EMBEDDING_BASE_URL")
    out: dict[int, list[float]] = {}
    todo: list[tuple[int, str]] = []
    for i, t in enumerate(texts):
        k = _key(t)
        if k in _CACHE:
            out[i] = _CACHE[k]
        else:
            todo.append((i, t))
    if todo:
        data = _post(
            f"{config.EMBEDDING_BASE_URL}/embeddings",
            {"model": config.EMBEDDING_MODEL, "input": [t for _, t in todo]},
        )
        for (i, t), item in zip(todo, data["data"]):
            vec = item["embedding"]
            out[i] = vec
            _CACHE[_key(t)] = vec
    return [out[i] for i in range(len(texts))]


def cosine(a: list[float], b: list[float]) -> float:
    sa = math.sqrt(sum(x * x for x in a))
    sb = math.sqrt(sum(x * x for x in b))
    if sa == 0 or sb == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (sa * sb)

def rerank(query: str, docs: list[dict], top_n: int = 5) -> list[dict] | None:
    """交叉编码器重排：把 query 和文档一起喂给模型打分。失败返回 None（调用方降级）。"""
    if not docs or not enabled():
        return None
    try:
        data = _post(
            f"{config.EMBEDDING_BASE_URL}/rerank",
            {
                "model": config.RERANK_MODEL,
                "query": query,
                "documents": [d["text"] for d in docs],
                "top_n": top_n,
            },
        )
    except Exception:  # noqa: BLE001
        return None
    out = []
    for r in data.get("results") or []:
        i = r.get("index")
        if isinstance(i, int) and 0 <= i < len(docs):
            out.append({**docs[i], "rerank_score": round(float(r.get("relevance_score", 0)), 4)})
    return out or None
