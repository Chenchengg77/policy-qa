"""企业制度问答助手：HTTP 接口 + 单页前端。

注意：端点用同步 def —— 内部调用同步 SDK，FastAPI 会自动放到线程池，
不会像 async def 里跑阻塞代码那样卡住事件循环。
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

import config
from src import store
from src.qa import answer, make_client
from src.retrieve import Retriever

app = FastAPI(title="企业制度问答助手", version="0.1.0")

_retriever = Retriever("merged")
_client = make_client()


class AskIn(BaseModel):
    question: str


@app.post("/api/ask")
def ask(body: AskIn) -> dict:
    q = body.question.strip()
    if not q:
        raise HTTPException(400, "问题不能为空")
    res = answer(q, _retriever, _client)
    top = res["hits"][0] if res["hits"] else {}
    store.log_ask(q, res["refused"], res["guard"], top.get("doc", ""), top.get("section", ""))
    return {
        "answer": res["answer"],
        "citations": res["citations"][:3],
        "refused": res["refused"],
        "guard": res["guard"],
        "tokens": res["usage"].get("total_tokens", 0),
    }


@app.get("/api/docs")
def docs() -> dict:
    items = []
    for p in sorted(config.DOCS_DIR.glob("*.md")):
        items.append({"name": p.name, "size": p.stat().st_size})
    return {"total": len(items), "items": items}


@app.get("/api/stats")
def stats() -> dict:
    return store.stats()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")