"""
会话路由（企业化新增）。

忠实映射原 Streamlit 会话面板（app/ui/session_manager.py + components）：
- 列表：list_sessions()
- 详情：load_session(thread_id)
- 新建：仅生成 thread_id（消息落盘发生在首轮对话后，与原 UI 一致）
- 删除：delete_session(thread_id)
"""
from fastapi import APIRouter

from app.agent.session_store import delete_session, list_sessions, load_session
from app.api.deps import new_thread_id, validate_thread_id
from app.api.exceptions import BizException
from app.api.schemas import SessionDetail, SessionSummary
from app.config.logger import get_logger

logger = get_logger("api.routes.sessions")
router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionSummary], summary="会话列表")
def list_all_sessions():
    return list_sessions()


@router.post("", response_model=dict, summary="新建会话（返回 thread_id）")
def create_session():
    return {"thread_id": new_thread_id()}


@router.get("/{thread_id}", response_model=SessionDetail, summary="会话详情")
def get_session(thread_id: str):
    safe_id = validate_thread_id(thread_id)
    messages = load_session(safe_id)
    if not messages:
        raise BizException(404, "会话不存在", detail=f"thread_id={safe_id}")
    return SessionDetail(thread_id=safe_id, messages=messages)


@router.delete("/{thread_id}", summary="删除会话")
def remove_session(thread_id: str):
    safe_id = validate_thread_id(thread_id)
    delete_session(safe_id)
    logger.info(f"删除会话 thread={safe_id}")
    return {"thread_id": safe_id, "deleted": True}
