"""三种分块策略：固定窗口 / 结构切分 / 语义切分。

每种都返回 [{text, doc, section, chunk_id}]，元数据用于生成引用。
"""
from __future__ import annotations

import re


def _mk(text: str, doc: str, section: str, idx: int) -> dict:
    return {
        "text": text.strip(),
        "doc": doc,
        "section": section,
        "chunk_id": f"{doc}#{section or 'root'}#{idx}",
    }


def chunk_fixed(text: str, doc: str = "", size: int = 500, overlap: int = 50) -> list[dict]:
    """A. 固定窗口切分：最朴素，作为基线。"""
    clean = re.sub(r"\n{3,}", "\n\n", text).strip()
    out = []
    i = idx = 0
    while i < len(clean):
        out.append(_mk(clean[i:i + size], doc, "", idx))
        idx += 1
        i += max(1, size - overlap)
    return [c for c in out if len(c["text"]) > 20]


def chunk_structure(text: str, doc: str = "") -> list[dict]:
    """B. 按 Markdown 标题层级切分：每节一块，保留章节路径。"""
    text = normalize_headings(text)
    out: list[dict] = []
    path: list[str] = []
    buf: list[str] = []
    idx = 0

    def flush() -> None:
        nonlocal buf, idx
        body = "\n".join(buf).strip()
        if len(body) > 20:
            out.append(_mk(body, doc, " > ".join(path), idx))
            idx += 1
        buf = []

    for line in text.splitlines():
        if line.startswith("# "):
            flush()
            path = [line[2:].strip()]
            buf = [line]
        elif line.startswith("## "):
            flush()
            path = path[:1] + [line[3:].strip()]
            buf = [line]
        elif line.startswith("### "):
            flush()
            path = path[:2] + [line[4:].strip()]
            buf = [line]
        else:
            buf.append(line)
    flush()
    return out


def chunk_semantic(
    text: str, doc: str = "", target: int = 400, threshold: float = 0.72
) -> list[dict]:
    """C. 语义切分：句子级切分，相邻句向量相似度过低处断开，再按目标长度合并。"""
    from src.embed import cosine, encode

    sents = [s.strip() for s in re.split(r"(?<=[。！？；])", text) if s.strip()]
    if len(sents) < 3:
        return chunk_structure(text, doc)

    vecs = encode(sents)
    groups: list[list[str]] = []
    cur: list[str] = [sents[0]]
    for i in range(1, len(sents)):
        sim = cosine(vecs[i - 1], vecs[i])
        cur_len = sum(len(s) for s in cur)
        if sim < threshold and cur_len >= target * 0.6:
            groups.append(cur)
            cur = [sents[i]]
        else:
            cur.append(sents[i])
    if cur:
        groups.append(cur)

    out = []
    for i, g in enumerate(groups):
        body = "".join(g).strip()
        if len(body) > 20:
            out.append(_mk(body, doc, "", i))
    return out

def chunk_structure_merged(
    text: str, doc: str = "", min_chars: int = 150, max_chars: int = 600
) -> list[dict]:
    """B+. 结构切分 + 小块合并：按标题切完后，把过短的相邻节合并到目标长度。

    纯结构切分在 Markdown 上会切出大量 30~50 字的碎块（每节一块），
    块太小会让「命中后上下文不足」；合并到 150~600 字是常见的折中。
    """
    base = chunk_structure(text, doc)
    out: list[dict] = []
    buf: list[dict] = []
    cur_chapter = ""

    def flush() -> None:
        nonlocal buf
        if not buf:
            return
        body = "\n\n".join(c["text"] for c in buf)
        section = buf[0]["section"]
        if len(buf) > 1:
            chapter = " > ".join(section.split(" > ")[:2]) if " > " in section else section
            section = f"{chapter}（合并 {len(buf)} 节）"
        out.append(_mk(body, doc, section, len(out)))
        buf = []

    for c in base:
        chapter = " > ".join(c["section"].split(" > ")[:2])
        # 跨章不合并：一章讲一件事，混在一起会让检索命中错的章节
        if buf and chapter != cur_chapter:
            flush()
        cur_chapter = chapter
        cur_len = sum(len(x["text"]) for x in buf)
        if buf and cur_len + len(c["text"]) > max_chars:
            flush()
        buf.append(c)
        if sum(len(x["text"]) for x in buf) >= min_chars:
            flush()
    flush()
    return out

_CHAPTER_RE = re.compile(r"^第[一二三四五六七八九十百]+章")
_SECTION_RE = re.compile(r"^\d+\.\d+")


def normalize_headings(text: str) -> str:
    """PDF / 纯文本没有 Markdown 标记：按「第X章」「X.Y」补出标题层级。

    不这样做的话，PDF 整篇会被当成「一段」，切块退化成 1 个巨型块。
    """
    if re.search(r"(?m)^#{1,3}\s", text):
        return text
    out: list[str] = []
    for i, line in enumerate(text.splitlines()):
        t = line.strip()
        if not t:
            out.append("")
            continue
        if i == 0:
            out.append("# " + t)
        elif _CHAPTER_RE.match(t):
            out.append("## " + t)
        elif _SECTION_RE.match(t):
            out.append("### " + t)
        else:
            out.append(t)
    return "\n".join(out)