# 企业制度问答助手

> 员工问制度，它答得有依据、有出处、不瞎编。

| 项 | 说明 |
|---|---|
| **在线体验** | <https://policy-qa-1b4s.onrender.com>（免费实例，首次冷启动约 40 秒 + 索引重建约 40 秒） |
| 技术栈 | Python / FastAPI / Chroma / BM25 / bge-m3 / bge-reranker |
| 文档 | 22 份合成制度文档（含 1 份 PDF） / 63 个切片 |
| 评测 | 120 条金标（易 80 / 难 40） |

## 界面

| 问答（执行轨迹按步点亮） | 拒答（零 token） |
|---|---|
| ![主界面](docs/screenshots/01-main.png) | ![拒答分支](docs/screenshots/02-refuse.png) |

**流程日志（每步的召回条数 / 最高分 / 耗时）**：

![流程日志](docs/screenshots/03-log.png)

**上传制度文档（支持 md / docx / pdf，上传后自动重建索引）**：

![上传文档](docs/screenshots/04-upload.png)

**LangSmith 调用链追踪（`qa.answer` → `embed.encode` / `embed.rerank`）**：

![LangSmith trace](docs/screenshots/05-langsmith.png)

> 截图来自线上：<https://policy-qa-1b4s.onrender.com>（免费实例首次冷启动约 40 秒 + 索引重建约 40 秒）

## 解决什么问题

- **员工**：员工手册 200 页，没人愿意翻，只能四处问人
- **HR / 行政**：不知道大家常问什么，也不知道哪些制度没写清

## 能力

| 能力 | 说明 |
|---|---|
| 多格式入库 | Markdown / DOCX / PDF |
| 四种分块 | 固定窗口 / 结构切分 / 结构+合并 / 语义切分（附对比） |
| 混合检索 | BM25 + 向量（bge-m3）双路召回 → RRF 融合 → bge-reranker 精排 |
| 带引用回答 | 每条答案标注「文档 + 章节」 |
| 拒答 | 相关度不足直接说没有，不调模型（零 token） |
| 未命中统计 | 记录问不到的问题，反哺知识库 |

## 评测结果

金标两套：**易集**（问题贴近原文）与**难集**（口语化改写，几乎不含原文关键词）。

### 易集（80 条，可答 60）

| 策略 | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
|---|---|---|---|---|
| fixed | 98.3% | 100% | 100% | 0.992 |
| struct | 96.7% | 100% | 100% | 0.983 |
| merged | 96.7% | 100% | 100% | 0.983 |
| semantic | 96.7% | 100% | 100% | 0.983 |

> 四个策略几乎一样 → **说明这套题太简单**（问题用词与原文高度重合），不能用来选型。

### 难集（40 条，改写 20）

| 策略 | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
|---|---|---|---|---|
| **fixed** | **90.0%** | 100% | 100% | **0.950** |
| merged | 85.0% | 95% | 100% | 0.912 |
| semantic | 85.0% | **100%** | 100% | 0.925 |
| struct | **70.0%** | 85% | 85% | 0.775 |

**结论**

- **纯结构切分最差**（平均 42 字/块）：命中后上下文不足，Hit@1 只有 70%
- **固定窗口最好**（500 字/块 + rerank）：块够大，信息完整，Hit@1 90%
- 语义切分 Hit@3 最高（100%），但 Hit@1 不如固定窗口
- 最终链路仍用 `merged`（结构+合并）：Hit@1 与 fixed 接近，但**保留章节元数据**，引用可追溯

### 拒答

| 类型 | 结果 |
|---|---|
| 域外问题（天气/写诗/股票） | **10/10** 拒答，零 token |
| 域内无答案（产假/年金） | 7/10 被护栏拦，其余由回答层说"没找到" |

> 阈值用分数分布标定：库外最高 0.032、库内最低 0.096 → 取 **0.06**。

## 快速开始

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # 填 DEEPSEEK_API_KEY / EMBEDDING_API_KEY

python scripts/build_index.py --strategy merged   # 建索引（写入 Chroma）
python scripts/ask.py "出差住宿标准多少"            # 命令行问答
uvicorn api:app --port 8010                       # 打开 http://127.0.0.1:8010
```

## 评测

```bash
python scripts/run_eval.py      # 四种策略 × 两套金标
python scripts/calibrate.py     # 标定拒答阈值
python scripts/chunk_stats.py   # 分块统计
```

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/ask` | 提问，返回答案 + 引用 + 护栏依据 |
| GET | `/api/docs` | 制度文档列表 |
| GET | `/api/stats` | 提问总数 / 拒答数 / 未命中问题 |

## 已知局限

- 制度文档为合成数据，仅用于演示
- 单公司场景，不做多租户与文档级权限
- 索引在无状态部署时按需重建
- 评审指标只有检索层，答案正确率尚未用 LLM 判定

## 进度

- [x] 项目骨架 / 配置 / 依赖
- [x] 文档解析（MD / DOCX / PDF）
- [x] 四种分块策略 + 统计对比
- [x] Chroma 索引 + BM25 + RRF + Rerank
- [x] 问答 + 引用 + 拒答（阈值标定）
- [x] 120 条金标 + 四策略消融
- [x] HTTP 接口 + 单页前端
- [x] 部署上线（Render 新加坡）