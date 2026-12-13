# 基于 LangGraph 的个人知识库问答 Agent（RAG）

> 一个**非玩具级**的端到端 RAG Agent：不是"检索→拼接→生成"的单链路 Demo，而是把问答拆成
> **意图分流 + 自反思检索 + 联网兜底 + 自主工具调用** 四条车道，用 LangGraph 状态图统一编排，
> 所有车道共用一个确定性收尾节点（引用去重编号、来源校验、历史写入）。
>
> 技术栈：Python 3.10+ · LangGraph · LangChain · Chroma · BM25（jieba 分词）· DashScope Rerank · Tavily · Streamlit

---

##

- **自研 LangGraph 四车道状态机**：`list / research / direct / agent` 分流，`retrieve → grade → rewrite → retrieve` 自反思回边（≤3 轮刹车），超轮转 Tavily 联网兜底；节点级 `RetryPolicy` 分级重试，避免双层重试叠加等待。
- **混合检索 + 重排序**：向量检索与 jieba-BM25 用 RRF（`EnsembleRetriever`）融合，再经 DashScope `qwen3-rerank` 精排；四种策略 `vector / hybrid / rerank / full` 可单测对比，默认 `hybrid`。
- **成本分级路由**：清单类问题正则快路 0 次 LLM；`grade` 先用 jieba 关键词规则（阈值 0.3）零成本判定，不足才调 LLM 当判官，失败按关键词分数兜底——不因判官挂掉整条回答陪葬。
- **多 Provider 模型工厂**：DashScope / DeepSeek / OpenRouter（OpenAI 兼容）/ Ollama 本地，LLM 与 Embedding 独立配置；缓存按 `(provider, model, temperature)` 做 key，侧边栏切换即全局生效，`temperature=0` 不被吞。
- **工具安全边界**：进图工具全部只读、标量入参、出错转字符串不抛异常；删除/重建索引等写入操作故意留在 UI 层，杜绝模型误触不可逆操作。
- **分层解耦**：UI(`app/ui`) → Services(`app/services`) → Agent/Retrievers/Loaders，Agent 节点是吃 state 吐增量的纯函数，可脱离 UI 单测；Prompt、来源格式化、引用编号各只有一个实现出口。

---

## 核心架构

### 1. 四车道状态图（LangGraph）

```
                    ┌─ list ──────► list_kb ─────────────────────────────┐
classify ───────────┤                                                    │
(LLM+规则快路分流)     ├─ research ──► retrieve ─► grade ─┬─► generate ────┤
                    │                    ▲            ├─► rewrite ───────┘ (回边，≤3 轮)
                    │                    └────────────┘ └─► search_web ─► generate
                    ├─ direct ────────────────────────► generate ────────┤
                    └─ agent ──► [ agent ⇄ tools ] ReAct 子图 ───────────┘
                                                                      ▼
                                                               finalize（唯一出口）
```

| 车道 | 适用场景 | 特点 |
|---|---|---|
| **A · list** | "库里有啥文件" | 正则快路 + 直读向量库元数据，**0 次 LLM**，确定性回答 |
| **B · research** | 知识库内容问答（默认车道） | 检索→评估→(改写回环)→生成；3 轮仍不足自动转联网兜底 |
| **C · direct** | 常识/闲聊/算术 | 直答，不检索、不伪造引用 |
| **D · agent** | "先列清单再挑文件对比"多步任务 | 独立编译的 ReAct 子图（`agent ⇄ tools`），可独立演进/单测 |

设计要点（`app/agent/graph.py`、`app/agent/nodes.py`）：

- **回边即核心**：`grade → rewrite → retrieve` 构成全图唯一的自我修正环，`iteration` 只在 `retrieve` 累加、`after_grade` 读取，是防无限循环的刹车片（`MAX_RETRIEVE_ROUNDS = 3`）。
- **双层兜底**：检索不足先改写查询重试，用完轮次转 Tavily 联网搜索，再拼进上下文生成——回答永不因"库里没有"而直接放弃。
- **分级重试**：LLM 由 `ChatOpenAI(max_retries=3)` 自带重试；非 LLM 网络节点单独挂 `RetryPolicy`（retrieve 3 次、list/search 2 次），避免手写 `sleep` 循环与双层重试叠加。
- **确定性收尾 `finalize`**：所有车道唯一的出口——来源合并、`ToolMessage.artifact` 结构化还原、去重连续编号、正文引用校验（有来源却未提及时加提示行）、`source_type` 判定、唯一历史写入点。杜绝旧版"多节点重复拼引用/重复写历史"的漂移。
- **刻意不用 `with_structured_output`**：DashScope 兼容模式对其支持不稳定（实测 400 `must contain the word 'json'`），改为普通文本输出 + 正则严格解析，解析失败回落默认车道。

节点均为纯函数（入参 `AgentState`、只返回增量 dict），`AgentState.chat_history` 用 `add_messages` reducer 累积——因此每个节点可单独单测。

### 2. 混合检索与重排序（`app/retrievers/`）

```
问题 → ┌ 向量检索 (Chroma) ─────┐
       │                      ├─ RRF 融合 (EnsembleRetriever, 0.5/0.5) → Top-K
       └ BM25 (jieba 分词) ─────┘                                   │
                                                              DashScope Rerank 精排 → Top-3
```

- **向量检索**：Chroma 持久化（`data/vector_db`），Embedding 可切换（DashScope / OpenRouter / Ollama）。
- **BM25 关键词检索**：自研 `BM25Retriever`（继承 LangChain `BaseRetriever`），`rank_bm25.BM25Okapi` + jieba 中文分词（英文/数字小写化），补向量检索对专有名词、报错原文、配置项的精确命中短板。
- **RRF 融合**：`EnsembleRetriever` 倒数排名融合，权重可调；默认 `hybrid` 即兼顾语义与字面。
- **重排序**：DashScope `TextReRank` API（`qwen3-rerank` / `gte-rerank-v2`），按相关性分数精排，结果回写 `rerank_score` 到 metadata 并在 UI 来源卡片展示。
- **四策略可对比**：`retrieve_with_strategy` 支持 `vector / hybrid / rerank / full`，Agent 与工具层共用同一入口，便于做策略消融测试。

文档处理链路：`LoaderFactory` 按扩展名分发（PDF / 纯文本 / 网页 URL）→ Markdown 用标题层级切分（`MarkdownHeaderTextSplitter` + 递归字符切分，保留 Header 元数据），其余用递归字符切分（默认 500 字 / 重叠 50）→ 分批（5/批）向量化入库，规避单次请求过大。

### 3. 成本分级：先规则，后模型（`app/agent/nodes.py`、`app/services/router.py`）

| 环节 | 零成本判定 | 模型介入条件 |
|---|---|---|
| 清单意图 | 正则规则（含反例排除："有没有关于 X 的文件"是查内容不是查清单） | 命中直接走 list 车道 |
| 车道分流 | — | `temperature=0` 调 LLM 只输出一个词，正则解析，失败回落 `research`（宁可多检索，不可漏检） |
| 检索评估 `grade` | jieba 关键词命中率 ≥ 0.3 直接判 `sufficient` | 不足才用 LLM 当判官（`YES/NO`）；判官异常按关键词分数兜底 |

### 4. 工具安全边界（`app/tools/`）

进图的 6 个只读工具：`list_kb_files` / `search_kb`（语义检索，四策略可选）/ `find_in_kb`（字面精确查找，统计命中次数）/ `list_kb_outline`（md/txt 目录预览）/ `search_web` / `get_current_datetime`。

**准入四条，写进代码注释作为硬约束**：入参只用标量（模型填得出来）· 只读或幂等可逆 · 问答检索语义而非管理语义 · 出错转字符串返回、绝不中断整图。

> **故意不进图**：删除文档、重建索引、导入文件、删除会话留给人在 UI 点按钮——模型不应该能执行不可逆的写操作。这也是本项目区别于"万能 Agent" Demo 的工程判断。

结构化来源通过 `response_format="content_and_artifact"`：工具返回正文给模型，结构化来源走 `artifact`，`finalize` 直接还原——不靠正则反解文本猜来源。

### 5. 多 Provider 模型工厂（`app/config/settings.py`）

- LLM：DashScope（qwen3.5-plus / qwen3.7-flash）、DeepSeek、OpenRouter、Ollama 本地（qwen3:8b），均走 OpenAI 兼容接口或 `ChatOllama`。
- Embedding：DashScope `text-embedding-v4`、OpenRouter、Ollama；针对 DashScope 兼容模式禁用 tiktoken 分词（`check_embedding_ctx_length=False`，否则 400）。
- **全局当前配置 `_current` + `set_model_config()`**：侧边栏 `on_change` 回调与 `_init_session_state` 双路同步，`get_llm()/get_embedding()` 裸调用即取当前配置；缓存按 `(provider, model, temperature)` 分 key，切换不需重启进程、不需重建 Agent 图（节点是调用时取模型，而非建图时绑定）。
- `temperature` 用 `is None` 判定默认值，`temperature=0`（classify/grade 用）不会被 `or 0.7` 的 falsy 坑吞掉。

### 6. 分层与单一出口原则

```
app/ui/           Streamlit 界面层（会话管理 / 知识库管理 / 设置面板）—— 只渲染与触发，不写业务逻辑
app/agent/        LangGraph 状态机：graph（编排）/ nodes（纯函数节点）/ state / 会话持久化
app/services/     业务服务层：kb_service（入库/检索/删除/重建）/ kb_catalog（"库里有啥"唯一出口）
                  search_service（Tavily 统一出口）/ upload_service / router（正则意图快路）
app/retrievers/   VectorRetriever / BM25Retriever / HybridRetriever(RRF) / Reranker
app/loaders/      BaseLoader 抽象 + 工厂分发（PDF / 文本 / 网页）
app/splitters/    通用递归切分 + Markdown 标题切分
app/vectorstore/  Chroma 工厂（读/写分离，写入分批）
app/tools/        只读工具注册表 READONLY_TOOLS + kb/search/util 三类工具
app/config/       settings（配置与模型工厂）/ prompt（Prompt 集中管理）/ logger（按日轮转+过期清理）
```

**单一出口**是本项目刻意坚持的原则：来源格式化（`format_retrieved_docs`）、"库里有啥"文案（`format_kb_files_text`）、引用去重编号（`_dedup_and_number`）、对话历史格式化、Tavily 调用（`search_and_format`）、Prompt 文案——每件事全项目只有一个实现，消除多处维护漂移（如旧版"同一规则写两遍"已收敛）。

### 7. 会话与持久化

- **双层记忆**：LangGraph `MemorySaver`（进程内 checkpoint，`thread_id` 隔离）负责多轮上下文；`app/agent/session_store.py` 以 JSON 落盘到 `data/sessions/`（标题取首条用户消息前 24 字），冷启动时 `seed_history` 预热，仅当该 thread 尚无 checkpoint 时生效，避免与 checkpoint 重复写入。
- **多轮上下文控制**：`format_chat_history` 只取最近 6 条 Human/AI 消息进 Prompt，Tool/System 消息不进提示词。
- **知识库管理**：上传先落 `data/uploads/`（不自动入库）→ 勾选导入（重名跳过）→ 按 `source` 元数据删除（先 `where` 查 id 再批量删，规避 Chroma API 限制）→ 重建索引（删 collection + 清持久化目录 + 全量重导，防 WAL/SHM 残留）。

---

## 功能一览

- 📚 **文档入库**：PDF / MD / TXT / HTML / 网页 URL 上传、切分、向量化；已入库/待入库分区管理
- 💬 **四车道问答**：清单直答、知识库检索问答（自反思回环）、常识直答、多步自主任务（ReAct 工具子图）
- 🔍 **联网兜底**：知识库不足时自动 Tavily 搜索，来源标注网络标题与 URL
- 📎 **引用溯源**：每条回答附来源卡片（知识库文件名+rerank 分数 / 网络 URL），正文未标引用时自动加核对提示
- ⚙️ **模型面板**：LLM / Embedding / Rerank 三组独立切换，切换即全局生效
- 🗂️ **会话管理**：新建/切换/删除历史会话，关页后可恢复追问

---

## 快速开始

```bash
uv sync
# 配置 .env（按需填写，至少配置一个 LLM 提供商）
```

`.env` 示例：

```ini
# DashScope（默认 LLM + Embedding + Rerank 提供商）
DASHSCOPE_API_KEY=sk-xxxx
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1

# 可选：DeepSeek / OpenRouter（OpenAI 兼容）
DEEPSEEK_API_KEY=sk-xxxx
DEEPSEEK_BASE_URL=https://api.deepseek.com
OPENROUTER_API_KEY=sk-xxxx

# 可选：Ollama 本地服务
OLLAMA_BASE_URL=http://localhost:11434

# 可选：Tavily 联网搜索
TAVILY_API_KEY=tvly-xxxx
```

```bash
# 4. 启动
streamlit run main.py
```

启动后在侧边栏「📁 知识库管理」上传文档并导入，再到聊天区提问即可。LLM / Embedding / Rerank 提供商与模型可在「⚙️ 设置」面板随时切换，无需重启。

> ⚠️ 切换 Embedding 模型后，向量维度可能与已入库数据不一致，请在知识库管理中执行「重建索引」。

---

## 目录结构

```
Agent_RAG_Project/
├── main.py                        # 入口：渲染 Streamlit 聊天界面
├── requirements.txt
├── .env                           # API Key 等敏感配置（不入版本库）
├── app/
│   ├── agent/                     # LangGraph 状态机
│   │   ├── graph.py               #   主图 + ReAct 子图编排、路由、重试策略
│   │   ├── nodes.py               #   classify / retrieve / grade / rewrite / generate / finalize 等纯函数节点
│   │   ├── state.py               #   AgentState（TypedDict，chat_history 用 add_messages 累积）
│   │   └── session_store.py       #   会话 JSON 落盘（save / load / list / delete）
│   ├── services/                  # 业务层（UI 与检索/工具共用同一出口）
│   │   ├── kb_service.py          #   入库 / 四策略检索 / 删除 / 重建索引
│   │   ├── kb_catalog.py          #   知识库清单唯一实现（get_kb_stats / format_kb_files_text）
│   │   ├── search_service.py      #   Tavily 统一出口：文本 + 结构化来源
│   │   ├── upload_service.py      #   上传文件管理
│   │   └── router.py              #   清单类意图正则快路（0 成本）
│   ├── retrievers/                # 检索器族
│   │   ├── vector_retriever.py    #   Chroma 向量检索
│   │   ├── bm25_retriever.py      #   BM25Okapi + jieba 分词（继承 BaseRetriever）
│   │   ├── hybrid_retriever.py    #   RRF 加权融合（EnsembleRetriever）
│   │   └── reranker.py            #   DashScope TextReRank 精排
│   ├── loaders/                   # 文档加载：BaseLoader 抽象 + 工厂分发
│   ├── splitters/                 # 通用递归切分 + Markdown 标题层级切分
│   ├── vectorstore/               # Chroma 工厂：get（读）/ init（写，分批）
│   ├── tools/                     # 只读工具：知识库检索(4) + 联网搜索 + 时间
│   ├── config/                    # settings（配置/模型工厂）/ prompt / logger
│   └── ui/                        # Streamlit 界面：聊天 / 会话面板 / 知识库管理 / 设置面板
└── data/                          # 运行时数据（uploads / vector_db / sessions / logs，自动创建）
```

---

## 技术栈

| 层 | 选型 |
|---|---|
| Agent 编排 | LangGraph（StateGraph、条件边、子图编译、MemorySaver checkpoint、`RetryPolicy`） |
| LLM 应用框架 | LangChain（ChatModel / Embeddings / Retrievers / Tools / LCEL 链） |
| LLM 提供商 | DashScope、DeepSeek、OpenRouter（OpenAI 兼容）、Ollama 本地 |
| 向量库 | Chroma（本地持久化，`langchain-chroma`） |
| 关键词检索 | rank-bm25（BM25Okapi）+ jieba 中文分词 |
| 重排序 | DashScope TextReRank（qwen3-rerank） |
| 联网搜索 | Tavily |
| 文档处理 | pypdf、unstructured（HTML）、Markdown 标题切分 |
| 界面 | Streamlit（`cache_resource` 缓存 Agent 图、`session_state` 会话管理） |
| 配置/日志 | python-dotenv（`.env`）、logging（按日轮转 + 过期自动清理） |

---

## 设计取舍与踩坑记录（面试高频追问，代码注释均有出处）

- **不用 `with_structured_output`**：DashScope OpenAI 兼容模式下实测报 400 `must contain the word 'json'`，一次失败整条请求挂掉 → 改普通文本 + 正则解析 + 默认回落。
- **不用工具协议调联网兜底**：车道 B 的 `search_node` 直接调 service 层函数，确定性链路不绕模型决策；工具协议只留给真正自主的车道 D。失败返回可读文本而非抛异常，避免"兜底能力失败炸掉整张图"。
- **DashScope Embedding 禁 tiktoken**：`OpenAIEmbeddings` 默认用 tiktoken 切 token 列表发送，DashScope 兼容模式只接受字符串 → 400；置 `check_embedding_ctx_length=False` 修复。
- **Chroma 分批写入**：入库 5 个 chunk 一批 `add_documents`，避免大文档单次 Embedding 请求超限。
- **删除按 id 不按 filter**：`langchain-chroma` 的 `delete` 不支持 `filter` 参数 → 先 `get(where=...)` 查 id 再批量删除。
- **双层记忆防重复**：JSON 历史只在冷启动播种（该 thread 无 checkpoint 时），否则与 `add_messages` 通道重复累积。
- **grade 规则必须真 return**：早期版本规则判定后未 return 直接穿透到 LLM，等于规则模式失效——这类"看起来写了其实没生效"的坑在代码注释中逐一标注了修复背景。
- **日志分级**：控制台 INFO、文件 DEBUG 按日轮转，启动时自动清理过期日志（`LOG_KEEP_DAYS`）。

---

## 路线图（可扩展点）

- Milvus 向量库支持（`vectorstore_factory` 已留 provider 分支）
- checkpointer 换 SQLite 持久化，实现进程重启不丢会话
- 检索策略评测集：基于 `retrieve_with_strategy` 做四策略 Recall@k / MRR 消融对比
- Embedding 切换时维度校验与一键重建索引提示
- Agent 节点级单元测试（节点纯函数 + `run_agent` 入口已预留可测面）

---

## License

个人学习与面试作品，代码为原创实现（依赖 LangChain / LangGraph 等开源库）。
