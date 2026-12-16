"""
依赖注入：Agent 图单例、线程 ID 生成、统一错误映射。

- Agent 图进程内只编译一次（等价原 Streamlit @st.cache_resource），
  通过 lifespan 挂到 app.state，路由用 Depends(...) 取。
"""
import re
import time
import uuid
from typing import Optional

from fastapi import Request

from app.api.exceptions import BizException
from app.config.logger import get_logger

logger = get_logger("api.deps")

# 会话 ID 只允许安全字符，避免写成 session_store 的文件路径时路径穿越
_THREAD_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def get_agent(request: Request):
    """取已编译的 Agent 图（lifespan 初始化时放入 app.state）。"""
    agent = getattr(request.app.state, "agent", None)
    if agent is None:
        raise BizException(503, "Agent 尚未就绪，请检查后端启动日志与模型配置")
    return agent


def new_thread_id() -> str:
    """生成新会话 ID：时间戳 + 短随机后缀，避免同秒新建冲突。"""
    return f"session_{int(time.time())}_{uuid.uuid4().hex[:6]}"


def validate_thread_id(thread_id: str) -> str:
    """校验外部传入的会话 ID；非法值在入口拒绝。"""
    tid = (thread_id or "").strip()
    if not _THREAD_ID_RE.match(tid):
        raise BizException(400, "非法的会话 ID", detail="thread_id 仅允许字母、数字、下划线和连字符（1-128 位）")
    return tid


def ensure_thread_id(thread_id: Optional[str]) -> str:
    """有合法 thread_id 则沿用，否则生成新 ID；传入非法值直接 400。"""
    if thread_id and thread_id.strip():
        return validate_thread_id(thread_id)
    return new_thread_id()


def biz_error(status_code: int, message: str, detail: str | None = None):
    """构造统一业务异常（由 main.py 的异常处理器渲染为错误信封）。"""
    return BizException(status_code=status_code, message=message, detail=detail)
