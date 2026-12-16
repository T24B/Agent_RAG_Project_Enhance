from typing import List, Tuple

from app.config import get_logger
from app.config.settings import TAVILY_API_KEY

logger=get_logger("services.search_service")

def tavily_search(query: str, max_results: int = 3) -> List[dict]:
    """
    底层 Tavily 调用（非工具）。

    未配置 key 时返回空列表而不是抛异常，由上层转成可读文案
    （旧版直接 RuntimeError，会让整条 agent 链路失败）。
    """
    if not TAVILY_API_KEY:
        logger.warning("TAVILY_API_KEY 未配置，跳过联网搜索")
        return []

    from langchain_community.tools.tavily_search import TavilySearchResults

    search = TavilySearchResults(api_key=TAVILY_API_KEY, max_results=max_results)
    return search.invoke(query) or []


def render(results: List[dict]) -> str:
    """统一的搜索结果渲染：每条都带 [来自网络i | 标题 | URL] 标注。"""
    blocks = []
    for i, item in enumerate(results, start=1):
        url = item.get("url", "")
        title = item.get("title", "")
        content = (item.get("content") or "").strip()
        blocks.append(f"[来自网络{i} | {title} | {url}]\n{content}")
    return "\n\n".join(blocks)


def sources_of(results: List[dict]) -> List[dict]:
    """结果 → UI 来源卡片（结构化，不再靠正则反解文本）。"""
    return [
        {
            "index": i,
            "type": "web",
            "url": item.get("url", ""),
            "title": item.get("title", ""),
        }
        for i, item in enumerate(results, start=1)
    ]


def search_and_format(query: str, max_results: int = 3) -> Tuple[str, List[dict]]:
    """
    确定性核心：一次联网返回（给模型的文本, 给 UI 的结构化来源）。

    车道 B 的 search_node 直接调它；工具 search_web 也复用它。
    联网失败不抛异常——兜底能力失败不该炸掉整张图。
    """
    try:
        results = tavily_search(query, max_results)
    except Exception as e:
        logger.error(f"联网搜索失败: {e}")
        return f"(网络搜索失败：{e})", []

    if not results:
        return "(网络搜索未返回结果)", []
    return render(results), sources_of(results)
