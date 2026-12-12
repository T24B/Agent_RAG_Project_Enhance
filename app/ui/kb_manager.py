"""
知识库管理界面模块
"""

from typing import List
import streamlit as st
from streamlit.runtime.uploaded_file_manager import UploadedFile
from app.config.logger import get_logger
from app.services.kb_catalog import get_kb_stats
from app.services.kb_service import SUPPORTED_EXTENSIONS, delete_document_by_source, \
    import_selected_files, rebuild_index
from app.services.upload_service import save_upload_file, delete_uploaded_file, list_upload_files
from app.ui.upload_file_manager import render_upload_file_manager

logger=get_logger("ui.kb_manager")

def render_kb_manager():
    """
    渲染知识库管理界面（侧边栏）

    布局顺序（按用户确认 BUG-004-3）：
        1. 📤 上传文档（仅保存到 uploads，不自动入库）
        2. 📚 已导入文档（含删除按钮）
        3. 📋 待入库文件选择（新增，默认全选未入库文件，重名跳过）
        4. 🔧 重建索引
    """
    st.header("📁 知识库管理")

    # ---------- 知识库统计 ----------
    total_chunks,source_list=get_kb_stats()
    doc_count=len(source_list)
    st.caption(f"📊 当前知识库：{doc_count}个文档，共{total_chunks}个chunk")

    # ---------- 1. 文件上传（仅保存，不自动入库） ----------
    st.subheader("📤 上传文档")
    if "_upload_counter" not in st.session_state:
        st.session_state["_upload_counter"]=0
    upload_key=f"file_upload_{st.session_state['_upload_counter']}"

    uploaded_files:List[UploadedFile]=st.file_uploader(
        "拖拽或点击上传文件",
        type=SUPPORTED_EXTENSIONS,
        accept_multiple_files=True,
        help=f"支持格式：{', '.join(SUPPORTED_EXTENSIONS)}。上传后请到下方「待入库文件选择」导入知识库",
        key=upload_key,
    )

    if uploaded_files:
        if st.button("💾 保存到 uploads 目录", width="stretch", type="primary"):
            progress=st.progress(0,text="开始保存...")
            success_files=[]
            fail_files=[]
            for i,uploaded_file in enumerate(uploaded_files):
                try:
                    file_path=save_upload_file(uploaded_file)
                    success_files.append(uploaded_file.name)
                    logger.info(f"文件保存成功：{uploaded_file.name}")
                except Exception as e:
                    fail_files.append((uploaded_file.name,str(e)))
                    logger.error(f"文件保存失败 {uploaded_file.name}: {e}")
                progress.progress((i+1)/len(uploaded_files),text=f"已保存{i+1}/{len(uploaded_files)}个文件")

            if success_files:
                st.success(f"成功保存{len(success_files)} 个文件到 uploads 目录")
            if fail_files:
                st.error(f"保存失败 {len(fail_files)} 个文件")
                for n, err in fail_files:
                    st.caption(f"  - {n}: {err}")

            st.session_state["_upload_counter"] += 1
            st.rerun()

    render_upload_file_manager()

    # ---------- 2. 已导入文档列表 ----------
    st.subheader("📚 已导入文档管理")
    if not source_list:
        st.caption("（知识库为空，请先上传并导入文档）")
    else:
        for source_name,chunk_count in source_list:
            col1,col2=st.columns([0.75,0.25])
            with col1:
                st.markdown(f"📄 `{source_name}`")
                st.caption(f"{chunk_count}chunks")
            with col2:
                if st.button("🗑️",key=f"del_{source_name}",help=f"删除{source_name}"):
                    try:
                        deleted=delete_document_by_source(source_name)
                        delete_uploaded_file(source_name)
                        st.success(f"已删除 {source_name}（{deleted} chunks）")
                        st.rerun()
                    except Exception as e:
                        st.error(f"删除失败: {e}")
                        logger.error(f"删除文档失败 {source_name}: {e}")

    # ---------- 3. 待入库文件选择----------
    st.markdown("---")
    st.subheader("📋 待入库文件选择")

    upload_files = list_upload_files()   #uploads目录下的所有文件信息

    if not upload_files:
        st.caption("（uploads 目录为空，请先上传文件）")
    else:
        # 默认全选未入库的文件（重名文件不默认选）
        default_names = [f["name"] for f in upload_files if not f["in_kb"]]
        all_file_names = [f["name"] for f in upload_files]

        # 用 st.multiselect 实现多选，format_func 标注入库状态
        def _format_file_option(name: str) -> str:
            """格式化选项展示文本，标注入库状态"""
            for f in upload_files:
                if f["name"] == name:
                    if f["in_kb"]:
                        return f"{name}  (⚠️ 已入库，选择会跳过)"
                    else:
                        return f"{name}  (未入库)"
            return name

        # 使用"信号变量"模式实现全选/全不选
        # Streamlit 限制：widget 实例化后不能直接修改 session_state[key]
        # 解决方案：用独立的 override_key 作为信号，在 multiselect 渲染前更新 ms_key
        ms_key = "_multiselect_import_files"
        override_key = "_ms_override_signal"

        # 初始化 multiselect 的 session_state
        if ms_key not in st.session_state:
            st.session_state[ms_key] = default_names

        # 在 multiselect 渲染前处理全选/全不选信号
        # 此时 ms_key 对应的 widget 还未实例化，可以安全修改
        if override_key in st.session_state:
            st.session_state[ms_key] = st.session_state[override_key]
            del st.session_state[override_key]

        # 全选/全不选按钮：设置信号变量（不直接修改 ms_key）
        col1, col2 = st.columns(2)
        with col1:
            if st.button("☑️ 全选", width="stretch"):
                st.session_state[override_key] = all_file_names
                st.rerun()
        with col2:
            if st.button("☐ 全不选", width="stretch"):
                st.session_state[override_key] = []
                st.rerun()

        # multiselect 控件（此时 session_state[ms_key] 已被信号更新）
        selected_names = st.multiselect(
            "选择要导入的文件",
            options=all_file_names,
            format_func=_format_file_option,
            help="默认全选未入库文件；已入库文件选择后会被跳过（不更新）",
            key=ms_key,
        )

        # 导入按钮
        if selected_names:
            if st.button("🚀 导入选中文件到知识库", width="stretch", type="primary"):
                progress = st.progress(0, text="开始导入...")
                result = import_selected_files(selected_names, upload_files)

                # 更新进度条到 100%
                progress.progress(1.0, text="导入完成")

                # 展示导入结果
                if result["imported"]:
                    st.success(
                        f"✅ 成功导入 {len(result['imported'])} 个文件：" +
                        "、".join([f"{n}({c} chunks)" for n, c in result["imported"]])
                    )
                if result["skipped"]:
                    st.warning(
                        f"⚠️ 跳过 {len(result['skipped'])} 个重名文件：" +
                        "、".join(result["skipped"])
                    )
                if result["failed"]:
                    st.error(
                        f"❌ 导入失败 {len(result['failed'])} 个文件"
                    )
                    for n, err in result["failed"]:
                        st.caption(f"  - {n}: {err}")

                # 触发页面刷新，更新文档列表
                st.rerun()
        else:
            st.caption("（请至少选择一个文件）")

    # ---------- 4. 重建索引 ----------
    st.markdown("---")
    st.subheader("🔧 重建索引")
    st.caption("清空当前知识库，从 uploads 目录重新入库所有文件")
    if st.button("⚠️ 重建索引", width="stretch", help="危险操作：会清空当前知识库"):
        # 二次确认
        st.session_state["_confirm_rebuild"] = True

    if st.session_state.get("_confirm_rebuild", False):
        st.warning("确认要重建索引吗？此操作不可恢复！")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("确认重建", type="primary", width="stretch"):
                with st.spinner("正在重建索引..."):
                    try:
                        success_count, total_chunks_new = rebuild_index()
                        st.success(
                            f"重建完成：成功入库 {success_count} 个文件，"
                            f"共 {total_chunks_new} chunks"
                        )
                    except Exception as e:
                        st.error(f"重建失败: {e}")
                        logger.error(f"重建索引失败: {e}")
                st.session_state["_confirm_rebuild"] = False
                st.rerun()
        with col2:
            if st.button("取消", use_container_width=True):
                st.session_state["_confirm_rebuild"] = False
                st.rerun()
