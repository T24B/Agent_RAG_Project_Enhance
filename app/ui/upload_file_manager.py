import os.path

import streamlit
from app.config import get_logger
from app.config.settings import KB_UPLOAD_DIR

logger = get_logger("ui.upload_file_manager")

def render_upload_file_manager():
    streamlit.divider()
    streamlit.subheader("🗂️ 已上传文件管理")
    streamlit.caption("列出上传文件目录下的所有文件，可单独删除")
    from app.ui.kb_manager import _list_upload_files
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