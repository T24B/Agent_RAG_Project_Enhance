import os

from streamlit.runtime.uploaded_file_manager import UploadedFile

from app.config import get_logger
from app.config.settings import KB_UPLOAD_DIR
from app.services.kb_catalog import get_kb_source_names

logger=get_logger("services.upload_service")

#确保./data/uploads存在
def ensure_upload_dir():
    """确保上传目录存在"""
    if not os.path.exists(KB_UPLOAD_DIR):
        os.makedirs(KB_UPLOAD_DIR)

def delete_uploaded_file(source_name):
    """删除 uploads 目录中对应的源文件（如果存在）"""
    file_path=os.path.join(KB_UPLOAD_DIR,source_name)
    if os.path.exists(file_path):
        os.remove(file_path)
        logger.info(f"已删除 uploads 源文件: {source_name}")

#将上传的文件保存到本地返回./data/uploads/1.md   ./data/uploads/2.pdf
def save_upload_file(uploaded_file:UploadedFile)->str:
    """
    将 Streamlit UploadedFile 保存到本地 uploads 目录

    Args:
        uploaded_file: streamlit.runtime.uploaded_file_manager.UploadedFile 对象

    Returns:
        str: 保存后的本地文件路径
    """
    ensure_upload_dir()
    file_path=os.path.join(KB_UPLOAD_DIR,uploaded_file.name)
    with open(file_path,"wb") as f:
        f.write(uploaded_file.getbuffer())
    return file_path

#返回./data/uploads下所有文件信息包括name,path,in_kb--》是否在向量数据库里
def list_upload_files():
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
    if not os.path.exists(KB_UPLOAD_DIR):
        return []
    kb_source_names=get_kb_source_names()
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