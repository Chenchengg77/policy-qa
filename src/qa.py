"""问答：检索 -> 拒答判定 -> 拼上下文 -> 生成回答（带引用）。"""
from __future__ import annotations

from openai import OpenAI

import config
from src.guard import REFUSAL, check_scope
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
        "citations": [{"doc": h["doc"], "section": h["section"], "chunk_id": h["chunk_id"]} for h in hits],
        "refused": False,
        "guard": why,
        "hits": hits,
        "usage": {
            "prompt_tokens": resp.usage.prompt_tokens,
            "completion_tokens": resp.usage.completion_tokens,
            "total_tokens": resp.usage.total_tokens,
        },
    }