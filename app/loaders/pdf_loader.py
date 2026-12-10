"""
PDF 文档加载器

职责：使用 PyPDFLoader 加载 PDF 文件，保留页码信息。
依赖：pypdf
"""

import os
from typing import List

from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader

from app.loaders.base_loader import BaseLoader

class PDFLoader(BaseLoader):
    """PDF 文档加载器"""

    def load(self,file_path:str) ->List[Document]:
        """
        加载 PDF 文档

        Args:
            file_path: PDF 文件路径

        Returns:
            List[Document]: 每页作为一个 Document，metadata 中包含 page 页码和 source 文件名

        Raises:
            FileNotFoundError: 文件不存在时抛出
        """
        # 校验文件存在性
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF 文件不存在: {file_path}")

        # 使用 LangChain PyPDFLoader 加载
        # 一个PDF文件多个Document,一页一个Document
        loader = PyPDFLoader(file_path)
        documents = loader.load()

        # 补充 metadata：添加文件名（便于后续来源标注）
        file_name = os.path.basename(file_path)
        for doc in documents:
            doc.metadata["source"] = file_name
            doc.metadata["file_path"] = file_path

        return documents
"""有几页就有几个Document
[
    Document(
        metadata={
            'producer': 'macOS Version 26.1 (Build 25B78) Quartz PDFContext, AppendMode 1.1',
            'creator': 'LaTeX with hyperref package',
            'creationdate': "D:20170622184608Z00'00'",
            'author': '',
            'subject': '',
            'trapped': '/False',
            'title': '',
            'moddate': "D:20260423033742Z00'00'",
            'ptex.fullbanner': 'This is pdfTeX, Version 3.14159265-2.6-1.40.17 (TeX Live 2016) kpathsea version 6.2.2',
            'keywords': '',
            'source': 'test.pdf',
            'total_pages': 3,
            'page': 0,-----------------------不一样，0，1，2
            'page_label': '1',-------------------------不一样，1，2，3
            'file_path': './Test/test.pdf'
        },
        page_content=""
]
"""
if __name__=="__main__":
    pl=PDFLoader()
    documents=pl.load("./Test/test.pdf")
    from rich import print as rprint
    rprint(documents)