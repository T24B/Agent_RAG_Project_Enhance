"""通用工具：补齐模型最容易犯错的"时间感"。"""
from datetime import datetime

from langchain_core.tools import tool

_WEEKDAY = "一二三四五六日"

@tool
def get_current_datetime() -> str:
    """获取当前的真实日期、时间与星期。

    当问题包含"今天 / 现在 / 最近 / 本周 / 今年 / 截止目前"等相对时间表述时，
    先调用本工具拿到真实日期，再判断该查知识库还是联网搜索。
    """
    now = datetime.now()
    return f"当前时间：{now:%Y-%m-%d %H:%M:%S}（星期{_WEEKDAY[now.weekday()]}）"
