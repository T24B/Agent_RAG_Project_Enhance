# Backend（FastAPI + LangGraph）

企业级 RAG 后端服务，保留原 LangGraph 四车道状态图核心逻辑，通过 FastAPI 提供前后端分离接口。

## 启动

```bash
cd backend
pip install -r requirements.txt   # 或 uv sync
cp .env.example .env              # 填写 API Key
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# 或
python main.py
```

- API 文档：http://127.0.0.1:8000/docs
- 健康检查：`GET /api/v1/health`

## 目录

```
backend/
├── main.py                # uvicorn 启动入口
├── app/
│   ├── main.py            # FastAPI 应用工厂（lifespan / CORS / 日志 / 异常信封）
│   ├── api/               # HTTP 适配层：schemas / deps / exceptions / routes
│   ├── agent/             # LangGraph 四车道状态机（核心逻辑未改动）
│   ├── services/          # 知识库、上传、Tavily 搜索等业务服务
│   ├── retrievers/        # Vector / BM25 / Hybrid(RRF) / Reranker
│   ├── loaders/ splitters/ vectorstore/ tools/ config/
│   └── ...
├── requirements.txt
├── pyproject.toml
├── .env.example
└── Dockerfile
```

运行数据默认写入 `backend/data/`：`uploads`（上传源文件）、`vector_db`（Chroma）、`sessions`（会话 JSON）、`logs`。
配置加载 `backend/.env`。

## Docker

```bash
cp .env.example .env
docker build -t agent-rag-backend .
docker run -p 8000:8000 --env-file .env -v "$(pwd)/data:/app/data" agent-rag-backend
```

或从仓库根目录执行 `docker compose up -d --build`。

## 说明

- 核心 `graph.py` / `nodes.py` 的图流程、回边、重试策略、工具安全边界均保持不变。
- 仅将模型配置来源从 Streamlit `session_state` 解耦到 `app/config/settings.py` 的全局配置。
- 模型配置存于进程内存；多 worker 部署时各进程配置不共享。
