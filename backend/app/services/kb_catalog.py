"""
知识库目录（唯一实现）。
"库里有啥 / 有多少片段"这类查询只允许有一个出口。
"""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from langchain_core.vectorstores import VectorStore

from app.config.settings import get_embedding
from app.vectorstore import get_vectorstore


@dataclass
class KbSource:
    source: str
    name: str
    chunks: int


def get_catalog() -> Dict[str, KbSource]:
    """全库来源清单：{source: KbSource(source, name, chunks)}"""
    metas = get_vectorstore(embedding=get_embedding()).get(include=["metadatas"])["metadatas"]
    counts = Counter(m.get("source", "未知来源") for m in metas if m)
    return {s: KbSource(s, Path(s).name, c) for s, c in sorted(counts.items())}


def get_kb_stats() -> Tuple[int, List[Tuple[str, int]]]:
    """返回 (总片段数, [(source, chunks), ...])"""
    cache = get_catalog()
    total_chunks = sum(info.chunks for info in cache.values())
    return total_chunks, [(source, info.chunks) for source, info in cache.items()]


def get_kb_source_names() -> List[str]:
    """全库来源名列表（供 uploads 目录判断"是否已入库"）"""
    return list(get_catalog().keys())


def list_kb_files_structured() -> List[dict]:
    """
    结构化清单出口（企业化改造新增）：供 API 层返回 JSON。

    复用 get_catalog() 唯一实现，不重复计数逻辑。
    返回：[{"source": 完整路径/标识, "name": 文件名, "chunks": 片段数}, ...]
    """
    return [
        {"source": info.source, "name": info.name, "chunks": info.chunks}
        for info in get_catalog().values()
    ]


def format_kb_files_text(
    stats: Optional[Tuple[int, List[Tuple[str, int]]]] = None,
) -> str:
    """
    "库里有啥"的确定性文案。

    车道 A（list）直接调用它，0 次 LLM；
    工具 list_kb_files 也只是它的薄封装——两边不会说出不一样的清单。

    Args:
        stats:(总片段数, [(source, chunks), ...])
    """
    total_chunks, sources = stats if stats is not None else get_kb_stats()

    if not sources:
        return "当前知识库为空，没有任何文件。请提示用户先在侧边栏上传并导入文档。"

    lines = [f"知识库共 {len(sources)} 个文件，合计 {total_chunks} 个片段："]
    lines += [
        f"{i}. {name}（{chunks} 片段）"
        for i, (name, chunks) in enumerate(sources, start=1)
    ]
    return "\n".join(lines)
