import os
import json

from app.agent.session_store import SESSION_DIR


def get_chat_history(thread_id:str)->list:
    """获取/data/sessions/session_thread_id.json下的messages字段"""
    history_dir= f"{SESSION_DIR}/{thread_id}.json"
    if not os.path.exists(history_dir):
        return []
    with open(history_dir,"r",encoding="utf-8") as f:
        info=json.load(f)
        return info.get("messages",[])