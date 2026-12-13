"""
网络搜索工具模块：给模型用的兜底能力，返回值必须自带来源 URL。

两种用法各归其位：
  - 车道 B（确定性）的 search_node 直接调 search_and_format()，不碰工具对象
  - 车道 D（自主）由模型通过 bind_tools + ToolNode 调 search_web 工具
"""
from langchain_core.tools import tool
from app.config.logger import get_logger
from app.services import search_and_format

logger = get_logger("tools.search_tool")


# ========================= 对外工具（车道 D 用） =========================

@tool(response_format="content_and_artifact")
def search_web(query: str, max_results: int = 3):
    """联网搜索实时信息（新闻、天气、股价、赛事、当前事件等），返回带 [来自网络] 标注与 URL 的结果。

    何时用：知识库无法回答，或问题明显需要最新外部信息。
    何时不用：用户自己资料里的内容（用 search_kb）、纯常识或算术（直接回答）。
    """
    try:
        max_results = max(1, min(int(max_results or 3), 10))
    except (TypeError, ValueError):
        max_results = 3

    return search_and_format(query, max_results)
