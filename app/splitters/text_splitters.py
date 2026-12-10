"""
文本切分策略模块

职责：将长文档切分为语义完整的 chunk。

核心策略：
    1. RecursiveCharacterTextSplitter：通用递归字符切分（默认）
    2. MarkdownHeaderTextSplitter + RecursiveCharacterTextSplitter：按 Markdown 标题切分后再递归切分

默认参数：
    - chunk_size=500：每个 chunk 最大 500 字符
    - chunk_overlap=50：chunk 之间重叠 50 字符，保留上下文
"""

from typing import List

from langchain_core.documents import Document

from langchain_text_splitters import RecursiveCharacterTextSplitter,MarkdownHeaderTextSplitter
from rich import print as rprint

from app.config.settings import DEFAULT_CHUNK_SIZE, DEFAULT_CHUNK_OVERLAP

def split_text(
        documents:List[Document],
        chunk_size:int=DEFAULT_CHUNK_SIZE,
        chunk_overlap:int=DEFAULT_CHUNK_OVERLAP
)->List[Document]:
    """
    通用递归字符切分

    Args:
        documents: 待切分的文档列表
        chunk_size: 每个 chunk 的最大字符数
        chunk_overlap: chunk 之间的重叠字符数

    Returns:
        List[Document]: 切分后的 chunk 列表
    """
    # 使用递归字符切分器，按 ["\n\n", "\n", " ", ""] 优先级切分，保留语义
    splitter=RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", " ", ""],
    )
    return splitter.split_documents(documents)

def split_markdown(
        documents: List[Document],
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
)->List[Document]:
    """
    按 Markdown 标题层级切分，再对每个章节递归切分

    Args:
        documents: 待切分的 Markdown 文档列表
        chunk_size: 每个 chunk 的最大字符数
        chunk_overlap: chunk 之间的重叠字符数

    Returns:
        List[Document]: 切分后的 chunk 列表，metadata 中包含 Header 1/2/3 层级信息

    Note:
        MarkdownHeaderTextSplitter 的输入是纯文本（md 文件内容），
        因此对每个 Document 提取 page_content 进行切分，
        再将 metadata 合并回切分后的子 chunk。
    """
    headers_to_split_on = [
        ("#", "Header 1"),
        ("##", "Header 2"),
        ("###", "Header 3"),
    ]
    md_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=headers_to_split_on)

    # 用于对每个章节进行二次切分的递归切分器
    char_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", " ", ""],
    )

    all_chunks: List[Document] = []

    for doc in documents:
        md_chunks=md_splitter.split_text(doc.page_content)

        # 对每个标题章节做二次字符切分，并合并原始 metadata
        for md_chunk in md_chunks:
            #二次切分
            sub_chunks=char_splitter.split_documents([md_chunk])
            for sub_chunk in sub_chunks:
                sub_chunk.metadata.update(
                    {
                        k:v for k,v in doc.metadata.items() if k not in sub_chunk.metadata
                    }
                )
            all_chunks.extend(sub_chunks)

    return all_chunks
#md_chunks
"""
md_chunks:
[
    Document(
        metadata={
            'Header 1': 'Python 中的类型提示：从入门到精通',
            'Header 2': '引言'
        },
        page_content='Python 
作为一种动态类型语言，在带来灵活性的同时也让大型项目的维护变得困难。自从 Python
3.5 引入类型提示（Type Hints）以来，这一特性已经逐渐成为现代 Python 
开发中不可或缺的一部分。本文将带你系统性地了解 Python 
类型提示的方方面面，从基础语法到高级特性，再到实际应用场景。'
    ),
    Document(
        metadata={
            'Header 1': 'Python 中的类型提示：从入门到精通',
            'Header 2': '一、类型提示的基础知识',
            'Header 3': '1.1 为什么需要类型提示？'
        },
        page_content='在 Python 
的早期版本中，变量的类型是在运行时动态确定的，这虽然方便但也带来了不少问题：  
\n- **代码可读性差**：阅读代码时很难快速理解函数期望什么类型的参数\n- **IDE 
支持有限**：缺少类型信息导致代码补全和重构功能受限\n- **潜在 bug 
难发现**：类型错误可能到运行时才暴露  \n类型提示就是为了解决这些问题而生的。'
    ),
    Document(
        metadata={
            'Header 1': 'Python 中的类型提示：从入门到精通',
            'Header 2': '一、类型提示的基础知识',
            'Header 3': '1.2 基本语法'
        },
        page_content='类型提示的语法非常直观，主要使用冒号和方括号来标注类型： 
\n```python\n# 基础类型标注\ndef greet(name: str) -> str:\nreturn f"Hello, 
{name}"\n\ndef add(a: int, b: int) -> int:\nreturn a + b\n\n# 可选参数\ndef 
say_hello(name: str, age: int = 18) -> str:\nreturn f"{name} is {age} years 
old"'
    )
]
"""
#sub_chunks将md_chunks里的page_content进一步切分，metadata是一样的

if __name__ == '__main__':
    from app.loaders.markdown_loader import MarkdownLoader
    ml=MarkdownLoader()
    documents=ml.load("../loaders/Test/test.md")
    splitted_documents=split_markdown(documents)
