"""LangSmith 追踪开关。

有 LANGCHAIN_API_KEY 才启用；没有则 traceable 退化为空装饰器（不发送任何数据）。
用法：
    from src.tracing import traceable, TRACING_ENABLED

    @traceable(name="qa.answer", run_type="chain")
    def answer(...): ...
"""
from __future__ import annotations

import os

import config

TRACING_ENABLED = bool(config.LANGCHAIN_API_KEY)

if TRACING_ENABLED:
    os.environ["LANGCHAIN_TRACING_V2"] = config.LANGCHAIN_TRACING_V2 or "true"
    os.environ["LANGCHAIN_API_KEY"] = config.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = config.LANGCHAIN_PROJECT or "policy-qa"


def _noop_traceable(fn=None, **kwargs):
    if fn is None:
        return lambda f: f
    return fn


if TRACING_ENABLED:
    try:
        from langsmith import traceable  # noqa: F401
    except ImportError:  # 依赖没装也不影响主流程
        traceable = _noop_traceable
else:
    traceable = _noop_traceable