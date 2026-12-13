"""
知识库工具集：交给 LLM 通过 tool_calls 自主调用。

准入四条（与 app/tools/__init__.py 呼应）：
  1. 入参只用标量（str / int / bool），模型才填得出来
  2. 只读，或至少幂等可逆
  3. 问答 / 检索语义，不是"管理"语义
  4. 出错转字符串返回，绝不抛异常中断整张图

所以这里没有、也不应该有：删除文档、重建索引、删除会话、导入文件。
那些留在 UI 层，由人来点按钮。

两种用法各归其位，不要再混：
  - 车道 B（确定性）：节点直接调 service 层函数，不碰工具对象
  - 车道 D（自主）  ：模型通过 bind_tools + ToolNode 调这里的 @tool
（旧写法 `tool.invoke({})` 两头不讨好，还踩过 langchain_core 1.x
  已删除 BaseTool.__call__ 的坑。）
"""
import os
from typing import List, Tuple

from langchain_core.documents import Document
from langchain_core.tools import tool

from app.config.logger import get_logger
from app.config.settings import DEFAULT_TOP_K, KB_UPLOAD_DIR, get_embedding
from app.services import format_kb_files_text
from app.services import (
    get_all_documents_from_vectorstore,
    retrieve_with_strategy, format_retrieved_docs,
)
from app.vectorstore import get_vectorstore

logger = get_logger("tools.kb_tool")

_VALID_STRATEGIES = ("vector", "hybrid", "rerank", "full")
_PREVIEW_EXTS = (".md", ".markdown", ".txt")

# ========================= 只读工具 =========================

@tool
def list_kb_files() -> str:
    """列出个人知识库中已入库的全部文件及其片段数量。

    适用：用户问"知识库里有哪些文件 / 我上传了什么 / 库里有什么资料 /
    一共几个文档 / 库里都有什么内容"。
    不适用：查某个文件的具体内容——那是 search_kb 的职责。
    """
    try:
        return format_kb_files_text()
    except Exception as e:
        logger.error(f"list_kb_files 失败: {e}")
        return f"❌ 读取知识库清单失败：{e}"


@tool(response_format="content_and_artifact")
def search_kb(query: str, strategy: str = "hybrid", top_k: int = DEFAULT_TOP_K):
    """在个人知识库中做语义检索，返回相关片段（正文已带 [来源i: 文件名] 标注）。

    凡涉及用户自己的文档、内部制度、项目资料、私有领域知识，必须先调用本工具再作答。
    strategy 可选：
      - "hybrid"（默认，推荐）：语义 + 关键词融合，多数场景最好
      - "vector"：纯语义，问题表述与原文差异较大时用
      - "rerank"：语义结果再精排，问题很具体（找某个细节）时用
      - "full"：混合 + 精排，最准但最慢
    若返回"未检索到"，可换一种 strategy 再试一次；仍无结果再考虑 search_web。
    """
    if strategy not in _VALID_STRATEGIES:
        strategy = "hybrid"
    try:
        top_k = max(1, min(int(top_k or DEFAULT_TOP_K), 20))
    except (TypeError, ValueError):
        top_k = DEFAULT_TOP_K

    try:
        docs = retrieve_with_strategy(query, strategy=strategy, top_k=top_k)
    except Exception as e:
        logger.error(f"search_kb 失败: {e}")
        return f"❌ 知识库检索失败：{e}", []

    if not docs:
        return (
            f"知识库中未检索到与「{query}」相关的内容（strategy={strategy}）。"
            "可以换一种 strategy 再试一次，或用 find_in_kb 做字面精确查找。",
            [],
        )

    return format_retrieved_docs(docs)


@tool(response_format="content_and_artifact")
def find_in_kb(keyword: str, source: str = "", limit: int = 8):
    """在知识库中做**字面精确查找**（子串匹配），返回命中的片段及其所属文件。

    与 search_kb 的分工：
      - search_kb   语义检索，适合"这段讲的什么意思""相关内容有哪些"
      - find_in_kb  字面查找，适合"哪个文件提到了 XXX""XXX 一共出现几次"
                    "配置项 YYY 写在哪"，以及用户给出的专有名词 / 报错原文

    source 传空字符串表示全库查找；传文件名则只在该文件内查找。
    """
    kw = (keyword or "").strip()
    if not kw:
        return "❌ keyword 不能为空。", []

    try:
        docs = get_all_documents_from_vectorstore(get_vectorstore(embedding=get_embedding()))
    except Exception as e:
        logger.error(f"find_in_kb 读取向量库失败: {e}")
        return f"❌ 读取向量库失败：{e}", []

    needle = kw.lower()
    hits: List[Tuple[Document, int]] = []
    total = 0

    for doc in docs:
        if source and doc.metadata.get("source") != source:
            continue
        count = doc.page_content.lower().count(needle)
        if count:
            total += count
            hits.append((doc, count))

    scope = f"（限定文件：{source}）" if source else ""
    if not hits:
        return (
            f"知识库中未找到包含「{keyword}」的内容{scope}。可改用 search_kb 做语义检索。",
            [],
        )

    try:
        limit = max(1, min(int(limit or 8), 20))
    except (TypeError, ValueError):
        limit = 8

    hits.sort(key=lambda x: x[1], reverse=True)
    top_docs = [d for d, _ in hits[:limit]]
    content, sources = format_retrieved_docs(top_docs)

    head = (
        f"字面匹配「{keyword}」共 {total} 处，分布在 {len(hits)} 个片段{scope}，"
        f"以下按命中次数排序取前 {len(top_docs)} 个：\n\n"
    )
    return head + content, sources


@tool
def list_kb_outline(source: str, max_chars: int = 800) -> str:
    """查看知识库中某个文件的目录或开头片段，用于判断这个文件值不值得深入检索。

    source 必须与 list_kb_files 返回的文件名完全一致（含扩展名）。
    仅支持 .md / .markdown / .txt；PDF 请直接用 search_kb。
    """
    ext = os.path.splitext(source or "")[1].lower()
    if ext not in _PREVIEW_EXTS:
        return f"❌ 不支持预览 {ext or '(无扩展名)'} 文件，请改用 search_kb 直接检索其内容。"

    path = os.path.join(KB_UPLOAD_DIR, source)
    if not os.path.exists(path):
        return f"❌ uploads 目录下找不到 {source}，请先用 list_kb_files 确认准确文件名。"

    text = ""
    for enc in ("utf-8", "gbk"):
        try:
            with open(path, "r", encoding=enc) as f:
                text = f.read()
            break
        except UnicodeDecodeError:
            continue
        except Exception as e:
            return f"❌ 读取文件失败：{e}"

    if not text:
        return f"❌ 无法解码 {source}。"

    headers = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("#")]
    outline = "\n".join(headers[:40]) or "(该文件没有 Markdown 标题)"

    try:
        max_chars = max(200, min(int(max_chars or 800), 3000))
    except (TypeError, ValueError):
        max_chars = 800

    return (
        f"文件：{source}（约 {len(text)} 字）\n"
        f"标题结构：\n{outline}\n\n"
        f"开头片段：\n{text[:max_chars]}"
    )
