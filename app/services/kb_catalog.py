from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple, List

from app.config.settings import get_embedding
from app.vectorstore import get_vectorstore


@dataclass
class KbSource:
    source:str
    name:str
    chunks:int

def get_catalog()->dict[str,KbSource]:
    metas=get_vectorstore(embedding=get_embedding()).get(include=["metadatas"])["metadatas"]
    counts=Counter(m.get("source","未知来源") for m in metas if m)
    cache={s:KbSource(s,Path(s).name,c) for s,c in sorted(counts.items())}
    return cache

def get_kb_stats()->Tuple[int,List[Tuple[str,int]]]:
    cache=get_catalog()
    total_chunks=0
    sources=[]
    for source,info in cache.items():
        sources.append((source,info.chunks))
        total_chunks+=info.chunks
    return total_chunks,sources

def get_kb_source_names():
    return list(get_catalog().keys())

def format_text()->str:
    files=get_catalog().values()
    if not files:
        return "当前知识库中还没有任何文件，请先上传文档"
    lines=[f"当前知识库中共有{len(files)}个文件:"]
    for i,f in enumerate(files,start=1):
        suffix=f"({f.chunks}个片段)" if f.chunks else ""
        lines.append(f"{i}. {f.name}{suffix}")
    return "\n".join(lines)