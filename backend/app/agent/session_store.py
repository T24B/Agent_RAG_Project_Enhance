import json
import os
import time
from typing import Dict, List
from app.config.settings import PROJECT_ROOT

SESSION_DIR=os.path.join(PROJECT_ROOT,"data","sessions")
os.makedirs(SESSION_DIR,exist_ok=True)

def _make_title(messages: List[Dict]) -> str:
    """使用第一条用户消息的前24个字符当作当前会话的title"""
    for message in messages:
        if message.get("role")=="user" and message.get("content"):
            text=message["content"].strip().replace("\n"," ")
            return text[:24]+"..." if len(text)>24 else text
    return "未命名会话"

def _path(thread_id:str)->str:
    """返回当前会话的存储路径"""
    return os.path.join(SESSION_DIR,f"{thread_id}.json")

def save_session(thread_id:str,messages:List[Dict]):
    payload={
        "thread_id":thread_id,
        "updated_at":time.time(),
        "title":_make_title(messages),
        "messages":messages
    }
    with open(_path(thread_id),"w",encoding="utf-8") as f:
        json.dump(payload,f,ensure_ascii=False,indent=2)

def load_session(thread_id:str)->List[Dict]:
    p=_path(thread_id)
    if not os.path.exists(p):
        return []
    with open(p,"r",encoding="utf-8") as f:
        return json.load(f).get("messages",[])

def list_sessions()->List[Dict]:
    out=[]
    for fn in os.listdir(SESSION_DIR):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(SESSION_DIR,fn),"r",encoding="utf-8") as f:
                d=json.load(f)
            out.append(
                {
                    "thread_id":d["thread_id"],
                    "title":d.get("title",d["thread_id"]),
                    "updated_at":d["updated_at"],
                }
            )
        except Exception as e:
            continue
    out.sort(key=lambda x:x["updated_at"],reverse=True)
    return out

def delete_session(thread_id:str):
    p=_path(thread_id)
    if os.path.exists(p):
        os.remove(p)
