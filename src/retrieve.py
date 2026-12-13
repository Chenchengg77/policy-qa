"""检索：BM25 + 向量双路召回 -> RRF 融合 -> Reranker 精排。"""
from __future__ import annotations

import re

from rank_bm25 import BM25Okapi

from src import index as idx
from src.embed import rerank


def tokenize(text: str) -> list[str]:
    """中文按字 + 英文数字按词（不引入分词依赖，够用且可解释）。"""
    return re.findall(r"[\u4e00-\u9fff]|[a-z0-9_]+", text.lower())


class BM25Index:
    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])

    def search(self, query: str, k: int = 20) -> list[dict]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 4)} for i in order if scores[i] > 0]


def rrf_fuse(rank_lists: list[list[dict]], k: int = 20, c: int = 60) -> list[dict]:
    """只按名次融合，避免不同检索器的分数量纲不可比。"""
    fused: dict[str, float] = {}
    docs: dict[str, dict] = {}
    for ranking in rank_lists:
        for rank, item in enumerate(ranking):
            key = item["chunk_id"]
            fused[key] = fused.get(key, 0.0) + 1.0 / (c + rank + 1)
            docs.setdefault(key, item)
    merged = sorted(fused.items(), key=lambda kv: -kv[1])[:k]
    return [dict(docs[key], rrf_score=round(score, 4)) for key, score in merged]


class Retriever:
    def __init__(self, strategy: str = "merged"):
        self.strategy = strategy
        self.chunks = idx.load_chunks(strategy)
        self.bm25 = BM25Index(self.chunks)

    def search(self, query: str, k: int = 5, pool: int = 20) -> list[dict]:
        vec = idx.vector_search(query, self.strategy, k=pool)
        bm = self.bm25.search(query, k=pool)
        fused = rrf_fuse([vec, bm], k=pool)
        ranked = rerank(query, fused, top_n=k)
        return ranked or fused[:k]

    def search_traced(self, query: str, k: int = 5, pool: int = 20) -> tuple[list[dict], dict]:
        """带轨迹的检索：记录每段耗时与候选数量，供可视化画布展示。"""
        import time

        t0 = time.perf_counter()
        vec = idx.vector_search(query, self.strategy, k=pool)
        t_vec = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        bm = self.bm25.search(query, k=pool)
        t_bm = (time.perf_counter() - t0) * 1000

        fused = rrf_fuse([vec, bm], k=pool)

        t0 = time.perf_counter()
        ranked = rerank(query, fused, top_n=k)
        t_rr = (time.perf_counter() - t0) * 1000

        hits = ranked or fused[:k]
        trace = {
            "vec_count": len(vec),
            "bm_count": len(bm),
            "fused_count": len(fused),
            "vec_ms": round(t_vec, 1),
            "bm_ms": round(t_bm, 1),
            "rerank_ms": round(t_rr, 1),
            "rerank_used": bool(ranked),
            "top_score": float(hits[0].get("rerank_score", hits[0].get("rrf_score", 0))) if hits else 0.0,
            "docs": sorted({h["doc"] for h in hits}),
        }
        return hits, trace