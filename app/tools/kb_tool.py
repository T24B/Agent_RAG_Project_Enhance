"""
知识库检索工具模块

"""
from langchain_core.tools import tool
from app.config.settings import DEFAULT_TOP_K
from app.services.kb_catalog import format_text, KbSource, get_kb_source_names
from app.services.kb_service import retrieve_with_strategy

@tool
def list_knowledge_base_files()->str:
    """关于知识库的文件相关信息"""
    return format_text()

@tool
def list_stats()->list[KbSource]:
    """知识库文件的信息列表"""
    return get_kb_source_names()

@tool
def search_knowledge_base_with_strategy(query: str, strategy: str = "hybrid") -> str:
    """
    检索个人知识库，支持指定检索策略。

    Args:
        query: 检索查询语句
        strategy: 检索策略，可选值：
            - "vector": 纯向量检索（语义匹配）
            - "hybrid": 混合检索（向量 + BM25，默认）
            - "rerank": 向量检索 + 重排序
            - "full": 混合检索 + 重排序

    Returns:
        str: 检索到的文档内容（拼接后的文本）；若未检索到，返回 "(知识库无相关内容)"
    """
    documents = retrieve_with_strategy(
        question=query,
        strategy=strategy,
        top_k=DEFAULT_TOP_K,
        collection_name="knowledge_base",
    )

    if not documents:
        return "(知识库无相关内容)"

    formatted = []
    for i, doc in enumerate(documents, start=1):
        source = doc.metadata.get("source", "未知来源")
        rerank_score = doc.metadata.get("rerank_score")
        tag = f"[来源{i}: {source}"
        if rerank_score is not None:
            tag += f", rerank={rerank_score:.4f}"
        tag += "]"
        formatted.append(f"{tag}\n{doc.page_content}")

    return "\n\n".join(formatted)