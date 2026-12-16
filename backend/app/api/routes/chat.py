"""
对话路由

新增 SSE 流式版：透传 run_agent_stream 的 (node_name, update)，
前端据此显示"正在检索/改写/调用工具"阶段提示（复用原设计意图）。
"""
import json
import time

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.agent.graph import run_agent, run_agent_stream
from app.agent.session_store import load_session, save_session
from app.api.deps import ensure_thread_id, get_agent
from app.api.exceptions import BizException
from app.api.schemas import ChatRequest, ChatResponse
from app.config.logger import get_logger

logger = get_logger("api.routes.chat")
router = APIRouter(tags=["chat"])

def _append_turn(thread_id: str, user_question: str, result: dict) -> None:
    """把本轮问答写回 session JSON"""
    messages = load_session(thread_id)
    messages = list(messages)
    messages.append({"role": "user", "content": user_question})
    messages.append(
        {
            "role": "assistant",
            "content": result.get("answer", ""),
            "sources": result.get("sources", []),
            "source_type": result.get("source_type", "direct"),
        }
    )
    save_session(thread_id, messages)


@router.post("/chat", response_model=ChatResponse, summary="同步问答")
def chat(req: ChatRequest, agent=Depends(get_agent)):
    thread_id = ensure_thread_id(req.thread_id)
    question = req.question
    start = time.time()
    try:
        seed_history = load_session(thread_id)
        result = run_agent(agent, question=question, thread_id=thread_id, seed_history=seed_history)
    except Exception as e:
        elapsed = time.time() - start
        logger.error(f"Agent 调用失败 thread={thread_id} 耗时={elapsed:.2f}s: {type(e).__name__}: {e}")
        raise BizException(502, "Agent 调用失败", detail=f"{type(e).__name__}: {e}") from e

    _append_turn(thread_id, question, result)
    elapsed = time.time() - start
    logger.info(
        f"对话完成 thread={thread_id} 来源={result.get('source_type')} "
        f"来源数={len(result.get('sources') or [])} 耗时={elapsed:.2f}s"
    )
    return ChatResponse(
        answer=result.get("answer", ""),
        sources=result.get("sources", []),
        source_type=result.get("source_type", "direct"),
        thread_id=thread_id,
    )


@router.post("/chat/stream", summary="流式问答（SSE）")
def chat_stream(req: ChatRequest, agent=Depends(get_agent)):
    thread_id = ensure_thread_id(req.thread_id)
    question = req.question
    seed_history = load_session(thread_id)

    def event_stream():
        final_answer = ""
        final_sources: list = []
        final_source_type = "direct"
        try:
            for node_name, update in run_agent_stream(
                agent, question=question, thread_id=thread_id, seed_history=seed_history
            ):
                # 从各节点增量里摘最终答案/来源（finalize 产出时最完整）
                if isinstance(update, dict):
                    if update.get("answer"):
                        final_answer = str(update["answer"])
                    if update.get("sources"):
                        final_sources = list(update["sources"])
                    if update.get("source_type"):
                        final_source_type = str(update["source_type"])
                payload = {"type": "node", "node": node_name}
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

            # stream 结束后用 session 历史兜底：若未拿到答案，给出明确提示而非空白
            if not final_answer:
                final_answer = "（本次没有生成有效回答）"
            # finalize 的答案可能只出现在最后一条 AIMessage，stream updates 里
            # 已包含 finalize 的 answer 字段；若仍为空则保持提示文案。
            _append_turn(
                thread_id,
                question,
                {"answer": final_answer, "sources": final_sources, "source_type": final_source_type},
            )
            done = {
                "type": "done",
                "data": {
                    "answer": final_answer,
                    "sources": final_sources,
                    "source_type": final_source_type,
                    "thread_id": thread_id,
                },
            }
            yield f"data: {json.dumps(done, ensure_ascii=False)}\n\n"
        except Exception as e:
            logger.error(f"流式对话失败 thread={thread_id}: {type(e).__name__}: {e}")
            err = {"type": "error", "data": {"message": f"{type(e).__name__}: {e}"}}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            # 关闭 nginx 等反向代理的响应缓冲，保证节点进度实时推送
            "X-Accel-Buffering": "no",
        },
    )
