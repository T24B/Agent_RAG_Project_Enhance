from typing import Annotated, List, Optional, TypedDict

from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """
    Agent 状态定义

    在 LangGraph 状态图的各节点之间传递。每个节点只返回自己要改的键，
    其余由 LangGraph 合并——节点因此都是纯函数，可单独单测。

    Attributes:
        question:      用户本轮提问（全程不变）
        lane:          车道：list / research / direct / agent（classify 产出）
        query:         当前检索用的查询，rewrite 节点会改写它，构成回环
        documents:     本轮检索到的知识库片段
        iteration:     已尝试检索轮数，回边的刹车片（必须由 retrieve 累加、
                       after_grade 读取，否则回边会无限循环）
        sufficient:    grade 的判定结果
        grade_reason:  判官理由（写日志/排查用）
        search_results: 联网兜底文本
        answer:        最终答案（由 finalize 定稿）
        sources:       引用来源（UI 卡片用，由 finalize 去重编号）
        source_type:   knowledge_base / web / mixed / direct
        chat_history:  唯一历史通道，ToolMessage 也走这里（add_messages 累积）

    已删除：need_search / route / list_result / retrieved_context / context 等
    "手写工作流"时期的中间字段，避免状态里堆积没人读的垃圾。
    """

    question: str
    lane: str
    query: str
    documents: List[Document]
    iteration: int
    sufficient: bool
    grade_reason: str
    search_results: Optional[str]
    answer: str
    sources: List[dict]
    source_type: str
    chat_history: Annotated[List[BaseMessage], add_messages]
