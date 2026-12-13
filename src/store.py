"""问答日志：记录每次提问，用于「未命中问题」统计（产品闭环）。"""
from __future__ import annotations

import json
import time
from collections import Counter

import config

LOG = config.DATA_DIR / "logs" / "ask.jsonl"


def log_ask(question: str, refused: bool, guard: str, top_doc: str, top_section: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": time.time(),
        "question": question,
        "refused": refused,
        "guard": guard,
        "doc": top_doc,
        "section": top_section,
    }
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def stats() -> dict:
    if not LOG.exists():
        return {"total": 0, "refused": 0, "missed": []}
    rows = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    missed = Counter(r["question"] for r in rows if r["refused"])
    return {
        "total": len(rows),
        "refused": sum(1 for r in rows if r["refused"]),
        "missed": [{"question": q, "count": c} for q, c in missed.most_common(10)],
    }