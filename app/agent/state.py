from typing import List,Optional,Annotated,TypedDict

from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
"""
Document{
    "page_content":"",
    "metadata":{
    
    }
}
"""


class AgentState(TypedDict):
    """
    Agent 状态定义

    在 LangGraph 状态图的各节点之间传递的数据结构。

    Attributes:
        question: 用户当前提问
        documents: 检索到的相关文档片段（来自知识库）
        answer: LLM 生成的回答
        sources: 引用来源列表（文件名、URL、页码等元数据）
        need_search: 是否需要调用搜索工具兜底（由 grade_node 判断）
        chat_history: 对话历史（用 add_messages reducer 累积，跨轮保留）
        search_results: 搜索工具返回的结果（兜底时使用，标注"来自网络"）
        source_type: 当前回答的来源类型（"knowledge_base" 或 "web"）
        retrieved_context: 最终用于生成回答的上下文文本（知识库或网络内容）
        iteration: 当前迭代次数（防止搜索节点循环）
    """
    question:str
    documents:List[Document]
    answer:str
    sources:List[dict]
    need_search:bool
    chat_history:Annotated[List[BaseMessage],add_messages]
    search_results:Optional[str]
    source_type:str
    retrieved_context:str
    iteration:int
    route:str
    list_result:Optional[str]
    grade_reason:str