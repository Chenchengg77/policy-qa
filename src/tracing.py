"""LangSmith 追踪开关。

- 有 LANGCHAIN_API_KEY 才启用；没有则 traceable 退化为空装饰器（不发送任何数据）
- 建索引时（一次性 embed 几十个 chunk）会临时关闭追踪，避免 trace 被淹没
- 问答 / 检索时再打开，LangSmith 里只剩真正的请求链路
"""
from __future__ import annotations

import functools
import os

import config

TRACING_ENABLED = bool(config.LANGCHAIN_API_KEY)

if TRACING_ENABLED:
    os.environ["LANGCHAIN_TRACING_V2"] = config.LANGCHAIN_TRACING_V2 or "true"
    os.environ["LANGCHAIN_API_KEY"] = config.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = config.LANGCHAIN_PROJECT or "policy-qa"

_active = TRACING_ENABLED


def set_tracing(enabled: bool) -> None:
    """运行期开关：只影响本次进程，不改配置。"""
    global _active
    _active = bool(enabled and TRACING_ENABLED)


def tracing_active() -> bool:
    return _active


def _noop_traceable(fn=None, **kwargs):
    if fn is None:
        return lambda f: f
    return fn


if TRACING_ENABLED:
    try:
        from langsmith import traceable as _ls_traceable
    except ImportError:  # 依赖没装也不影响主流程
        _ls_traceable = None
else:
    _ls_traceable = None


def traceable(fn=None, **kwargs):
    """与 langsmith.traceable 用法一致；追踪关闭时直接调用原函数。"""
    if _ls_traceable is None:
        return _noop_traceable(fn, **kwargs)

    def decorate(f):
        traced = _ls_traceable(**kwargs)(f)

        @functools.wraps(f)
        def wrapper(*args, **kw):
            if not _active:
                return f(*args, **kw)
            return traced(*args, **kw)

        return wrapper

    if fn is None:
        return decorate
    return decorate(fn)
