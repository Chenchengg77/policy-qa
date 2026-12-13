# 企业制度问答助手

> 员工问制度，它答得有依据、有出处、不瞎编。

| 项 | 状态 |
|---|---|
| 演示地址 | 待部署 |
| 评测 | 待补齐（80 条金标） |
| 技术栈 | Python / FastAPI / Chroma / BM25 / bge-m3 / Reranker / Docker Compose |

## 解决什么问题

- **员工**：员工手册 200 页，没人愿意翻，只能四处问人
- **HR / 行政**：不知道大家常问什么，也不知道哪些制度没写清

## 能力

| 能力 | 说明 |
|---|---|
| 多格式入库 | PDF / DOCX / Markdown |
| 三种分块 | 固定窗口 / 按标题结构 / 语义切分（附对比数据） |
| 混合检索 | BM25 + 向量双路召回 → RRF 融合 → bge-reranker 精排 |
| 带引用回答 | 每条答案标注「文档 + 章节」，可追溯到原文 |
| 拒答 | 制度里没有的，直接说没有，不编造 |
| 未命中反哺 | 统计问不到的问题，输出「建议补充的文档」清单 |

## 快速开始

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # 填入自己的 key

python scripts/preview_chunks.py data/docs/差旅管理办法.md
python scripts/chunk_stats.py
```

## 目录

```
policy-qa/
├── api.py                 # FastAPI 入口（待实现）
├── config.py
├── src/
│   ├── parse.py           # PDF/DOCX/MD 解析
│   ├── chunk.py           # 三种分块策略
│   ├── embed.py           # bge-m3 编码
│   ├── index.py           # Chroma + BM25（待实现）
│   ├── retrieve.py        # 混合检索 + RRF + rerank（待实现）
│   ├── qa.py              # 问答 + 引用（待实现）
│   └── guard.py           # 拒答阈值（待实现）
├── data/
│   ├── docs/              # 制度文档
│   └── gold/              # 评测金标
├── scripts/
└── tests/
```

## 已知局限

- 单公司场景，不做多租户与文档级权限
- 索引在无状态部署时按需重建（不持久化）

## 进度

- [x] 项目骨架 / 配置 / 依赖
- [x] 文档解析（MD / DOCX / PDF）
- [x] 三种分块策略
- [ ] Chroma 索引 + BM25 混合检索
- [ ] 问答 + 引用 + 拒答
- [ ] 前端与后台
- [ ] 评测（80 条金标 + 分块消融）
- [ ] Docker Compose / 部署