import time

import streamlit

from app.agent.session_store import list_sessions, load_session, delete_session


def render_session_list():
    streamlit.subheader("🗂️ 历史会话")
    sessions=list_sessions()
    if not sessions:
        streamlit.caption("暂无已保存会话")
        return
    for session in sessions:
        col1,col2=streamlit.columns([4,1])
        with col1:
            if streamlit.button(session["title"],key=f"load_{session['thread_id']}",use_container_width=True):
                streamlit.session_state["thread_id"]=session["thread_id"]
                streamlit.session_state["messages"]=load_session(session["thread_id"])
                streamlit.rerun()
        with col2:
            if streamlit.button("🗑",key=f"del_{session['thread_id']}"):
                delete_session(session["thread_id"])
                if streamlit.session_state.get("thread_id")==session["thread_id"]:
                    streamlit.session_state["messages"]=[]
                    streamlit.session_state["thread_id"]=f"session_{int(time.time())}"
                streamlit.rerun()