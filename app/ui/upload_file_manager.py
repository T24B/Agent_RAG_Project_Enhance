import os.path

import streamlit
from streamlit.runtime.uploaded_file_manager import UploadedFile

from app.config import get_logger
from app.config.settings import KB_UPLOAD_DIR

logger = get_logger("ui.upload_file_manager")

#根据文件名删除./data/uploads里的相关文件
def _delete_uploaded_file(source_name):
    """删除 uploads 目录中对应的源文件（如果存在）"""
    file_path=os.path.join(KB_UPLOAD_DIR,source_name)
    if os.path.exists(file_path):
        os.remove(file_path)
        logger.info(f"已删除 uploads 源文件: {source_name}")

#确保./data/uploads存在
def _ensure_upload_dir():
    """确保上传目录存在"""
    if not os.path.exists(KB_UPLOAD_DIR):
        os.makedirs(KB_UPLOAD_DIR)

#将上传的文件保存到本地返回./data/uploads/1.md   ./data/uploads/2.pdf
def _save_upload_file(uploaded_file:UploadedFile)->str:
    """
    将 Streamlit UploadedFile 保存到本地 uploads 目录

    Args:
        uploaded_file: streamlit.runtime.uploaded_file_manager.UploadedFile 对象

    Returns:
        str: 保存后的本地文件路径
    """
    _ensure_upload_dir()
    file_path=os.path.join(KB_UPLOAD_DIR,uploaded_file.name)
    with open(file_path,"wb") as f:
        f.write(uploaded_file.getbuffer())
    return file_path

#返回./data/uploads下所有文件信息包括name,path,in_kb--》是否在向量数据库里
def _list_upload_files():
    """
    扫描 uploads 目录，返回文件列表及入库状态

    用于「待入库文件选择」UI 渲染（BUG-004-3）

    Returns:
        List[Dict]: [
                {"name": "doc.md",
                "path": "...",
                "in_kb": True/False
                }
            ]
        按文件名排序
    """
    from app.ui.kb_manager import _get_kb_source_names
    if not os.path.exists(KB_UPLOAD_DIR):
        return []
    kb_source_names=_get_kb_source_names()
    files=[]
    for fname in sorted(os.listdir(KB_UPLOAD_DIR)):
        ext=os.path.splitext(fname)[1].lower().lstrip(".")
        from app.ui.kb_manager import SUPPORTED_EXTENSIONS
        if ext in SUPPORTED_EXTENSIONS:
            files.append({
                "name": fname,
                "path": os.path.join(KB_UPLOAD_DIR, fname),
                "in_kb":fname in kb_source_names
            })
    return files

def render_upload_file_manager():
    streamlit.divider()
    streamlit.subheader("🗂️ 已上传文件管理")
    streamlit.caption("列出上传文件目录下的所有文件，可单独删除")
    files=_list_upload_files()
    extra=[]
    if os.path.exists(KB_UPLOAD_DIR):
        known={f["name"] for f in files}
        for fname in sorted(os.listdir(KB_UPLOAD_DIR)):
            if fname in known:
                continue
            fpath=os.path.join(KB_UPLOAD_DIR,fname)
            if os.path.isfile(fpath):
                extra.append({"name":fname,"path":fpath,"in_kb":False})
    all_files=files + extra
    if not all_files:
        streamlit.caption("(上传文件存储目录为空)")
        return

    for f in all_files:
        name=f["name"]
        in_kb=f.get("in_kb",False)
        col1,col2,col3=streamlit.columns([0.55,0.2,0.25])
        with col1:
            streamlit.markdown(f"📄 `{name}`")
            streamlit.caption("已入库" if in_kb else "未入库")
        with col2:
            streamlit.caption(os.path.splitext(name)[1].lower() or "-")
        with col3:
            if streamlit.button("🗑️ 删除",key=f"del_upload_{name}"):
                try:
                    from app.ui.kb_manager import _delete_uploaded_file
                    _delete_uploaded_file(name)
                    streamlit.rerun()
                except Exception as e:
                    streamlit.error(f"删除失败：{e}")
                    logger.error(f"删除上传文件失败{name}:{e}")