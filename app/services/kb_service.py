import os
import shutil
from typing import Tuple, List, Dict, Optional

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore

from app.config import get_logger
from app.config.settings import get_embedding, KB_VECTOR_DIR, KB_UPLOAD_DIR
from app.loaders import load_document
from app.retrievers import Reranker, HybridRetriever, VectorRetriever
from app.splitters import split_markdown, split_text
from app.vectorstore import get_vectorstore, init_vectorstore

logger=get_logger("services.kb_service")

SUPPORTED_EXTENSIONS=["pdf","md","markdown","txt","html","htm"]

STRATEGY_VECTOR = "vector"   # 纯向量检索
STRATEGY_HYBRID = "hybrid"   # 混合检索（向量 + BM25 融合）
STRATEGY_RERANK = "rerank"   # 向量检索 + 重排序
STRATEGY_FULL = "full"       # 混合检索 + 重排序（完整流程）

VALID_STRATEGIES = [STRATEGY_VECTOR, STRATEGY_HYBRID, STRATEGY_RERANK, STRATEGY_FULL]

#-------------------------------------1、将文档导入数据库的两个方法------------------------------------

def ingest_document(
        file_path:str,
        chunk_size:int=500,
        chunk_overlap:int=50,
        collection_name:str="knowledge_base"
)->Tuple[int,str]:
    """
    文档入库：加载 → 切分 → 向量化 → 写入向量库

    Args:
        file_path: 文件路径或 URL
        chunk_size: 切分 chunk 大小
        chunk_overlap: 切分重叠字符数
        collection_name: Chroma 集合名

    Returns:
        Tuple[int, str]: (chunk 数量, 文件名)

    Raises:
        FileNotFoundError: 文件不存在时抛出
        ValueError: 当配置缺失或文件格式不支持时抛出
    """
    # 1. 加载文档
    documents:List[Document]=load_document(file_path)
    if not documents:
        raise ValueError(f"文档加载结果为空: {file_path}")

    #本地文件用文件名，URL用完整url路径
    file_name = os.path.basename(file_path) if os.path.exists(file_path) else file_path

    # 2. 切分文档（Markdown 文件用标题切分，其他用递归切分）
    _, ext = os.path.splitext(file_path)
    if ext.lower() in (".md", ".markdown"):
        chunks = split_markdown(documents, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    else:
        chunks = split_text(documents, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    if not chunks:
        raise ValueError(f"文档切分结果为空: {file_path}")

    # 3. 获取 Embedding 实例
    embedding = get_embedding()

    # 4. 写入向量库（init_vectorstore 会自动计算 embedding 并持久化）
    init_vectorstore(
        documents=chunks,
        embedding=embedding,
        collection_name=collection_name,
    )

    return len(chunks),file_name

#将所有选中文档导入向量数据库
def import_selected_files(selected_names: List[str], files: List[Dict]) -> Dict:
    """
    导入选中的文件到知识库（重名跳过）

    实现 BUG-004-3：
        - 对已存在于向量库中的文件（in_kb=True），直接跳过不更新
        - 对未入库的文件，执行加载 → 切分 → 向量化 → 写入

    Args:
        selected_names: 用户选中的文件名列表
        files: _list_upload_files() 返回的文件信息列表

    Returns:
        Dict: {
            "imported": [(name, chunks), ...],  # 成功导入
            "skipped": [name, ...],              # 重名跳过
            "failed": [(name, err), ...]         # 导入失败
        }
    """
    name_to_path = {f["name"]: f["path"] for f in files}
    name_to_in_kb = {f["name"]: f["in_kb"] for f in files}

    result = {"imported": [], "skipped": [], "failed": []}

    for name in selected_names:
        # 重名文件跳过（不更新）
        if name_to_in_kb.get(name, False):
            result["skipped"].append(name)
            logger.warning(f"跳过重名文件（已入库）: {name}")
            continue

        try:
            chunks, file_name = ingest_document(name_to_path[name])
            result["imported"].append((file_name, chunks))
            # 入库后更新 in_kb 状态（避免同批次重复入库）
            name_to_in_kb[name] = True
            logger.info(f"文档导入成功: {file_name} ({chunks} chunks)")
        except Exception as e:
            result["failed"].append((name, str(e)))
            logger.error(f"文档导入失败 {name}: {e}")

    return result

#-----------------------2、获取文档，检索文档，结构化文档-------------------------------------------

def get_all_documents_from_vectorstore(vectorstore:VectorStore) -> List[Document]:
    """
    从向量库中加载所有文档（用于构建 BM25 索引）

    Args:
        vectorstore: 向量库实例（Chroma）

    Returns:
        List[Document]: 向量库中的所有文档列表

    Note:
        Chroma 的 get() 方法返回包含 documents 和 metadatas 的字典。
        用于在阶段2 混合检索场景下，构建 BM25Retriever 所需的文档列表。
    """
    # include 指定要返回的字段：文档正文 + 元数据
    if not isinstance(vectorstore, Chroma):
        raise TypeError(f"期望 Chroma，但收到 {type(vectorstore)}")

    data = vectorstore.get(include=["documents", "metadatas"])
    docs = []
    documents_list = data.get("documents", [])
    metadatas_list = data.get("metadatas", [])
    for content, metadata in zip(documents_list, metadatas_list):
        docs.append(Document(page_content=content, metadata=metadata or {}))
    return docs

def retrieve_with_strategy(
    question: str,
    strategy: str = STRATEGY_FULL,
    top_k: int = 5,
    rerank_top_n: int = 3,
    collection_name: str = "knowledge_base",
    weights: Optional[List[float]] = None,
) -> List[Document]:
    """
    根据指定策略检索文档（不调用 LLM 生成答案，便于对比测试）

    Args:
        question: 用户提问
        strategy: 检索策略
            - "vector": 纯向量检索（阶段1 方式）
            - "hybrid": 混合检索（向量 + BM25 融合）
            - "rerank": 向量检索 + 重排序
            - "full": 混合检索 + 重排序
        top_k: 初始检索返回的 chunk 数量
        rerank_top_n: 重排序后保留的 chunk 数量（仅 rerank/full 策略生效）
        collection_name: Chroma 集合名
        weights: 混合检索权重 [向量权重, BM25权重]，默认 [0.5, 0.5]

    Returns:
        List[Document]: 检索结果列表

    Raises:
        ValueError: 当 strategy 不支持或向量库为空时抛出
    """
    if strategy not in VALID_STRATEGIES:
        raise ValueError(f"不支持的检索策略：{strategy},支持的策略：{VALID_STRATEGIES}")

    # 1. 获取 Embedding 和向量库实例
    embedding = get_embedding()
    vectorstore = get_vectorstore(
        embedding=embedding,
        collection_name=collection_name,
    )

    # 2. 按策略检索
    if strategy == STRATEGY_VECTOR:
        # 纯向量检索
        retriever = VectorRetriever(vectorstore=vectorstore, top_k=top_k)
        return retriever.retrieve(question)
    elif strategy == STRATEGY_HYBRID:
        # 混合检索：向量 + BM25 融合
        all_docs = get_all_documents_from_vectorstore(vectorstore)
        if not all_docs:
            raise ValueError("向量库中没有文档，请先调用 ingest_document 入库")
        hybrid = HybridRetriever.from_vectorstore_and_documents(
            vectorstore=vectorstore,
            documents=all_docs,
            vector_top_k=top_k,
            bm25_top_k=top_k,
            weights=weights,
        )
        return hybrid.retrieve(question, top_k=top_k)
    elif strategy == STRATEGY_RERANK:
        # 向量检索 + 重排序
        retriever = VectorRetriever(vectorstore=vectorstore, top_k=top_k)
        candidates = retriever.retrieve(question)
        if not candidates:
            return []
        reranker = Reranker(top_n=rerank_top_n)
        return reranker.rerank(question, candidates, top_n=rerank_top_n)
    elif strategy == STRATEGY_FULL:
        # 混合检索 + 重排序（最完整流程）
        all_docs = get_all_documents_from_vectorstore(vectorstore)
        if not all_docs:
            raise ValueError("向量库中没有文档，请先调用 ingest_document 入库")
        hybrid = HybridRetriever.from_vectorstore_and_documents(
            vectorstore=vectorstore,
            documents=all_docs,
            vector_top_k=top_k,
            bm25_top_k=top_k,
            weights=weights,
        )
        candidates = hybrid.retrieve(question, top_k=top_k)
        if not candidates:
            return []
        reranker = Reranker(top_n=rerank_top_n)
        return reranker.rerank(question, candidates, top_n=rerank_top_n)

    return []

def format_retrieved_docs(docs: List[Document]) -> Tuple[str, List[dict]]:
    """
    全项目唯一的"检索结果 → (给模型看的正文, 给 UI 用的结构化来源)"实现。
    """
    if not docs:
        return "(知识库中未检索到相关内容)", []

    blocks: List[str] = []
    sources: List[dict] = []
    seen: set = set()

    for i, doc in enumerate(docs, start=1):
        source = doc.metadata.get("source", "未知来源")
        score = doc.metadata.get("rerank_score")

        head = f"[来源{i}: {source}"
        if score is not None:
            head += f", rerank={score:.4f}"
        head += "]"
        blocks.append(f"{head}\n{doc.page_content}")

        # 按 source 去重，避免同一文件产生多张来源卡片
        if source in seen:
            continue
        seen.add(source)
        item = {"index": len(sources) + 1, "type": "knowledge_base", "source": source}
        if score is not None:
            item["rerank_score"] = score
        sources.append(item)

    return "\n\n".join(blocks), sources

#---------------------------------3、删除文档---------------------------------

#根据文件名删除向量数据库里所有的相关chunk
def delete_document_by_source(source_name:str)->int:
    """
    按 source 元数据删除指定文档的所有 chunk

    修复 BUG-004-1：
        原代码 vs.delete(filter={"source": source_name}) 报错
        "Collection.delete() got an unexpected keyword argument 'filter'"
        原因：langchain_chroma.Chroma.delete() 只支持 ids 参数，不支持 filter
        方案：先用 where 查询匹配的 IDs，再用 ids 参数删除

    Args:
        source_name: 文件名（source 字段值）

    Returns:
        int: 删除的 chunk 数量
    """
    embedding=get_embedding()
    vs=get_vectorstore(embedding=embedding)

    matched=vs.get(where={"source":source_name},include=[])
    matched_ids=matched.get("ids",[])

    if not matched_ids:
        logger.warning(f"删除文档时未找到匹配记录: {source_name}")
        return 0

    vs.delete(ids=matched_ids)
    logger.info(f"文档删除成功: {source_name} ({len(matched_ids)} chunks)")
    return len(matched_ids)

#------------------------4、删除数据库再重新导入数据库---------------------------------

def rebuild_index():
    """
    重建索引：删除当前 collection 中的所有文档，然后从 uploads 目录重新入库

    Note:
        重建策略：
        1. 删除 vector_db 目录下的 Chroma 数据文件
        2. 重新从 uploads 目录加载所有文件入库
        若 uploads 目录为空，仅清空知识库
    """
    logger.info("开始重建索引...")

    # 1. 通过 Chroma 客户端删除 collection（确保内存+磁盘一致）
    try:
        embedding = get_embedding()
        vs = get_vectorstore(embedding=embedding)
        client = getattr(vs, "_client", None)
        if client is not None:
            try:
                client.delete_collection("knowledge_base")
                logger.info("已删除 collection: knowledge_base")
            except Exception:
                pass  # collection 不存在时忽略
        del vs
    except Exception as e:
        logger.warning(f"删除 collection 时出现异常（可忽略）: {e}")

    # 2. 兜底：删除持久化目录（避免 WAL/SHM 残留）
    if os.path.exists(KB_VECTOR_DIR):
        shutil.rmtree(KB_VECTOR_DIR, ignore_errors=True)
        os.makedirs(KB_VECTOR_DIR, exist_ok=True)
        logger.info("已清空向量库持久化目录")

    # 3. 从 uploads 目录重新入库
    if not os.path.exists(KB_UPLOAD_DIR):
        logger.warning("uploads 目录不存在，重建后知识库为空")
        return 0, 0

    uploaded_files = []
    for fname in os.listdir(KB_UPLOAD_DIR):
        ext = os.path.splitext(fname)[1].lower().lstrip(".")
        if ext in SUPPORTED_EXTENSIONS:
            uploaded_files.append(os.path.join(KB_UPLOAD_DIR, fname))

    total_chunks = 0
    success_count = 0
    for file_path in uploaded_files:
        try:
            chunks, _ = ingest_document(file_path)
            total_chunks += chunks
            success_count += 1
            logger.info(f"重建入库成功: {os.path.basename(file_path)} ({chunks} chunks)")
        except Exception as e:
            logger.error(f"重建入库失败 {file_path}: {e}")

    logger.info(f"重建索引完成: 成功 {success_count} 个文件, 共 {total_chunks} chunks")
    return success_count, total_chunks

