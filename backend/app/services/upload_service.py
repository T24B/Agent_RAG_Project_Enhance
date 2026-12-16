import os
from typing import Optional

from app.config import get_logger
from app.config.settings import KB_UPLOAD_DIR
from app.services import get_kb_source_names

logger=get_logger("services.upload_service")

#确保./data/uploads存在
def ensure_upload_dir():
    """确保上传目录存在"""
    if not os.path.exists(KB_UPLOAD_DIR):
        os.makedirs(KB_UPLOAD_DIR)

#将上传的文件保存到本地返回./data/uploads/1.md   ./data/uploads/2.pdf
def save_upload_file(file_like, filename: Optional[str] = None) -> str:
    """
    将上传文件保存到本地 uploads 目录。

    企业化改造（前后端分离）：原实现接收 Streamlit UploadedFile，
    现改为 duck-typing——任何具有 `.name` 属性且可 `.getbuffer()` /
    `.read()` 的文件对象均可（FastAPI 的 UploadFile、测试替身等）。

    Args:
        file_like: 具有 `.name` 属性、且支持 `.getbuffer()` 或 `.read()` 的文件对象；
                   或具有 `.filename` 属性的 FastAPI UploadFile。
        filename: 显式文件名（优先于 file_like 自带名）。

    Returns:
        str: 保存后的本地文件路径
    """
    ensure_upload_dir()
    name = filename or getattr(file_like, "name", None) or getattr(file_like, "filename", None)
    if not name:
        raise ValueError("无法确定上传文件名：file_like 缺少 name/filename，且未传入 filename")
    # 仅取 basename，防止路径穿越（../）
    safe_name = os.path.basename(str(name))
    file_path = os.path.join(KB_UPLOAD_DIR, safe_name)
    with open(file_path, "wb") as f:
        if hasattr(file_like, "getbuffer"):
            f.write(file_like.getbuffer())
        elif hasattr(file_like, "read"):
            data = file_like.read()
            if isinstance(data, str):
                data = data.encode("utf-8")
            f.write(data or b"")
        else:
            raise TypeError("file_like 必须支持 getbuffer() 或 read()")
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
    # 企业化改造：原实现从 app.ui.kb_manager 导入 SUPPORTED_EXTENSIONS，
    # UI 删除后会 ImportError。此处直接从 kb_service 取（单一出口不变）。
    from app.services.kb_service import SUPPORTED_EXTENSIONS
    files=[]
    for fname in sorted(os.listdir(KB_UPLOAD_DIR)):
        ext=os.path.splitext(fname)[1].lower().lstrip(".")
        if ext in SUPPORTED_EXTENSIONS:
            files.append({
                "name": fname,
                "path": os.path.join(KB_UPLOAD_DIR, fname),
                "in_kb":fname in kb_source_names
            })
    return files

def delete_uploaded_file(source_name):
    """删除 uploads 目录中对应的源文件（如果存在）。

    只取 basename 并校验目标是普通文件，防止 ../ 之类的路径穿越。
    """
    safe_name = os.path.basename(str(source_name or ""))
    if not safe_name:
        return
    file_path = os.path.join(KB_UPLOAD_DIR, safe_name)
    if os.path.isfile(file_path):
        os.remove(file_path)
        logger.info(f"已删除 uploads 源文件: {safe_name}")
