"""
聊天对话界面模块

职责：渲染 Streamlit 聊天界面，处理用户输入和 Agent 响应。

核心组件：
    - st.chat_message：渲染消息气泡
    - st.session_state：管理对话历史（messages 列表，存 [{role, content, sources, source_type}]）
    - st.chat_input：用户输入框
    - @st.cache_resource：缓存 Agent 实例，避免每次 rerun 重建

多轮记忆机制：
    - LangGraph MemorySaver + thread_id：跨轮次自动累积对话历史
    - st.session_state.messages：用于在 UI 上回显历史消息
    - 新建会话：通过更换 thread_id + 清空 messages 实现
"""
import time
import streamlit
from app.agent import run_agent
from app.agent.session_store import save_session, load_session
from app.config import get_logger
from app.config.settings import MODEL_OPTIONS, EMBEDDING_OPTIONS, RERANK_OPTIONS, get_llm, get_embedding, \
    set_model_config
from app.ui.components import render_config_panel, render_source_card, render_session_panel
from app.ui.kb_manager import render_kb_manager

logger=get_logger("ui.chat_interface")

def _init_session_state():
    """初始化 session_state 中的会话相关字段"""
    if "messages" not in streamlit.session_state:
        streamlit.session_state["messages"] = []
    if "thread_id" not in streamlit.session_state:
        streamlit.session_state["thread_id"] = f"session_{int(time.time())}"
    if "llm_provider" not in streamlit.session_state:
        streamlit.session_state["llm_provider"] = next(iter(MODEL_OPTIONS), "dashscope")
    if "llm_model" not in streamlit.session_state:
        _p = streamlit.session_state["llm_provider"]
        _opts = MODEL_OPTIONS.get(_p, [])
        streamlit.session_state["llm_model"] = _opts[0] if _opts else ""
    if "embed_provider" not in streamlit.session_state:
        streamlit.session_state["embed_provider"] = next(iter(EMBEDDING_OPTIONS), None)
    if "embed_model" not in streamlit.session_state:
        _ep = streamlit.session_state["embed_provider"]
        _eo = EMBEDDING_OPTIONS.get(_ep, []) if _ep else []
        streamlit.session_state["embed_model"] = _eo[0] if _eo else ""
    if "rerank_provider" not in streamlit.session_state:
        streamlit.session_state["rerank_provider"] = next(iter(RERANK_OPTIONS), None)
    if "rerank_model" not in streamlit.session_state:
        _rp = streamlit.session_state["rerank_provider"]
        _ro = RERANK_OPTIONS.get(_rp, []) if _rp else []
        streamlit.session_state["rerank_model"] = _ro[0] if _ro else ""
    set_model_config(llm_model=streamlit.session_state["llm_model"],llm_provider=streamlit.session_state["llm_provider"],embed_model=streamlit.session_state["embed_model"],embed_provider=streamlit.session_state["embed_provider"])

@streamlit.cache_resource(show_spinner="🔄 正在初始化 Agent...")
def _get_agent():
    """
    获取缓存的 Agent 实例（全局单例）

    使用 @st.cache_resource 装饰器，确保 Agent 只构建一次，
    避免每次 Streamlit rerun 都重新编译 LangGraph 状态图。

    Returns:
        CompiledGraph: 编译后的 Agent 图
    """
    from app.agent.graph import build_agent
    return build_agent()

def render_chat():
    _init_session_state()
    streamlit.set_page_config(
        layout="wide",
        initial_sidebar_state=400
    )
    streamlit.title("📚 个人知识库问答 Agent")
    streamlit.caption(f"🆔 当前会话:`{streamlit.session_state.thread_id}`| 支持多轮追问，知识库无法回答时自动网络搜索")

    with streamlit.sidebar:
        # 用 Tabs 切换
        gear_icon = "\u2699\ufe0f"
        tab1, tab2,tab3 = streamlit.tabs(["💬 会话管理", "📁 知识库管理",f"{gear_icon} 设置"])

        with tab1:
            render_session_panel()  # 会话管理（模型配置、新建会话、退出）

        with tab2:
            render_kb_manager()  # 知识库管理（不含 with st.sidebar）

        with tab3:
            render_config_panel()

    for message in streamlit.session_state["messages"]:
        with streamlit.chat_message(message["role"]):
            streamlit.markdown(message["content"])
            if message.get("sources"):
                source_type=message.get("source_type","knowledge_base")
                render_source_card(message["sources"],source_type)
            if message["role"]=="assistant":
                source_type=message.get("source_type","")
                if source_type == "web":
                    streamlit.caption("🌐 本回答来自网络搜索")
                elif source_type == "knowledge_base":
                    streamlit.caption("📄 本回答来自知识库")

    if prompt:=streamlit.chat_input("请输入你的问题..."):
        with streamlit.chat_message("user"):
            streamlit.markdown(prompt)
        streamlit.session_state.messages.append({"role":"user","content":prompt})

        logger.info(f"用户提问（thread={streamlit.session_state.thread_id}）:{prompt[:100]}")

        with streamlit.chat_message("assistant"):
            with streamlit.spinner("🤔 思考中..."):
                start_time=time.time()
                try:
                    agent=_get_agent()
                    seed_history=load_session(streamlit.session_state["thread_id"])
                    result=run_agent(
                        agent,
                        question=prompt,
                        thread_id=streamlit.session_state.thread_id,
                        seed_history=seed_history,
                    )

                    answer=result.get("answer","(Agent未返回答案)")
                    sources=result.get("sources",[])
                    source_type=result.get("source_type","knowledge_base")

                    elapsed=time.time()-start_time
                    logger.info(f"Agent响应完成（来源：{source_type}）,耗时：{elapsed:.2f}s,来源数：{len(sources)}")

                    streamlit.markdown(answer)

                    if sources:
                        render_source_card(sources,source_type)

                    if source_type=="web":
                        streamlit.caption("🌐 本回答来自网络搜索")
                    elif source_type == "knowledge_base":
                        streamlit.caption("📄 本回答来自知识库")
                    elif source_type=="direct":
                        streamlit.caption("来自AI直接回答")
                    else:
                        streamlit.caption("🌐 本回答来自知识库与网络搜索 📄 ")

                    streamlit.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "sources": sources,
                        "source_type": source_type,
                    })
                except Exception as e:
                    elapsed = time.time() - start_time
                    error_msg = f"❌ Agent 调用失败：{type(e).__name__}: {e}"
                    logger.error(
                        f"Agent 调用失败 (耗时: {elapsed:.2f}s): "
                        f"{type(e).__name__}: {e}"
                    )
                    streamlit.error(error_msg)
                    # 同时将错误信息保存到历史，便于后续排查
                    streamlit.session_state.messages.append({
                        "role": "assistant",
                        "content": error_msg,
                        "sources": [],
                        "source_type": "error",
                    })
        try:
            save_session(streamlit.session_state["thread_id"], streamlit.session_state["messages"])
        except Exception as e:
            logger.warning(f"会话保存失败：{e}")