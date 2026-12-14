# 部署到 Render（免费版）

## 0. 前置：推到 GitHub

先在 GitHub 网页建一个**空仓库**（不要勾 README / .gitignore），名字建议 `policy-qa`。
然后本地执行：

```powershell
cd E:\Projects\policy-qa
git remote add origin https://github.com/Chenchengg77/policy-qa.git
git branch -M main
git push -u origin main
```

## 1. 在 Render 建 Web Service

| 配置项 | 填什么 |
|---|---|
| New | Web Service |
| 连接仓库 | 选刚才的 `policy-qa` |
| Language | **Python 3** |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn api:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | **留空**（启动要重建索引，填了会误判失败） |
| Instance Type | Free |

也可以用仓库里的 `render.yaml`（Blueprint）一键创建。

## 2. 环境变量（7 个）

在 Render 的 Environment 里逐个加：

| Key | Value |
|---|---|
| `DEEPSEEK_API_KEY` | 你的 DeepSeek key |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` |
| `MODEL` | `deepseek-chat` |
| `EMBEDDING_API_KEY` | 你的 SiliconFlow key |
| `EMBEDDING_BASE_URL` | `https://api.siliconflow.cn/v1` |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` |
| `RERANK_MODEL` | `BAAI/bge-reranker-v2-m3` |
| `PYTHON_VERSION` | `3.12.8` |

> ⚠️ key 直接粘进去，不要带引号和空格。

## 3. 部署后的两个预期行为

| 现象 | 原因 | 处理 |
|---|---|---|
| 首次打开很慢（~90s） | 免费实例冷启动 50s + 启动时重建索引 40s | 演示前 5 分钟先打开预热 |
| 每次休眠后第一次也慢 | 同上（磁盘是临时的，索引要重建） | 同上 |

启动日志里会有一行：

```
[startup] 索引已重建：63 块
```

看到它就说明索引好了。

## 4. 验证清单

- [ ] 首页能打开，右侧画布显示 8 个节点
- [ ] 底部显示「共 22 份制度文档 · 63 个切片」
- [ ] 问「出差住宿标准多少」→ 答 600/450/350 并带引用
- [ ] 问「今天天气怎么样」→ 拒答，tokens=0
- [ ] 上传一份 .md → 等 40s → 文档数 +1

## 5. 常见失败

| 报错 | 原因 | 解决 |
|---|---|---|
| `ModuleNotFoundError: No module named 'dotenv'` | requirements 没装全 | 确认 build command 用 `pip install -r requirements.txt` |
| 启动超时 / 502 | 索引重建超过平台等待时间 | 删掉 Health Check Path，或升级实例 |
| 问答报 401 | key 没配或带了引号 | 检查 Environment |
| 上传报 500 | 磁盘只读 | 免费实例可写，检查 `data/docs` 权限 |