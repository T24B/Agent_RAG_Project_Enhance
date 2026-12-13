"""
Agent 工具注册表。

准入四条：
  1. 入参只用标量（str / int / bool）——模型才填得出来
  2. 只读，或至少幂等可逆
  3. 问答 / 检索语义，不是"管理"语义
  4. 出错转字符串返回，绝不中断整张图

据此，**删除文档 / 重建索引 / 删除会话 / 导入文件 一律不进图**，留在 UI 层由人操作。

绑定方式（唯一入口，避免两处漂移）：
    ToolNode(READONLY_TOOLS, messages_key="chat_history", handle_tool_errors=True)
"""
from app.tools.kb_tool import (
    find_in_kb,
    list_kb_files,
    list_kb_outline,
    search_kb,
)
from app.tools.search_tool import search_web
from app.tools.util_tool import get_current_datetime

# 进图的工具：全部只读
READONLY_TOOLS = [
    list_kb_files,         # 库里有啥,文件名和片段数
    search_kb,             # 语义检索，检索到的文档
    find_in_kb,            # 字面精确查找
    list_kb_outline,       # 看目录 / 开头
    search_web,            # 联网兜底
    get_current_datetime,  # 真实时间
]

# 写入类工具默认不绑（增殖型操作也要谨慎：会吃 embedding 额度）
WRITE_TOOLS: list = []

ALL_TOOLS = READONLY_TOOLS + WRITE_TOOLS

__all__ = [
    "READONLY_TOOLS",
    "WRITE_TOOLS",
    "ALL_TOOLS",
    "list_kb_files",
    "search_kb",
    "find_in_kb",
    "list_kb_outline",
    "search_web",
    "get_current_datetime",
]
