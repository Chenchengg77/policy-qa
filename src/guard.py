"""拒答：检索相关度不足时直接说"没找到"，不调大模型。

信号优先级：
1. 有 rerank 分数 -> 用 rerank（判别力最强，实测 0.8 vs 0.02）
2. 没有 rerank    -> 退回 BM25 分数
"""

REFUSAL = (
    "制度库里没有找到相关规定。\n\n"
    "我主要回答公司制度与流程相关的问题，例如报销、请假、差旅、采购、用章、信息安全等。"
)

# rerank 分数阈值：scripts/calibrate.py 实测库外最高 0.032、库内最低 0.096，取 0.06
RERANK_MIN = 0.06
# BM25 兜底阈值（rerank 不可用时）
BM25_MIN = 5.0


def check_scope(hits: list[dict]) -> tuple[bool, str]:
    """返回 (是否放行, 依据)。"""
    if not hits:
        return False, "没有召回任何内容"

    top = hits[0]
    if "rerank_score" in top:
        score = float(top["rerank_score"])
        if score < RERANK_MIN:
            return False, f"rerank {score:.3f} < {RERANK_MIN}"
        return True, f"rerank {score:.3f}"

    score = float(top.get("score") or 0)
    if score < BM25_MIN:
        return False, f"BM25 {score:.1f} < {BM25_MIN}"
    return True, f"BM25 {score:.1f}"