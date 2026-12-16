"""
BM25 关键词检索器模块

职责：基于 BM25 算法进行关键词检索，补充向量检索的关键词匹配能力。
依赖：rank-bm25

使用方式：
    from app.retrievers.bm25_retriever import BM25Retriever
    retriever = BM25Retriever.from_documents(documents)
    docs = retriever.invoke("用户提问")

设计说明：
    继承 LangChain BaseRetriever，便于与 EnsembleRetriever 等组件组合。
    使用 rank_bm25.BM25Okapi 算法，对中文文本做简单的字符级分词
    （jieba 分词效果更好但增加依赖，阶段2 先用字符切分，后续可升级）。
"""

import re
from typing import List, Optional
import jieba

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from app.config.settings import DEFAULT_TOP_K


def _tokenize_zh(text: str) -> List[str]:
    """
    中文文本分词（使用 jieba）

    Args:
        text: 待分词的中文文本

    Returns:
        List[str]: 分词后的 token 列表
    """
    # 先用 jieba 分词
    tokens = jieba.lcut(text)

    # 处理英文和数字（小写化）
    result = []
    for token in tokens:
        # 如果是纯中文，保留
        if re.match(r"[\u4e00-\u9fff]+", token):
            result.append(token)
        else:
            # 英文/数字/混合，提取字母数字部分
            parts = re.findall(r"[a-zA-Z0-9]+", token)
            result.extend([p.lower() for p in parts])

    # 过滤空字符串
    return [t for t in result if t]

class BM25Retriever(BaseRetriever):
    """
    BM25 关键词检索器（继承 LangChain BaseRetriever）

    使用 rank_bm25.BM25Okapi 算法，支持中文分词（字符级）。
    可直接传入 EnsembleRetriever 进行混合检索。
    """
    # BaseRetriever 的字段需声明为 pydantic 字段
    documents: List[Document] = []
    top_k: int = DEFAULT_TOP_K
    # 私有字段（以下划线开头，pydantic 默认允许）
    _tokenized_docs: list = None
    _bm25: object = None

    def __init__(self,documents:List[Document],top_k:int=DEFAULT_TOP_K,**kwargs):
        """
        初始化 BM25 检索器

        Args:
            documents: 知识库文档列表（chunk 列表）
            top_k: 检索返回的 chunk 数量，默认 5

        Raises:
            ValueError: 当 documents 为空时抛出
        """
        if not documents:
            raise ValueError("documents不能为空列表")

        super().__init__(documents=documents,top_k=top_k,**kwargs)

        from rank_bm25 import BM25Okapi
        self._tokenized_docs:List[List[str]]=[_tokenize_zh(doc.page_content) for doc in documents]
        self._bm25:BM25Okapi= BM25Okapi(self._tokenized_docs)

    def _get_relevant_documents(self,query:str,*,run_manager:CallbackManagerForRetrieverRun)->List[Document]:
        """
        BaseRetriever 抽象方法实现：检索相关文档

        Args:
            query: 用户提问
            run_manager: 回调管理器（LangChain 内部使用）

        Returns:
            List[Document]: 检索到的相关文档片段，按 BM25 分数降序排列
        """
        import numpy as np
        #对查询分词
        query_tokens=_tokenize_zh(query)
        #计算BM25分数
        scores:List[float]=self._bm25.get_scores(query_tokens)
        #按分数降序取top_k且过滤掉分数为0的,返回分数最大的几个索引值
        top_indices=np.argsort(scores)[::-1][:self.top_k]

        result=[]
        for idx in top_indices:
            if scores[idx]>0:
                result.append(self.documents[idx])
        return result

    def retrieve(self,query:str,top_k:Optional[int]=None)->List[Document]:
        """
        便捷检索方法（非 BaseRetriever 标准接口，便于直接调用）

        Args:
            query: 用户提问
            top_k: 本次检索返回的 chunk 数量，若为 None 则使用初始化时的 top_k

        Returns:
            List[Document]: 检索到的相关文档片段
        """
        import numpy as np

        k=top_k if top_k is not None else self.top_k
        query_tokens=_tokenize_zh(query)
        scores=self._bm25.get_scores(query_tokens)
        top_indices=np.argsort(scores)[::-1][:k]

        result=[]
        for idx in top_indices:
            if scores[idx]>0:
                result.append(self.documents[idx])

        return result

    def retrieve_with_scores(self,query:str,top_k:Optional[int]=None)->List[tuple]:
        """
        BM25 检索（带分数）

        Args:
            query: 用户提问
            top_k: 本次检索返回的 chunk 数量

        Returns:
            List[tuple]: (Document, score) 列表，按分数降序排列
        """
        import numpy as np
        k=top_k if top_k is not None else self.top_k
        query_tokens=_tokenize_zh(query)
        scores=self._bm25.get_scores(query_tokens)
        top_indices=np.argsort(scores)[::-1][:k]

        result=[]
        for idx in top_indices:
            if scores[idx]>0:
                result.append((self.documents[idx],float(scores[idx])))

        return result

    @classmethod
    def from_documents(cls,documents:List[Document],top_k:int=DEFAULT_TOP_K)->"BM25Retriever":
        """
        从文档列表创建 BM25 检索器（类方法，便于链式调用）

        Args:
            documents: 知识库文档列表
            top_k: 检索返回的 chunk 数量

        Returns:
            BM25Retriever: 检索器实例
        """
        return cls(documents=documents,top_k=top_k)
