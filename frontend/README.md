# Agent RAG 前端（Vue 3 + TypeScript + Vite）

企业级前后端分离前端，对接 FastAPI 后端 `/api/v1`。

## 技术栈

- Vue 3（`<script setup>`）+ TypeScript
- Vite 6 · Vue Router 4 · Pinia · Axios
- marked（Markdown 回答渲染）· SCSS

## 本地开发

```bash
cd frontend
npm install
npm run dev        # http://127.0.0.1:5173 ，/api 代理到 http://127.0.0.1:8000
```

前提：后端已启动（仓库根目录执行 `python main.py` 或 `uvicorn app.main:app --reload`）。
顶栏会显示后端连接状态；未连接时聊天会提示网络错误。

## 页面与接口映射

| 页面 | 路由 | 主要接口 |
|---|---|---|
| 问答 | `/` | `POST /chat/stream`（SSE 节点进度 + 最终回答）、会话 CRUD |
| 知识库管理 | `/knowledge` | `/knowledge/stats`、`/uploads`、`POST /import`、删除、`POST /rebuild` |
| 设置 | `/settings` | `GET /settings/model-options`、`GET/PUT /settings/model-config` |

## 目录

```
src/
  api/        http 客户端（统一信封/错误映射）+ chat/knowledge/settings 三组 API
  stores/     Pinia：chat（会话与流式状态）、knowledge、settings
  types/      与后端 schemas.py 对应的类型
  utils/      markdown 渲染、时间/来源格式化
  components/ SourceCard / MessageBubble / ChatInput / SessionSidebar
  views/      ChatView / KnowledgeView / SettingsView
  router/     路由表
```

## 构建

```bash
npm run build      # vue-tsc 类型检查 + vite build，产物 dist/
npm run preview    # 预览构建产物（4173）
```

生产部署：静态托管 `dist/`，并反代 `/api` 到后端，或设置 `VITE_API_BASE` 直连后端地址后重新构建。
