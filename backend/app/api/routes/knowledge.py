"""
知识库路由（企业化新增）。

忠实映射原 Streamlit 知识库管理（app/ui/kb_manager.py）全部操作：
- 统计：get_kb_stats() + list_kb_files_structured()
- 上传：save_upload_file()（仅落盘，不自动入库）
- 上传列表：list_upload_files()
- 导入：import_selected_files()（重名跳过，与原行为一致）
- 删除已入库文档：delete_document_by_source() + delete_uploaded_file()
- 删除待入库文件：delete_uploaded_file()
- 重建索引：rebuild_index()

危险操作（删除/重建）只走 HTTP 接口由人触发，依然不进 Agent 工具图
（与原项目"写入类操作不进图"的安全边界一致）。
"""
import os

from fastapi import APIRouter, File, UploadFile

from app.api.exceptions import BizException
from app.api.schemas import (
    DeleteResult,
    ImportRequest,
    ImportResult,
    KbStatsResponse,
    RebuildResult,
    UploadFileItem,
)
from app.config.logger import get_logger
from app.services import (
    delete_document_by_source,
    delete_uploaded_file,
    get_kb_stats,
    import_selected_files,
    list_upload_files,
    rebuild_index,
    save_upload_file,
    SUPPORTED_EXTENSIONS,
)
from app.services.kb_catalog import list_kb_files_structured

logger = get_logger("api.routes.knowledge")
router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _biz(fn, msg: str):
    """统一把底层异常转成 BizException（502），不泄露堆栈细节到响应体结构外。"""
    try:
        return fn()
    except BizException:
        raise
    except Exception as e:
        logger.error(f"{msg} 失败: {type(e).__name__}: {e}")
        raise BizException(502, msg, detail=f"{type(e).__name__}: {e}") from e


@router.get("/stats", response_model=KbStatsResponse, summary="知识库统计")
def stats():
    def _do():
        total, _pairs = get_kb_stats()
        files = list_kb_files_structured()
        return KbStatsResponse(total_chunks=total, files=files)

    return _biz(_do, "获取知识库统计失败")


@router.get("/uploads", response_model=list[UploadFileItem], summary="待入库文件列表")
def uploads():
    def _do():
        items = []
        for f in list_upload_files():
            name = f.get("name", "")
            ext = os.path.splitext(name)[1].lower().lstrip(".")
            items.append(UploadFileItem(name=name, in_kb=bool(f.get("in_kb")), ext=ext))
        return items

    return _biz(_do, "获取上传文件列表失败")


@router.post("/uploads", summary="上传文件（仅保存，不自动入库）")
async def upload_files(files: list[UploadFile] = File(...)):
    saved: list[str] = []
    failed: list[dict] = []
    for uf in files:
        name = uf.filename or ""
        ext = os.path.splitext(name)[1].lower().lstrip(".")
        if ext not in SUPPORTED_EXTENSIONS:
            failed.append({"name": name, "error": f"不支持的文件类型 .{ext}，支持：{', '.join(SUPPORTED_EXTENSIONS)}"})
            continue
        try:
            # FastAPI UploadFile 暴露 .filename 与 .file(SpooledTemporaryFile，有 .read)
            path = save_upload_file(uf.file, filename=name)
            saved.append(os.path.basename(path))
            logger.info(f"文件保存成功: {name}")
        except Exception as e:
            failed.append({"name": name, "error": str(e)})
            logger.error(f"文件保存失败 {name}: {e}")
    return {"saved": saved, "failed": failed}


@router.post("/import", response_model=ImportResult, summary="导入选中文件到知识库")
def import_files(req: ImportRequest):
    def _do():
        upload_files = list_upload_files()
        result = import_selected_files(req.names, upload_files)
        return ImportResult(
            imported=[{"name": n, "chunks": c} for n, c in result.get("imported", [])],
            skipped=list(result.get("skipped", [])),
            failed=[{"name": n, "error": err} for n, err in result.get("failed", [])],
        )

    return _biz(_do, "导入文件失败")


@router.delete("/documents/{source_name:path}", response_model=DeleteResult, summary="删除已入库文档")
def delete_document(source_name: str):
    def _do():
        deleted = delete_document_by_source(source_name)
        # 与原 UI 一致：向量删除后同步删除 uploads 源文件
        delete_uploaded_file(source_name)
        return DeleteResult(deleted_chunks=int(deleted))

    return _biz(_do, "删除文档失败")


@router.delete("/uploads/{name}", summary="删除待入库文件")
def delete_upload(name: str):
    def _do():
        # 防路径穿越：只允许 basename
        safe = os.path.basename(name)
        delete_uploaded_file(safe)
        return {"name": safe, "deleted": True}

    return _biz(_do, "删除上传文件失败")


@router.post("/rebuild", response_model=RebuildResult, summary="重建索引（危险操作）")
def rebuild():
    def _do():
        success_count, total_chunks = rebuild_index()
        return RebuildResult(success_count=int(success_count), total_chunks=int(total_chunks))

    return _biz(_do, "重建索引失败")
