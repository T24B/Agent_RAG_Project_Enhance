"""
Agent 图：确定性主干 + 自反思回边 + 自主子图 + 确定性收尾。

  A. list     : classify ─────────────────────────────────► list_kb ──┐
  B. research : classify ─► retrieve ─► grade ─┬─► generate ─────────┤
                                    ▲          ├─► rewrite ─┐        │
                                    └──────────┘  (回边 ★)  │        │
                                    └─(超轮次)─► search_web ─► generate│
  C. direct   : classify ─────────────────────────────────► generate ─┤
  D. agent    : classify ─► agent 子图 (agent ⇄ tools) ──────────────┤
                                                                     ▼
                                                                 finalize ─► END

LangGraph 在这三处"非它不可"：
  1. grade ─► rewrite ─► retrieve 构成环（自我修正；纯 Python 要自写 while + 状态机）
  2. 逐节点 retry_policy（取代手写的 sleep 重试循环）
  3. agent 是编译好的**子图**，可独立测试、可独立演进

注意：LLM 重试由 ChatOpenAI(max_retries=3) 负责，这里只给真正走网络的
非 LLM 节点加重试策略，避免双层重试把等待时间叠成几十秒。
"""
from typing import Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import RetryPolicy

from app.agent.nodes import (
    agent_node,
    classify_node,
    finalize_node,
    generate_node,
    grade_node,
    list_node,
    retrieve_node,
    rewrite_query_node,
    search_node,
)
from app.agent.state import AgentState
from app.config.logger import get_logger
from app.tools import READONLY_TOOLS

logger = get_logger("agent.graph")

# ---------- 三个可调旋钮 ----------
MAX_RETRIEVE_ROUNDS = 3      # 检索最多尝试几轮（含首轮）→ 决定回边能绕几次
MAX_REACT_STEPS = 10         # agent 子图最多几次工具往返（本次用 recursion_limit 兜住）
RECURSION_LIMIT = 40         # 整图步数上限（默认 25 对 ReAct 偏紧）

_GLOBAL_MEMORY_SAVER: Optional[MemorySaver] = None


def get_memory_saver() -> MemorySaver:
    """
    进程内单例。

    注意：这是内存级检查点，**进程重启即失忆**。
    要做到"历史会话关页后还能继续追问"，换成持久化 checkpointer：
        pip install langgraph-checkpoint-sqlite
        from langgraph.checkpoint.sqlite import SqliteSaver
        SqliteSaver.from_conn_string("data/checkpoints.sqlite")
    """
    global _GLOBAL_MEMORY_SAVER
    if _GLOBAL_MEMORY_SAVER is None:
        _GLOBAL_MEMORY_SAVER = MemorySaver()
    return _GLOBAL_MEMORY_SAVER



def route_by_lane(state: AgentState) -> str:
    """classify 之后的分流。非法值一律回落到 research（最安全的车道）。"""
    lane = state.get("lane", "research")
    return lane if lane in ("list", "research", "direct", "agent") else "research"

def after_grade(state: AgentState) -> str:
    """
    grade 之后的三岔口——回边在这里闭合：
      够        → generate
      不够且有余 → rewrite（改查询）→ 再回 retrieve
      不够且用完 → search_web
    """
    if state.get("sufficient", False):
        return "generate"

    attempted = int(state.get("iteration") or 0)
    if attempted >= MAX_RETRIEVE_ROUNDS:
        logger.info(f"检索已尝试 {attempted} 轮仍不足，转联网兜底")
        return "search_web"

    logger.info(f"第 {attempted} 轮检索不足，改写查询后重试")
    return "rewrite"


# ========================= 车道 D：agent 子图 =========================

def _build_agent_subgraph() -> CompiledStateGraph:
    """
    独立的 ReAct 子图，只解决"步骤事先不知道"的任务。
    单独 compile 便于单测，也便于将来只动这条车道而不碰主干。
    """
    sub = StateGraph(state_schema=AgentState)

    sub.add_node("agent", agent_node)
    sub.add_node(
        "tools",
        ToolNode(
            READONLY_TOOLS,
            messages_key="chat_history",   # 复用现有字段名，UI 无需改动
            handle_tool_errors=True,       # 工具抛异常 → error ToolMessage，不中断整图
        ),
    )

    sub.set_entry_point("agent")
    sub.add_conditional_edges(
        "agent",
        lambda s: tools_condition(s, messages_key="chat_history"),
        {"tools": "tools", END: END},
    )
    sub.add_edge("tools", "agent")          # ← 子图内的环（ReAct 循环）
    return sub.compile()                    # 不挂 checkpointer，复用父图


# ========================= 主图 =========================

def build_agent(checkpointer=None) -> CompiledStateGraph:
    """构建并编译 Agent 图。checkpointer 为 None 时使用全局 MemorySaver。"""
    wf = StateGraph(state_schema=AgentState)

    # --- 节点 ---
    wf.add_node("classify", classify_node)
    wf.add_node("list_kb", list_node,
                retry_policy=RetryPolicy(max_attempts=2))
    wf.add_node("retrieve", retrieve_node,
                retry_policy=RetryPolicy(max_attempts=3, initial_interval=1.0))
    wf.add_node("grade", grade_node)
    wf.add_node("rewrite", rewrite_query_node)
    wf.add_node("search_web", search_node,
                retry_policy=RetryPolicy(max_attempts=2))
    wf.add_node("generate", generate_node)
    wf.add_node("agent", _build_agent_subgraph())
    wf.add_node("finalize", finalize_node)

    # --- 入口与四车道分流 ---
    wf.set_entry_point("classify")
    wf.add_conditional_edges(
        "classify",
        route_by_lane,
        {
            "list": "list_kb",       # 车道 A：0 次 LLM
            "research": "retrieve",  # 车道 B：主干
            "direct": "generate",    # 车道 C：直答
            "agent": "agent",        # 车道 D：自主子图
        },
    )

    # --- 车道 B：检索 → 评估 →（环）---
    wf.add_edge("retrieve", "grade")
    wf.add_conditional_edges(
        "grade",
        after_grade,
        {"generate": "generate", "rewrite": "rewrite", "search_web": "search_web"},
    )
    wf.add_edge("rewrite", "retrieve")      # ★ 全图唯一的回边：没有它，LangGraph 就是摆设
    wf.add_edge("search_web", "generate")

    # --- 汇合到确定性收尾 ---
    for tail in ("list_kb", "generate", "agent"):
        wf.add_edge(tail, "finalize")
    wf.add_edge("finalize", END)

    app_graph = wf.compile(checkpointer=checkpointer or get_memory_saver())
    logger.info(
        f"Agent 图编译完成：classify→[list|research|direct|agent]→finalize，"
        f"检索回边≤{MAX_RETRIEVE_ROUNDS} 轮，只读工具 {len(READONLY_TOOLS)} 个"
    )
    return app_graph


# ========================= 运行入口 =========================

def _config(thread_id: str) -> dict:
    return {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": RECURSION_LIMIT,
    }


def _initial_payload(question: str) -> dict:
    """每轮都要显式重置的字段。不清空就会把上一轮的 documents/sources 带进来。"""
    return {
        "question": question,
        "query": question,
        "iteration": 0,
        "documents": [],
        "sufficient": False,
        "grade_reason": "",
        "search_results": None,
        "answer": "",
        "sources": [],
        "source_type": "",
    }

def _has_history(agent, config: dict) -> bool:
    """查看检查点是否有chat_history"""
    try:
        snapshot = agent.get_state(config)  #获取最新的检查点
        return bool(snapshot and snapshot.values.get("chat_history"))
    except Exception:
        return False

def _seed_messages(question: str, seed_history: Optional[list]):
    """将用户问题和消息历史拼接一下"""
    from langchain_core.messages import HumanMessage
    from app.agent.nodes import to_messages

    if seed_history:
        return to_messages(seed_history) + [HumanMessage(content=question)]
    return [HumanMessage(content=question)]


def run_agent(
    agent,
    question: str,
    thread_id: str,
    seed_history: Optional[list] = None,
) -> dict:
    """
    跑一轮问答。

    关键修复：seed_history **只在"该 thread 还没有 checkpoint"时注入**。

    chat_history 是带 add_messages reducer 的通道，任何写入都是"追加"。
    旧代码每轮都把 session JSON 的历史当入参传进来，于是
    "checkpoint 里已有的历史" + "JSON 里的同一批历史"被拼在一起 → 重复膨胀。
    现在只有冷启动（或进程重启后）才用它预热。
    """
    from langchain_core.messages import HumanMessage

    config = _config(thread_id)
    payload = _initial_payload(question)

    has_history = _has_history(agent, config)
    #重启项目后打开之前的会话
    if not has_history and seed_history:
        payload["chat_history"] = _seed_messages(question, seed_history)
        logger.info(f"thread={thread_id} 无检查点，用 JSON 历史预热 {len(seed_history)} 条")
    #新建会话或者未重启项目打开之前的会话
    else:
        payload["chat_history"] = [HumanMessage(content=question)]

    final = agent.invoke(payload, config=config)
    return {
        "answer": final.get("answer", ""),
        "sources": final.get("sources", []),
        "source_type": final.get("source_type", ""),
        "chat_history": final.get("chat_history", []),
    }


def run_agent_stream(
    agent,
    question: str,
    thread_id: str = "default",
    seed_history: Optional[list] = None,
):
    """
    流式版：让 UI 一边跑一边显示"正在检索 / 正在改写 / 正在调工具"。

    yield (node_name, update_dict)。UI 用 node_name 区分阶段即可。
    """
    from langchain_core.messages import HumanMessage

    config = _config(thread_id)
    payload = _initial_payload(question)

    if not _has_history(agent, config) and seed_history:
        payload["chat_history"] = _seed_messages(question, seed_history)
    else:
        payload["chat_history"] = [HumanMessage(content=question)]

    for step in agent.stream(payload, config=config, stream_mode="updates"):
        for node_name, update in step.items():
            yield node_name, update
