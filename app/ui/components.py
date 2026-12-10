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
from app.ui.session_manager import render_session_list

logger = get_logger("ui.components")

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
    else:
        icon = "📄"
        title = "知识库来源"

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
            if src.get("type")=="web" or source_type=="web":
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
    if "flash_msg" in streamlit.session_state:
        streamlit.toast(streamlit.session_state["flash_msg"],icon="✅",duration=2)
        del streamlit.session_state["flash_msg"]

    streamlit.divider()
    streamlit.subheader("⚙️ 当前配置")
    try:
        from app.config.settings import DASHSCOPE_MODEL,DASHSCOPE_EMBED_MODEL,DASHSCOPE_RERANK_MODEL
        from app.agent.nodes import GRADE_MODE
        streamlit.markdown(f"**LLM 模型：** `{DASHSCOPE_MODEL}`")
        streamlit.markdown(f"**Embedding：** `{DASHSCOPE_EMBED_MODEL}`")
        streamlit.markdown(f"**Rerank：** `{DASHSCOPE_RERANK_MODEL}`")
        streamlit.markdown(f"**评估模式：** `{GRADE_MODE}`")
    except Exception as e:
        streamlit.warning(f"配置读取失败: {e}")
        logger.error(f"配置读取失败: {e}")

    streamlit.divider()
    if streamlit.button("🔄 新建会话",width="stretch",help="清空当前对话历史，开始新会话"):
        try:
            old_thread_id=streamlit.session_state["thread_id"]
            old_messages=streamlit.session_state["messages"]
            if old_thread_id and old_messages:
                save_session(old_thread_id,old_messages)
        except Exception as e:
            pass
        new_thread_id=f"session_{int(time.time())}"
        streamlit.session_state.thread_id=new_thread_id
        streamlit.session_state.messages=[]
        logger.info(f"用户开启新会话：{new_thread_id}")
        streamlit.session_state.flash_msg=f"已开启新会话{new_thread_id}"
        streamlit.rerun()

    render_session_list()

    if streamlit.button("🚪 退出系统",width="stretch",help="结束应用进程并释放端口"):
        streamlit.session_state["_confirm_exit"]=True

    if streamlit.session_state.get("_confirm_exit",False):
        with streamlit.popover("⚠️ 确认退出?"):
            streamlit.warning("所有对话历史将丢失！确定退出吗？")
            col1,col2=streamlit.columns(2)
            with col1:
                if streamlit.button("确认退出",type="primary",width="stretch"):
                    logger.info("用户点击退出系统，正在结束进程...")
                    streamlit.success("正在退出系统，请稍后...")
                    os._exit(0)
            with col2:
                if streamlit.button("取消",width="stretch"):
                    streamlit.session_state["_confirm_exit"]=False
                    streamlit.rerun()


def render_agent_status(status:str=""):
    """
    渲染 Agent 工作流状态提示（在 chat 界面顶部展示当前节点）

    Args:
        status: 状态文本，如 "正在检索知识库..."、"触发网络搜索兜底..."
    """
    if status:
        streamlit.info(f"🔄 {status}")
    #TODO