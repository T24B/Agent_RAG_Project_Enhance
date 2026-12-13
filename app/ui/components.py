"""
公共 UI 组件模块

职责：提供可复用的 Streamlit UI 组件。

组件：
    - render_source_card：渲染来源引用卡片（支持知识库/网络两种来源）
    - render_config_panel：渲染配置面板（会话管理、模型信息、退出系统）
    - render_agent_status：渲染 Agent 工作流状态提示
"""
import os
import streamlit
import time

from app.agent.session_store import save_session
from app.config.logger import get_logger
from app.config.settings import EMBEDDING_OPTIONS, RERANK_OPTIONS, set_model_config
from app.ui.session_manager import render_session_list

logger = get_logger("ui.components")

def on_change():
    set_model_config(
        llm_model=streamlit.session_state["llm_model"],
        llm_provider=streamlit.session_state["llm_provider"],
        embed_model=streamlit.session_state["embed_model"],
        embed_provider=streamlit.session_state["embed_provider"]
    )

def render_source_card(sources:list,source_type:str="knowledge_base"):
    """
    渲染来源引用卡片

    Args:
        sources: 来源列表，每个元素是 dict，包含 source、index、type 等字段
        source_type: 来源类型，"knowledge_base" 或 "web"

    Note:
        [
           {
               "source":"百度文科",
               "url":"https://streamlit.io/",
               "index":1,
               "type":"web"
           },
           {
               "source": "活着",
               "index": 2,
               "type": "knowledge_base",
               "rerank_score":10
           }
        ]
    """
    if not sources:
        return

    # 根据来源类型source_type选择图标和标题
    if source_type == "web":
        icon="🌐"
        title="网络来源"
    elif source_type=="knowledge_base":
        icon = "📄"
        title = "知识库来源"
    else:
        icon="🌐📄"
        title="混合来源"

    # 去重：按 source/url 去重，避免重复渲染相同来源卡片
    seen = set()
    unique_sources = []
    for src in sources:
        key = src.get("source") or src.get("url") or src.get("index")
        if key in seen:
            continue
        seen.add(key)
        unique_sources.append(src)
    # 重新编号
    for i, src in enumerate(unique_sources, start=1):
        src["index"] = i

    with streamlit.expander(f"{icon}引用来源({title})",expanded=False):
        for src in unique_sources:
            idx=src.get("index","?")
            if src.get("type")=="web":
                url=src.get("url","")
                if url:
                    streamlit.markdown(f"{idx}.🔗[{url}]({url})")
                else:
                    streamlit.markdown(f"{idx}.🌐 网络搜索结果")
            else:
                source_name=src.get("source","未知文档")
                line=f"{idx}.📄 `{source_name}`"
                if "rerank_score" in src:
                    line+=f"  (rerank:{src['rerank_score']:.4f})"
                streamlit.markdown(line)

def render_session_panel():
    if streamlit.button("🔄 新建会话", width="stretch", help="清空当前对话历史，开始新会话"):
        try:
            old_thread_id = streamlit.session_state["thread_id"]
            old_messages = streamlit.session_state["messages"]
            if old_thread_id and old_messages:
                save_session(old_thread_id, old_messages)
        except Exception:
            pass
        new_thread_id = f"session_{int(time.time())}"
        streamlit.session_state.thread_id = new_thread_id
        streamlit.session_state.messages = []
        logger.info(f"用户开启新会话：{new_thread_id}")
        streamlit.session_state.flash_msg = f"已开启新会话{new_thread_id}"
        streamlit.rerun()

    render_session_list()

    if streamlit.button("🚪 退出系统", width="stretch", help="结束应用进程并释放端口"):
        streamlit.session_state["_confirm_exit"] = True

    if streamlit.session_state.get("_confirm_exit", False):
        with streamlit.popover("⚠️ 确认退出?"):
            streamlit.warning("所有对话历史将丢失！确定退出吗？")
            col1, col2 = streamlit.columns(2)
            with col1:
                if streamlit.button("确认退出", type="primary", width="stretch"):
                    logger.info("用户点击退出系统，正在结束进程...")
                    streamlit.success("正在退出系统，请稍后...")
                    os._exit(0)
            with col2:
                if streamlit.button("取消", width="stretch"):
                    streamlit.session_state["_confirm_exit"] = False
                    streamlit.rerun()

def render_config_panel():
    """
    渲染配置面板（侧边栏底部）

    展示当前模型配置与会话管理操作：
        - 当前 LLM 模型
        - Embedding 模型
        - 评估模式
        - 新建会话按钮（清空对话历史）
        - 退出系统按钮（强制结束整个进程，BUG-004-5）
    """
    from app.config.settings import MODEL_OPTIONS
    if "flash_msg" in streamlit.session_state:
        streamlit.toast(streamlit.session_state["flash_msg"],icon="✅",duration=2)
        del streamlit.session_state["flash_msg"]
    streamlit.subheader("⚙️ 当前配置")
    streamlit.caption("LLM提供商只管理LLM模型，Embed和Rerank模型可单独配置")
    try:
        col1,col2=streamlit.columns(2)
        with col1:
            providers = list(MODEL_OPTIONS.keys())
            cur_provider = streamlit.session_state["llm_provider"]
            if cur_provider not in providers:
                cur_provider = providers[0] if providers else cur_provider
            llm_provider = streamlit.selectbox(
                "LLM 提供商",
                options=providers,
                index=providers.index(cur_provider) if cur_provider in providers else 0,
                key="llm_provider",
                on_change=on_change
            )

            embed_providers = list(EMBEDDING_OPTIONS.keys())
            embed_provider = streamlit.session_state["embed_provider"]
            if embed_provider not in embed_providers:
                embed_provider = embed_providers[0] if embed_providers else None
            embed_provider = streamlit.selectbox(
                "Embed提供商",
                options=embed_providers,
                index=embed_providers.index(embed_provider) if embed_provider in embed_providers else 0,
                key="embed_provider",
                on_change=on_change
            )

            rerank_providers = list(RERANK_OPTIONS.keys())
            rerank_provider = streamlit.session_state["rerank_provider"]
            if rerank_provider not in rerank_providers:
                rerank_provider = rerank_providers[0] if rerank_providers else None
            rerank_provider = streamlit.selectbox(
                "Rerank提供商",
                options=rerank_providers,
                index=rerank_providers.index(rerank_provider) if rerank_provider in rerank_providers else 0,
                key="rerank_provider",
                on_change=on_change
            )

        with col2:
            model_opts=MODEL_OPTIONS.get(llm_provider,[])
            cur_model=streamlit.session_state["llm_model"]
            if cur_model not in model_opts and model_opts:
                cur_model=model_opts[0]
            streamlit.selectbox(
                "LLM模型",
                options=model_opts,
                index=model_opts.index(cur_model) if cur_model in model_opts else 0,
                key="llm_model",
                on_change=on_change
            )

            embed_opts=EMBEDDING_OPTIONS.get(embed_provider,[]) if embed_provider else []
            cur_embed=streamlit.session_state["embed_model"]
            if cur_embed not in embed_opts and embed_opts:
                cur_embed=embed_opts[0]
            streamlit.selectbox(
                "Embedding模型",
                options=embed_opts,
                index=embed_opts.index(cur_embed) if cur_embed in embed_opts else 0,
                key="embed_model",
                on_change=on_change
            )

            rerank_opts = RERANK_OPTIONS.get(rerank_provider, []) if rerank_provider else []
            cur_rerank = streamlit.session_state["rerank_model"]
            if cur_rerank not in rerank_opts and rerank_opts:
                cur_rerank = rerank_opts[0]
            streamlit.selectbox(
                "Rerank 模型",
                options=rerank_opts if rerank_opts else [cur_rerank],
                index=(rerank_opts.index(cur_rerank) if cur_rerank in rerank_opts else 0),
                key="rerank_model",
                on_change=on_change
            )

    except Exception as e:
        streamlit.warning(f"配置读取失败: {e}")
        logger.error(f"配置读取失败: {e}")

def render_agent_status(status:str=""):
    """
    渲染 Agent 工作流状态提示（在 chat 界面顶部展示当前节点）

    Args:
        status: 状态文本，如 "正在检索知识库..."、"触发网络搜索兜底..."
    """
    if status:
        streamlit.info(f"🔄 {status}")
    #TODO