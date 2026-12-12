"""
网络搜索工具模块
对外提供search_web_text(query:str)->str   传入问题，返回搜索出来的结果(str)
"""
from typing import List
from langchain_core.tools import tool
from app.config.settings import TAVILY_API_KEY

def _tavily_search(query:str,max_results:int=3)->List[dict]:
    """
    底层 Tavily 搜索函数（非 @tool，供节点直接调用）

    Args:
        query: 搜索查询语句
        max_results: 返回的最大结果数，默认 3

    Returns:
        List[dict]: 搜索结果列表，每个 dict 包含 'title'、'url'、'content' 、'score' 字段

    Raises:
        RuntimeError: 当 TAVILY_API_KEY 未配置或搜索失败时抛出
    """
    if not TAVILY_API_KEY:
        raise RuntimeError("TAVILY_API_KEY 未配置，无法调用网络搜索，请检查.env文件")
    from langchain_community.tools.tavily_search import TavilySearchResults
    search=TavilySearchResults(api_key=TAVILY_API_KEY,max_results=max_results)
    results=search.invoke(query)
    return results

def format_search_results(query:str,max_results:int=3)->str:
    """
    执行网络搜索并格式化结果（标注"来自网络"）

    Args:
        query: 搜索查询语句
        max_results: 返回的最大结果数

    Returns:
        str: 格式化后的搜索结果文本，每条结果标注 [来自网络] + 来源 URL
    """
    results=_tavily_search(query,max_results)
    if not results:
        return "(网络搜索未返回结果)"
    formatted=[]
    for i,item in enumerate(results,start=1):
        url=item.get("url","")
        content=item.get("content","").strip()
        title=item.get("title","")

        tag=f"[来自网络{i}"
        if title:
            tag+=f" | {title}"
        if url:
            tag+=f" | {url}"
        tag+="]"
        formatted.append(f"{tag}\n{content}")
    return "\n\n".join(formatted)

#-------------------对外提供的工具----------------
@tool
def search_web_text(query:str)->str:
    """
    search_node里使用

    在网络搜索信息，作为知识库的兜底方案。
    当知识库中没有相关内容，或用户询问最新信息、时事新闻时，调用此工具。
    返回结果会标注"[来自网络]"，便于区分知识库内容和网络内容。

    Args:
        query: 搜索查询语句

    Returns:
        str: 搜索到的网络内容（每条结果标注 [来自网络] + 来源 URL）
    """
    return format_search_results(query,max_results=3)
