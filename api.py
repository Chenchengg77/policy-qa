"""企业制度问答助手：HTTP 接口 + 单页前端。

注意：端点用同步 def —— 内部调用同步 SDK，FastAPI 会自动放到线程池，
不会像 async def 里跑阻塞代码那样卡住事件循环。
"""
from __future__ import annotations

from pathlib import Path

import json
import threading
import time

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel

import config
from src import index as idx, store
from src.chunk import chunk_structure_merged
from src.parse import parse
from src.guard import check_scope
from src.qa import answer, make_client
from src.retrieve import Retriever
from src.tracing import TRACING_ENABLED, set_tracing

app = FastAPI(title="企业制度问答助手", version="0.1.0")


def _ensure_index() -> None:
    """无状态部署（如 Render 免费实例）磁盘是临时的：索引不在就现场重建。

    注意：重建要调 embedding API（几十秒），**不能阻塞进程启动**——
    Render 在 60 秒内看不到端口会直接杀掉实例（表现为 x-render-routing: no-server）。
    """
    if idx.chunks_cache("merged").exists() and config.CHROMA_DIR.exists():
        print("[startup] 复用已有索引")
        return
    chunks = []
    for p in sorted(config.DOCS_DIR.glob("*.*")):
        if p.suffix.lower() in (".md", ".markdown", ".docx", ".pdf"):
            chunks += chunk_structure_merged(parse(p), p.name)
    idx.build(chunks, "merged")
    print(f"[startup] 索引已重建：{len(chunks)} 块")


_retriever: Retriever | None = None
_index_ready = threading.Event()
_index_error: str = ""


def _warm_up() -> None:
    """后台建索引：先把端口绑上，再慢慢准备知识库。"""
    global _retriever, _index_error
    # 建索引会一次性 embed 几十个 chunk，临时关掉追踪，避免 trace 被淹没
    set_tracing(False)
    try:
        _ensure_index()
        _retriever = Retriever("merged")
        print("[startup] 索引就绪")
    except Exception as e:  # noqa: BLE001
        _index_error = str(e)
        print(f"[startup] 索引重建失败：{e}")
    finally:
        set_tracing(True)
        _index_ready.set()


threading.Thread(target=_warm_up, daemon=True).start()

print(
    "[startup] LangSmith 追踪："
    + (f"开启（项目 {config.LANGCHAIN_PROJECT}）" if TRACING_ENABLED else "关闭（未配置 key）")
)

_client = make_client()


def _get_retriever() -> Retriever:
    """取检索器；索引还没好就返回 503（而不是让进程崩掉）。"""
    if not _index_ready.wait(timeout=120):
        raise HTTPException(503, "知识库索引正在初始化，请稍后重试")
    if _retriever is None:
        raise HTTPException(503, f"索引初始化失败：{_index_error or '未知原因'}")
    return _retriever


class AskIn(BaseModel):
    question: str


@app.post("/api/ask")
def ask(body: AskIn) -> dict:
    q = body.question.strip()
    if not q:
        raise HTTPException(400, "问题不能为空")
    # 防乱码污染日志：至少要有一个中文或字母数字字符
    if not any("\u4e00" <= ch <= "\u9fff" or ch.isalnum() for ch in q):
        raise HTTPException(400, "问题内容无法识别，请检查编码")
    res = answer(q, _get_retriever(), _client)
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
    """文档列表：带每份文档的切片数（前端展示「向量入库」状态）。"""
    counts: dict[str, int] = {}
    if idx.chunks_cache("merged").exists():
        for c in idx.load_chunks("merged"):
            counts[c["doc"]] = counts.get(c["doc"], 0) + 1

    items = []
    for p in sorted(config.DOCS_DIR.glob("*.*")):
        if p.suffix.lower() not in (".md", ".markdown", ".docx", ".pdf"):
            continue
        items.append(
            {"name": p.name, "size": p.stat().st_size, "chunks": counts.get(p.name, 0)}
        )
    return {"total": len(items), "total_chunks": sum(counts.values()), "items": items}


@app.get("/api/stats")
def stats() -> dict:
    return store.stats()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/ask_stream")
def ask_stream(question: str):
    """流式返回执行轨迹：每个阶段 start/done + 最终结果。

    用同步生成器：Starlette 会把它放到线程池里迭代，不会阻塞事件循环。
    """

    def gen():
        t_all = time.perf_counter()
        q = (question or "").strip()
        if not q:
            yield _sse("error", {"detail": "问题不能为空"})
            return

        yield _sse("stage", {"stage": "input", "status": "done", "ms": 0})

        yield _sse("stage", {"stage": "recall", "status": "start"})
        hits, trace = _get_retriever().search_traced(q, k=5)
        yield _sse(
            "stage",
            {
                "stage": "recall",
                "status": "done",
                "ms": round(trace["vec_ms"] + trace["bm_ms"], 1),
                "meta": f"BM25 {trace['bm_count']} 条 · 向量 {trace['vec_count']} 条",
            },
        )

        yield _sse("stage", {"stage": "fuse", "status": "done", "ms": 0,
                             "meta": f"融合 {trace['fused_count']} 条"})
        yield _sse(
            "stage",
            {
                "stage": "rerank",
                "status": "done" if trace["rerank_used"] else "skip",
                "ms": trace["rerank_ms"],
                "meta": f"最高分 {trace['top_score']:.3f}",
            },
        )

        ok, why = check_scope(hits)
        yield _sse("stage", {"stage": "guard", "status": "done", "ms": 0,
                             "meta": ("放行 · " if ok else "拒答 · ") + why})

        if not ok:
            res = answer(q, _get_retriever(), _client)  # 命中拒答分支，零 token
            yield _sse("stage", {"stage": "refuse", "status": "done", "ms": 0,
                                 "meta": "零 token 消耗"})
            yield _sse("result", {
                "answer": res["answer"], "citations": [], "refused": True,
                "guard": res["guard"], "tokens": 0,
                "total_ms": round((time.perf_counter() - t_all) * 1000),
            })
            store.log_ask(q, True, res["guard"], "", "")
            return

        yield _sse("stage", {"stage": "generate", "status": "start"})
        res = answer(q, _get_retriever(), _client)
        yield _sse("stage", {"stage": "generate", "status": "done",
                             "ms": round((time.perf_counter() - t_all) * 1000),
                             "meta": f"{res['usage'].get('total_tokens', 0)} tokens"})
        yield _sse("stage", {"stage": "answer", "status": "done", "ms": 0,
                             "meta": f"引用 {len(res['citations'])} 条"})

        top = res["hits"][0] if res["hits"] else {}
        store.log_ask(q, False, res["guard"], top.get("doc", ""), top.get("section", ""))
        yield _sse("result", {
            "answer": res["answer"],
            "citations": res["citations"][:3],
            "refused": False,
            "guard": res["guard"],
            "tokens": res["usage"].get("total_tokens", 0),
            "total_ms": round((time.perf_counter() - t_all) * 1000),
        })

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _ingest(name: str, data: bytes) -> dict:
    """同步入库：落盘 -> 全量重建索引（耗时 20~40s，必须放线程池）。"""
    dst = config.DOCS_DIR / name
    dst.write_bytes(data)
    try:
        text = parse(dst)
        if len(text.strip()) < 50:
            raise ValueError("内容太少")
        all_chunks = []
        for f in sorted(config.DOCS_DIR.glob("*.*")):
            if f.suffix.lower() in (".md", ".markdown", ".docx", ".pdf"):
                all_chunks += chunk_structure_merged(parse(f), f.name)
        set_tracing(False)          # 重建索引的 embedding 也上报，先关掉
        try:
            total = idx.build(all_chunks, "merged")
        finally:
            set_tracing(True)
    except Exception as e:  # noqa: BLE001
        dst.unlink(missing_ok=True)
        raise ValueError(str(e)) from e
    return {"total_chunks": total}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)) -> dict:
    """上传制度文档（.md/.docx/.pdf）→ 落盘 → 重建索引。"""
    name = (file.filename or "").strip()
    suffix = Path(name).suffix.lower()
    if suffix not in (".md", ".markdown", ".docx", ".pdf"):
        raise HTTPException(400, "只支持 .md / .docx / .pdf")
    if "/" in name or "\\" in name:
        raise HTTPException(400, "文件名不合法")

    data = await file.read()
    try:
        result = await run_in_threadpool(_ingest, name, data)
    except ValueError as e:
        raise HTTPException(400, f"文档解析失败：{e}") from e

    global _retriever
    _retriever = Retriever("merged")
    _index_ready.set()
    return {"name": name, **result}


@app.api_route("/healthz", methods=["GET", "HEAD"])
def healthz() -> dict:
    """健康检查：Render 用 HEAD 探测端口，FastAPI 默认不支持 HEAD 会返回 405，
    平台会判定实例不健康（x-render-routing: no-server）。这里显式支持。"""
    return {
        "ok": True,
        "index_ready": _retriever is not None,
        "docs_dir": str(config.DOCS_DIR),
    }