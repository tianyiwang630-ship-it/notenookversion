# NotebookLM Web MVP

一个本地单用户 NotebookLM 风格 Web 应用，支持资料上传、解析、混合检索问答、思维导图和 Quiz 生成。

## 技术栈

- Backend: FastAPI, SQLite, FAISS, rank-bm25, MarkItDown
- Frontend: Vite, React, TypeScript
- Model API: OpenAI-compatible chat endpoint, local multilingual embedding

## 运行前准备

Python 使用 conda 环境 `dailyuse`。复制 `.env.example` 为 `.env`，填入你的模型接口配置。

LLM 通过 OpenAI-compatible 接口调用，必须配置 `OPENAI_API_KEY`、`OPENAI_BASE_URL` 和 `CHAT_MODEL`。Embedding 使用本地开源模型，默认是 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`，并默认只从本地缓存或本地目录加载，不在运行时联网下载。

本地 embedding 依赖：

```powershell
pip install sentence-transformers
```

如果你更换 `LOCAL_EMBEDDING_MODEL`，需要删除旧的 `data/faiss/` 并重新上传或重建索引。

`LOCAL_EMBEDDING_MODEL` 可以填 Hugging Face 已缓存的模型名，也可以填本地模型目录路径。

```powershell
copy .env.example .env
```

## 启动后端

```powershell
D:\Anaconda\envs\dailyuse\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查：

```powershell
curl http://127.0.0.1:8000/api/health
```

## 启动前端

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

浏览器打开 Vite 显示的本地地址，通常是 `http://127.0.0.1:5173`。

## 验证

后端测试：

```powershell
D:\Anaconda\envs\dailyuse\python.exe -m pytest backend/tests -q -p no:cacheprovider
```

前端类型检查和构建：

```powershell
cd frontend
node .\node_modules\typescript\bin\tsc --noEmit
npm.cmd run build
```
