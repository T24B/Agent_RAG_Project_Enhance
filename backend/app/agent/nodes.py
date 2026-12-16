"""
Agent 节点集合：每个节点都是纯函数（吃 state，吐增量），可独立单测。

车道 A  list     : classify -> list_node ──────────────────────────────┐
车道 B  research : classify -> retrieve -> grade ⇄ rewrite -> (search) ─┤
车道 C  direct   : classify -> generate(direct 分支) ──────────────────┤
车道 D  agent    : classify -> agent 子图(agent ⇄ tools) ──────────────┤
                                                                      ▼
                                                                 finalize

所有车道都汇入 finalize：来源去重编号、引用校验、历史写入，只在那里做一次。
（旧版在 generate 里拼引用脚注、在多个节点写 chat_history，导致重复与不一致。）
"""
import re
from typing import List

from langchain_core.documents import Document
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.agent.state import AgentState
from app.config import get_logger
from app.config.prompt import (
    AGENT_SYSTEM_TEMPLATE,
    CLASSIFY_PROMPT,
    GENERATE_DIRECT_TEMPLATE,
    GENERATE_SYSTEM_TEMPLATE,
    GENERATE_USER_TEMPLATE,
    GRADE_PROMPT,
    REWRITE_QUERY_PROMPT,
)
from app.config.settings import DEFAULT_RETRIEVE_STRATEGY, DEFAULT_TOP_K, get_llm
from app.services import format_kb_files_text, get_kb_stats
from app.services import retrieve_with_strategy
from app.services import is_list_files_query
from app.tools import READONLY_TOOLS
from app.tools.kb_tool import format_retrieved_docs
from app.tools.search_tool import search_and_format

logger = get_logger("agent.nodes")

LANES = ("list", "research", "direct", "agent")

# 关键词规则阈值：命中就不必再花一次 LLM 调用去判相关性
KEYWORD_MATCH_THRESHOLD = 0.3
_STOP_WORDS = {
    "的", "是", "在", "哪", "什么", "怎么", "如何", "有", "和", "与", "及",
    "或", "了", "吗", "呢", "吧", "啊", "我", "你", "他", "她", "它", "们",
    "这", "那", "一", "个", "些", "多", "少", "大", "小", "新", "旧", "最",
    "更", "很", "太", "不", "没", "无", "可以", "能", "会", "要", "想",
    "需要", "请问", "请", "告诉", "知道", "了解", "年", "月", "日", "天",
    "the", "is", "are", "was", "were", "what", "how", "who", "when",
    "where", "why", "a", "an", "of", "in", "on", "at", "to", "for",
}


# ========================= 通用小工具 =========================

def to_messages(raw_history) -> List[BaseMessage]:
    """
    把 session JSON 的 {role, content} 还原成消息对象。

    旧代码直接把 dict 塞进 chat_history，而 _format_chat_history 用
    `isinstance(msg, HumanMessage)` 判角色，于是所有 dict 都被标成"助手"。
    """
    out: List[BaseMessage] = []
    for item in raw_history or []:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content") or ""
        if role == "user":
            out.append(HumanMessage(content=content))
        elif role == "assistant":
            out.append(AIMessage(content=content))
    return out


def format_chat_history(history, limit: int = 6) -> str:
    """
    唯一的对话历史格式化实现。
    旧版在同一函数里算了两遍；且 tool/system 消息混进来会破坏格式。
    """
    if not history:
        return "(无对话历史)"

    lines = []
    for msg in list(history)[-limit:]:
        if isinstance(msg, HumanMessage):
            role = "用户"
        elif isinstance(msg, AIMessage):
            role = "助手"
        else:
            continue  # ToolMessage / SystemMessage 不进提示词
        content = (msg.content or "").strip()
        if content:
            lines.append(f"{role}：{content}")

    return "\n\n".join(lines) or "(无对话历史)"


def _keyword_match_score(question: str, documents: List[Document]) -> float:
    """问题关键词在检索片段中的命中率（0~1），用于 grade 的零成本预判。"""
    import jieba

    words = jieba.lcut(question or "")
    keywords = [w for w in words if w not in _STOP_WORDS and len(w) > 1]
    if not keywords:
        return 0.0

    doc_text = " ".join(d.page_content for d in documents).lower()
    matched = sum(1 for kw in keywords if kw.lower() in doc_text)
    return matched / len(keywords)


def _format_documents_for_grade(documents: List[Document], max_chars: int = 1500) -> str:
    """评估用的精简片段（超长片段截断，省 token）。"""
    if not documents:
        return "(未检索到任何文档)"

    parts = []
    for i, doc in enumerate(documents, start=1):
        text = (doc.page_content or "").strip()
        if len(text) > max_chars:
            text = text[:max_chars] + "…"
        parts.append(f"[文档{i}]\n{text}")
    return "\n\n".join(parts)


def _first_line(text: str, max_len: int = 200) -> str:
    """取模型输出的第一行有效内容（改写查询时用，防御模型爱加解释）。"""
    for line in (text or "").splitlines():
        cleaned = line.strip().strip('"').strip("'").strip("`").strip()
        if cleaned:
            return cleaned[:max_len]
    return ""


# ========================= 车道分流 =========================

def classify_node(state: AgentState) -> dict:
    """
    四车道分流。

    - 先用正则快路（0 成本）识别"库里有啥"
    - 再用普通文本输出 + 严格解析判定 research / direct / agent

    刻意不用 with_structured_output：DashScope 兼容模式对它支持不稳，
    日志里出现过 400 "must contain the word 'json'"，一次失败整条请求就挂。
    """
    question = (state.get("question") or "").strip()

    if is_list_files_query(question):
        logger.info("规则命中清单类问题 → lane=list")
        return {"lane": "list", "query": question}

    lane = "research"
    try:
        raw = get_llm(temperature=0).invoke(
            CLASSIFY_PROMPT.format(question=question)
        ).content or ""
        hit = re.search(r"\b(research|direct|agent|list)\b", raw.lower())
        if hit:
            lane = hit.group(1)
        else:
            logger.warning(f"classify 输出无法解析，回落 research：{raw[:80]!r}")
    except Exception as e:
        logger.warning(f"classify 调用失败，回落 research：{e}")

    logger.info(f"classify → lane={lane}")
    return {"lane": lane}


# ========================= 车道 A：清单 =========================

def list_node(state: AgentState) -> dict:
    """确定性回答"库里有啥"：0 次 LLM，纯读向量库元数据。"""
    stats = get_kb_stats()
    total, sources = stats

    answer = format_kb_files_text(stats)
    cards = [
        {"index": i, "type": "knowledge_base", "source": name}
        for i, (name, _chunks) in enumerate(sources, start=1)
    ]

    logger.info(f"list_node：{len(sources)} 个文件 / {total} 个片段")
    return {"answer": answer, "sources": cards, "source_type": "knowledge_base"}


# ========================= 车道 B：检索 + 自反思 =========================

def retrieve_node(state: AgentState) -> dict:
    """
    按当前 query 检索。iteration 只在这里累加——它是回边的刹车片。
    旧版也累加，但没有任何地方读它，等于防循环机制不存在。
    """
    query = (state.get("query") or state.get("question") or "").strip()
    iteration = int(state.get("iteration") or 0) + 1

    try:
        documents = retrieve_with_strategy(
            query,
            strategy=DEFAULT_RETRIEVE_STRATEGY,
            top_k=DEFAULT_TOP_K,
        )
    except ValueError as e:
        # 业务性错误（向量库为空等），重试无意义
        logger.warning(f"第 {iteration} 轮检索跳过：{e}")
        documents = []
    # 其余异常交给节点上的 retry_policy 处理

    logger.info(f"第 {iteration} 轮检索 query={query!r} → {len(documents)} 个片段")
    return {"documents": documents, "iteration": iteration}


def grade_node(state: AgentState) -> dict:
    """
    判官：先用关键词规则（0 成本），不确定再问一次 LLM。

    与旧版的关键差别：规则判定结果会真正 return。
    旧版 score 低于阈值时不返回，直接穿透到 LLM，等于规则模式根本没生效。
    """
    question = state.get("question") or ""
    documents = state.get("documents") or []

    if not documents:
        return {"sufficient": False, "grade_reason": "未检索到任何片段"}

    score = _keyword_match_score(question, documents)
    if score >= KEYWORD_MATCH_THRESHOLD:
        logger.info(f"grade 规则命中：keyword={score:.2f} ≥ {KEYWORD_MATCH_THRESHOLD}")
        return {"sufficient": True, "grade_reason": f"关键词匹配 {score:.2f}"}

    try:
        raw = get_llm(temperature=0).invoke(
            GRADE_PROMPT.format(
                question=question,
                documents=_format_documents_for_grade(documents),
            )
        ).content or ""
        sufficient = "YES" in raw.upper()
        reason = f"LLM 判定（keyword={score:.2f}）"
    except Exception as e:
        # 判官挂了不能让整条回答陪葬：按关键词分数兜底
        sufficient = score > 0
        reason = f"LLM 判定失败，兜底 keyword={score:.2f}"
        logger.warning(f"grade LLM 失败，兜底 sufficient={sufficient}：{e}")

    logger.info(f"grade：sufficient={sufficient}（{reason}）")
    return {"sufficient": sufficient, "grade_reason": reason}


def rewrite_query_node(state: AgentState) -> dict:
    """回边的另一半：把查询改写成更可能命中的形式，然后回到 retrieve。"""
    question = state.get("question") or ""
    current = (state.get("query") or question).strip()
    new_query = current

    try:
        raw = get_llm(temperature=0.3).invoke(
            REWRITE_QUERY_PROMPT.format(question=question, query=current)
        ).content or ""
        candidate = _first_line(raw)
        if candidate and candidate != current:
            new_query = candidate
    except Exception as e:
        logger.warning(f"查询改写失败，沿用原查询：{e}")

    logger.info(f"查询改写：{current!r} → {new_query!r}")
    return {"query": new_query}


def search_node(state: AgentState) -> dict:
    """联网兜底：直接调 service 层函数，全程不经过工具协议。"""
    query = (state.get("query") or state.get("question") or "").strip()
    text, sources = search_and_format(query, max_results=3)
    logger.info(f"联网兜底 query={query!r} → {len(text)} 字符 / {len(sources)} 条来源")
    return {"search_results": text, "sources": sources}


# ========================= 生成 =========================

def generate_node(state: AgentState) -> dict:
    """
    基于上下文生成（也承担 direct 车道）。

    不拼引用脚注、不写 chat_history —— 这两件事统一由 finalize 负责。
    """
    question = state.get("question") or ""
    history_text = format_chat_history(state.get("chat_history"))

    # --- direct 车道：常识直答 ---
    if state.get("lane") == "direct":
        chain = (
            ChatPromptTemplate.from_messages([("system", GENERATE_DIRECT_TEMPLATE)])
            | get_llm()
            | StrOutputParser()
        )
        answer = chain.invoke({"question": question, "chat_history": history_text})
        return {"answer": answer, "sources": []}

    # --- research 车道：知识库 +（可选）网络 ---
    documents = state.get("documents") or []
    search_results = (state.get("search_results") or "").strip()

    kb_text, kb_sources = format_retrieved_docs(documents)

    parts = []
    if documents:
        parts.append("【知识库检索结果】\n" + kb_text)
    if search_results and not search_results.startswith("(网络搜索"):
        parts.append("【网络搜索结果】\n" + search_results)
    context_text = "\n\n".join(parts) or "(无相关上下文)"

    chain = (
        ChatPromptTemplate.from_messages([
            ("system", GENERATE_SYSTEM_TEMPLATE),
            ("human", GENERATE_USER_TEMPLATE),
        ])
        | get_llm()
        | StrOutputParser()
    )
    answer = chain.invoke({
        "context": context_text,
        "question": question,
        "chat_history": history_text,
    })

    # search_node 产出的网络来源已写进 state["sources"]，这里只补知识库来源
    sources = list(kb_sources) + list(state.get("sources") or [])
    logger.info(f"generate：知识库来源 {len(kb_sources)} 个 / 网络来源 {len(sources) - len(kb_sources)} 个")
    return {"answer": answer, "sources": sources}


# ========================= 车道 D：自主子图 =========================

_BOUND_LLM_CACHE: dict = {}


def _bound_llm():
    """按 (provider, model) 缓存 bind_tools 后的模型，避免每次进节点都重建客户端。

    企业化改造：原实现读 st.session_state["llm_provider"/"llm_model"]，
    现改为读 settings 全局当前配置（与 get_llm() 同一来源）。
    """
    from app.config.settings import get_model_config

    cfg = get_model_config()
    provider = cfg.get("llm_provider", "")
    model = cfg.get("llm_model", "")
    key = (provider, model, len(READONLY_TOOLS))

    if key not in _BOUND_LLM_CACHE:
        _BOUND_LLM_CACHE[key] = get_llm().bind_tools(READONLY_TOOLS)
        logger.info(f"已为 {provider}/{model} 绑定 {len(READONLY_TOOLS)} 个只读工具")
    return _BOUND_LLM_CACHE[key]


def _looks_like_tool_unsupported(err: Exception) -> bool:
    """部分 OpenAI 兼容网关不支持 tools，识别后走降级分支而不是把 400 抛给用户。"""
    msg = str(err).lower()
    return any(k in msg for k in ("tool", "function_call", "response_format", "json_object"))


def agent_node(state: AgentState) -> dict:
    """
    车道 D 的决策节点：
      - 模型返回 tool_calls → 图走 tools 节点执行，再回到这里（ReAct 循环）
      - 模型返回纯文本     → 子图走到 END，答案交回主图
    """
    history = list(state.get("chat_history") or [])

    # 首次进入补上本轮问题；工具回调进来时最后一条是 ToolMessage，不再追加
    if not history or not isinstance(history[-1], (HumanMessage, ToolMessage)):
        history = history + [HumanMessage(content=state.get("question") or "")]

    messages = [SystemMessage(content=AGENT_SYSTEM_TEMPLATE)] + history

    try:
        ai: AIMessage = _bound_llm().invoke(messages)
    except Exception as e:
        if _looks_like_tool_unsupported(e):
            logger.warning(f"当前模型不支持 tool calling，降级为无工具直答：{e}")
            ai = get_llm().invoke(messages)
        else:
            raise

    if getattr(ai, "tool_calls", None):
        logger.info(f"模型决定调用工具：{[c.get('name') for c in ai.tool_calls]}")

    return {"chat_history": [ai]}


def collect_sources(messages: List[BaseMessage]) -> List[dict]:
    """
    从 ToolMessage.artifact 还原结构化来源。
    artifact 是结构化数据，不用猜。
    """
    kb: List[dict] = []
    web: List[dict] = []
    seen = set()

    for m in messages or []:
        if not isinstance(m, ToolMessage):
            continue
        artifact = getattr(m, "artifact", None)
        if not isinstance(artifact, list):
            continue

        for s in artifact:
            if not isinstance(s, dict):
                continue
            if s.get("type") == "web":
                key = ("web", s.get("url") or s.get("title"))
                if not key[1] or key in seen:
                    continue
                seen.add(key)
                web.append({
                    "index": 0, "type": "web",
                    "url": s.get("url", ""), "title": s.get("title", ""),
                })
            else:
                key = ("kb", s.get("source"))
                if not key[1] or key in seen:
                    continue
                seen.add(key)
                item = {"index": 0, "type": "knowledge_base", "source": key[1]}
                if "rerank_score" in s:
                    item["rerank_score"] = s["rerank_score"]
                kb.append(item)

    return kb + web


# ========================= 确定性收尾 =========================

def _dedup_and_number(sources: List[dict]) -> List[dict]:
    """全项目唯一的来源去重 + 连续编号实现。"""
    out: List[dict] = []
    seen = set()

    for s in sources or []:
        if not isinstance(s, dict):
            continue
        kind = s.get("type") or "knowledge_base"
        key = (kind, s.get("url") or s.get("title") or s.get("source"))
        if not key[1] or key in seen:
            continue
        seen.add(key)

        item = {"index": 0, "type": kind}
        if kind == "web":
            item["url"] = s.get("url", "")
            item["title"] = s.get("title", "")
        else:
            item["source"] = s.get("source", "")
            if "rerank_score" in s:
                item["rerank_score"] = s["rerank_score"]
        out.append(item)

    for i, s in enumerate(out, start=1):
        s["index"] = i
    return out


def _derive_source_type(sources: List[dict]) -> str:
    """UI 靠它决定 caption 与卡片图标，必须是确定性的四个值之一。"""
    if not sources:
        return "direct"
    kinds = {s.get("type") for s in sources}
    if kinds == {"web"}:
        return "web"
    if kinds == {"knowledge_base"}:
        return "knowledge_base"
    return "mixed"


def _verify_citations(answer: str, sources: List[dict]) -> str:
    """有来源但正文一个都没提到 → 加一行提示，避免"看起来有引用其实没标"。"""
    if not sources or not answer:
        return answer

    mentioned = any(
        (s.get("source") and s["source"] in answer) or (s.get("url") and s["url"] in answer)
        for s in sources
    )
    if mentioned:
        return answer
    return answer + "\n\n> ⚠️ 以上回答未在正文中标注具体来源，请结合下方引用卡片核对。"


def finalize_node(state: AgentState) -> dict:
    """
    所有车道的唯一出口。只在这里做：
      1. 兜底取答案（agent 车道的答案藏在最后一条 AIMessage 里）
      2. 来源去重 + 连续编号 + 引用校验
      3. 判定 source_type
      4. 唯一的历史写入点（消除多节点重复 append）
    """
    history = list(state.get("chat_history") or [])

    answer = (state.get("answer") or "").strip()
    if not answer:
        for m in reversed(history):
            if isinstance(m, AIMessage) and (m.content or "").strip():
                answer = m.content.strip()
                break
    answer = answer or "（本次没有生成有效回答）"

    merged = list(state.get("sources") or []) + collect_sources(history)
    sources = _dedup_and_number(merged)
    answer = _verify_citations(answer, sources)

    update = {
        "answer": answer,
        "sources": sources,
        "source_type": _derive_source_type(sources),
    }

    # agent 车道已经把最终 AIMessage 写进历史了，避免再追加一条一模一样的
    already_written = (
        bool(history)
        and isinstance(history[-1], AIMessage)
        and (history[-1].content or "").strip() == answer
    )
    if not already_written:
        update["chat_history"] = [AIMessage(content=answer)]

    logger.info(f"finalize：答案 {len(answer)} 字，来源 {len(sources)} 个，类型 {update['source_type']}")
    return update
