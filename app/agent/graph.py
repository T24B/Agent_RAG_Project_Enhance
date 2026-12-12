from typing import Optional

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.state import CompiledStateGraph

from app.agent.state import AgentState
from app.agent.nodes import (
    judge_node,
    retrieve_node,
    grade_node,
    generate_node,
    search_node,
)
from app.config.logger import get_logger

logger = get_logger("agent.graph")

_GLOBAL_MEMORY_SAVER:Optional[MemorySaver] = None

def get_memory_saver() -> MemorySaver:
     """
     返回全局 MemorySaver 实例（单例模式）

     Returns:
         MemorySaver: LangGraph 内存级记忆存储器
     """
     global _GLOBAL_MEMORY_SAVER
     if _GLOBAL_MEMORY_SAVER is None:
         _GLOBAL_MEMORY_SAVER = MemorySaver()
     return _GLOBAL_MEMORY_SAVER

def decide_to_search(state:AgentState)->str:
    """
    条件判断函数：根据 need_search 决定下一步走搜索节点还是生成节点

    Args:
        state: 当前 Agent 状态

    Returns:
        str: "search"（调用网络搜索兜底）或 "generate"（直接生成回答）
    """
    if state.get("need_search",False):
        return "search"
    else:
        return "generate"

def decide_to_retrieve_or_search(state:AgentState)->str:
    route = state.get("route", "retrieve")
    if route == "direct":
        return "direct"
    if route == "search":
        return "search"
    return "retrieve"

def build_agent(checkpointer=None)->CompiledStateGraph:
    """
    构建 Agent 状态图并编译

    Args:
        checkpointer: LangGraph 检查点存储器，用于多轮记忆。
                      若为 None，则使用全局 MemorySaver。

    Returns:
        CompiledGraph: 编译后的可执行 Agent 图
    """
    workflow=StateGraph(state_schema=AgentState)

    workflow.add_node("judge",judge_node)
    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("grade", grade_node)
    workflow.add_node("generate", generate_node)
    workflow.add_node("search", search_node)

    workflow.set_entry_point("judge")
    workflow.add_conditional_edges(
        "judge",
        decide_to_retrieve_or_search,
        {
            "retrieve":"retrieve",
            "search":"search",
            "direct":"generate"
        })
    workflow.add_edge("retrieve","grade")
    workflow.add_conditional_edges(
        "grade",
        decide_to_search,
        {
            "search":"search",
            "generate":"generate"
        }
    )
    workflow.add_edge("search","generate")
    workflow.add_edge("generate",END)

    if checkpointer is None:
        checkpointer = get_memory_saver()

    app_graph=workflow.compile(checkpointer=checkpointer)
    logger.info("Agent 状态图构建并编译完成（5 节点: judge/retrieve/grade/search/generate）")
    return app_graph

def run_agent(
        agent,
        question:str,
        thread_id:str="default",
        chat_history:Optional[list]=None
)->dict:
    """
    运行 Agent 处理用户提问

    Args:
        agent: 编译后的 Agent 图（由 build_agent 返回）
        question: 用户提问
        thread_id: 会话线程 ID（相同 thread_id 共享对话上下文，实现多轮追问）
        chat_history: 初始对话历史（可选，用于预热上下文）

    Returns:
        dict: Agent 最终状态，包含 answer、sources、source_type、chat_history 等字段

    使用示例：
        agent = build_agent()
        # 第一轮
        result1 = run_agent(agent, "LangChain 是什么？", thread_id="user_001")
        # 第二轮追问（自动继承第一轮上下文）
        result2 = run_agent(agent, "它的作者是谁？", thread_id="user_001")
    """
    initial_state = {
        "question": question,
        "documents": [],
        "answer": "",
        "sources": [],
        "need_search": False,
        "chat_history": chat_history or [],
        "search_results": None,
        "source_type": "",
        "retrieved_context": "",
        "iteration": 0,
        "route":""
    }

    config={
        "configurable":{
            "thread_id":thread_id
        }
    }

    final_state=agent.invoke(initial_state,config=config)

    return final_state

def reset_memory(thread_id:str="default"):
    """
    重置指定会话的记忆（清空对话历史）

    Args:
        thread_id: 会话线程 ID

    Note:
        由于 MemorySaver 的 API 限制，此函数目前仅作为占位符。
        实际重置可通过更换 thread_id 实现（开启新会话）。
    """
    # MemorySaver 没有直接的清空 API，通过更换 thread_id 开启新会话即可
    # 如需真正清空，可使用 agent.checkpointer.reset(thread_id) 或类似方法
    pass
