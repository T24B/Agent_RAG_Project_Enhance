# 企业级 RAG 知识库问答系统

前后端分离的企业级 RAG 应用：`backend/`（FastAPI + 原 LangGraph 四车道状态机）+ `frontend/`（Vue 3 + TypeScript + Vite）。

- 后端核心图流程保持原实现不变：`list / research / direct / agent` 四车道、自反思回边、ReAct 子图、`RetryPolicy`、确定性 `finalize` 收尾。
- 前端为全新 Vue 3 SPA：问答（SSE 节点进度 + 引用卡片）、知识库管理、模型设置三大页面。

## 目录结构

```
Agent_RAG_Project/
├── backend/                      # 后端（FastAPI）
│   ├── main.py                   # 启动入口
│   ├── requirements.txt
│   ├── pyproject.toml
│   ├── .env.example
│   ├── Dockerfile
│   └── app/
│       ├── main.py               # FastAPI 应用工厂：lifespan / CORS / 日志 / 异常信封 / 路由
│       ├── api/                  # HTTP 适配层
│       │   ├── schemas.py        # pydantic 请求/响应模型
│       │   ├── deps.py           # Agent 图依赖注入、thread_id 校验
│       │   ├── exceptions.py     # BizException
│       │   └── routes/           # chat / sessions / knowledge / settings / health
│       ├── agent/                # LangGraph 状态机（核心逻辑原样保留）
│       ├── services/             # 业务服务层（入库/检索/删除/重建/上传/搜索）
│       ├── retrievers/           # Vector / BM25 / Hybrid(RRF) / Reranker
│       ├── loaders/ splitters/ vectorstore/ tools/ config/
│       └── ...
├── frontend/                     # 前端（Vue 3 + TypeScript + Vite）
│   ├── src/
│   │   ├── api/                  # http 客户端 + chat/knowledge/settings API
│   │   ├── stores/               # Pinia：chat / knowledge / settings
│   │   ├── views/                # ChatView / KnowledgeView / SettingsView
│   │   ├── components/           # MessageBubble / SourceCard / ChatInput / SessionSidebar
│   │   ├── router/ types/ utils/ styles/
│   ├── nginx.conf                # 生产托管 + /api 反代 + SSE 关闭缓冲
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── .env.example
└── README.md
```

## 快速开始（本地开发）

### 1. 后端

```bash
cd backend
uv sync                 # 或 pip install -r requirements.txt
cp .env.example .env    # 填写至少一个 LLM 提供商 API Key
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# 或 python main.py
```

- API 文档：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/api/v1/health
- 运行数据默认在 `backend/data/`（uploads / vector_db / sessions / logs）

### 2. 前端

```bash
cd frontend
npm install
npm run dev             # http://127.0.0.1:5173，/api 代理到 127.0.0.1:8000
```

先在「知识库管理」上传文档 → 勾选未入库文件 → 导入 → 回到「问答」提问。
模型可在「设置」页随时切换；切换 Embedding 后请执行重建索引。

### 3. Docker Compose

```bash
cp backend/.env.example backend/.env   # 填写 API Key
docker compose up -d --build
```

- 前端：http://127.0.0.1:8080
- 后端：http://127.0.0.1:8000
- 数据持久化：`backend/data/`

## API 一览（前缀 `/api/v1`）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/chat` | 同步问答 `{question, thread_id?}` |
| POST | `/chat/stream` | SSE 流式问答：`{type:"node"}` / `{type:"done", data}` / `{type:"error", data}` |
| GET/POST | `/sessions` | 会话列表 / 新建会话 |
| GET/DELETE | `/sessions/{thread_id}` | 会话详情 / 删除会话 |
| GET | `/knowledge/stats` | 知识库统计 |
| GET/POST | `/knowledge/uploads` | 待入库文件列表 / 上传文件（仅落盘） |
| POST | `/knowledge/import` | 导入选中文件（重名跳过） |
| DELETE | `/knowledge/documents/{source_name}` | 删除已入库文档 |
| DELETE | `/knowledge/uploads/{name}` | 删除待入库文件 |
| POST | `/knowledge/rebuild` | 重建索引 |
| GET | `/settings/model-options` | 可选模型清单 |
| GET/PUT | `/settings/model-config` | 读取 / 更新模型配置 |

错误响应统一信封（HTTP 4xx/5xx）：

```json
{ "code": 422, "msg": "请求参数校验失败", "data": null, "detail": "..." }
```

## 架构要点

- **后端核心未改动**：`backend/app/agent/graph.py`、`nodes.py`、`state.py` 以及 services / retrievers / loaders / splitters / vectorstore / tools / prompt / logger 保持原逻辑。
- **仅等价解耦 Streamlit**：
  - `backend/app/config/settings.py`：模型配置启动时用选项首项播种，新增 `get_model_config()` / `get_rerank_config()`，由 API 更新
  - `backend/app/agent/nodes.py::_bound_llm`：改为读取全局模型配置
  - `backend/app/retrievers/reranker.py`：改为读取全局 Rerank 配置
  - `backend/app/services/upload_service.py`：上传接口接受通用文件对象，不再依赖 Streamlit `UploadedFile`
- **前端**：Vue 3 `<script setup>` + TypeScript + Pinia + Vue Router + Axios；SSE 实时展示图节点执行进度。
- **企业化能力**：统一错误信封、参数校验、请求日志、CORS、lifespan 单例、会话 ID 正则校验、上传文件 basename 防护、模型配置入口合法性校验、生产 500 不泄露堆栈。
- **安全边界**：删除文档、重建索引、导入文件、删除会话仍只通过人工触发的 HTTP 接口执行，不进入 Agent 工具图。

## 注意

- 模型配置保存在后端进程内存中（与原设计一致）。多 worker 部署时配置不共享，建议单 worker 或后续持久化到外部存储。
- 如使用 `uv`，请先在 `backend/` 下执行 `uv lock && uv sync` 生成新的依赖锁文件。
- 项目根目录若仍残留迁移前的旧 `app/`、`backend` 占位、`docs/`、`.idea/`、旧 Dockerfile 等，可直接删除；部署请以 `backend/` 与 `frontend/` 为准。

## License

个人学习与面试作品，代码为原创实现（依赖 LangChain / LangGraph / FastAPI / Vue 等开源库）。
