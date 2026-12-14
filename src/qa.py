"""问答：检索 -> 拒答判定 -> 拼上下文 -> 生成回答（带引用）。"""
from __future__ import annotations

from openai import OpenAI

import config
from src.tracing import traceable
from src.guard import REFUSAL, RERANK_MIN, check_scope
from src.retrieve import Retriever

SYSTEM = """你是公司制度助手。回答规则：
1. 只依据【制度片段】回答，片段里没有的，直接说"制度库里没有找到相关规定"，不要编；
2. 先给结论，再给依据，语言简洁；
3. 必须标注出处，格式：（出自《文档名》章节）；
4. 如果片段之间说法冲突，指出冲突并建议咨询 HR；
5. 不要输出"根据我的知识"这类话。"""


def make_client() -> OpenAI:
    return OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)


def build_context(hits: list[dict]) -> str:
    lines = []
    for i, h in enumerate(hits, 1):
        lines.append(f"[{i}] 《{h['doc']}》{h['section']}\n{h['text']}")
    return "\n\n".join(lines)


def _trim_inputs(kwargs: dict) -> dict:
    return {"question": kwargs.get("question", "")}


@traceable(name="qa.answer", run_type="chain", process_inputs=_trim_inputs)
def answer(question: str, retriever: Retriever, client: OpenAI | None = None, k: int = 5) -> dict:
    hits = retriever.search(question, k=k)
    ok, why = check_scope(hits)
    if not ok:
        return {
            "answer": REFUSAL,
            "citations": [],
            "refused": True,
            "guard": why,
            "hits": hits,
            "usage": {"total_tokens": 0},
        }

    client = client or make_client()
    context = build_context(hits)
    resp = client.chat.completions.create(
        model=config.MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"【制度片段】\n{context}\n\n【问题】{question}"},
        ],
        temperature=0,
    )
    return {
        "answer": resp.choices[0].message.content.strip(),
        "citations": _pick_citations(hits),
        "refused": False,
        "guard": why,
        "hits": hits,
        "usage": {
            "prompt_tokens": resp.usage.prompt_tokens,
            "completion_tokens": resp.usage.completion_tokens,
            "total_tokens": resp.usage.total_tokens,
        },
    }

def _pick_citations(hits: list[dict], limit: int = 3) -> list[dict]:
    """挑引用：相对阈值（不低于最高分的 25%），避免把无关文档挂上去。"""
    if not hits:
        return []
    top = float(hits[0].get("rerank_score", hits[0].get("score", 0)) or 0)
    thr = max(0.02, top * 0.25)
    out = []
    for h in hits:
        score = float(h.get("rerank_score", h.get("score", 1.0)) or 0)
        if score >= thr:
            out.append(
                {
                    "doc": h["doc"],
                    "section": h["section"],
                    "chunk_id": h["chunk_id"],
                    "text": h["text"][:180],
                }
            )
        if len(out) >= limit:
            break
    return out