"""
配置管理模块

职责：集中管理所有配置项，通过环境变量加载，提供全局访问。
设计原则：所有模块不直接读环境变量，统一通过 settings 获取配置。

核心内容：
    - 加载 .env 文件
    - 暴露 DashScope、Ollama、Tavily、LangSmith、路径等配置
    - 提供 get_llm()、get_embedding()等工厂函数
"""
import os
from pathlib import Path
from typing import Optional

import streamlit
from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from pydantic import SecretStr

# ========================================
# 1、加载 .env 文件
# ========================================
PROJECT_ROOT=Path(__file__).resolve().parent.parent.parent
ENV_FILE=PROJECT_ROOT / ".env"
if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE,override=True)

DASHSCOPE_API_KEY=os.getenv("DASHSCOPE_API_KEY")
DASHSCOPE_BASE_URL=os.getenv("DASHSCOPE_BASE_URL","https://dashscope.aliyuncs.com/compatible-mode/v1")
OLLAMA_BASE_URL= os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEEPSEEK_BASE_URL=os.getenv("DEEPSEEK_BASE_URL","https://api.deepseek.com")
DEEPSEEK_API_KEY=os.getenv("DEEPSEEK_API_KEY")
OPENROUTER_API_KEY=os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL=os.getenv("OPENROUTER_BASE_URL","https://openrouter.ai/api/v1/chat/completions")

MODEL_OPTIONS={
    "dashscope":["qwen3.5-plus","qwen3.7-flash"],
    "deepseek":["deepseek-flash","deepseek-v4-pro"],
    "ollama":["qwen3:8b"],
    "openrouter":["google/gemma-4-31b-it:free","nvidia/nemotron-3.5-super-vl:free"]
}
EMBEDDING_OPTIONS={
    "dashscope":["text-embedding-v4","qwen3.7-text-embedding"],
    "openrouter":["nvidia/nemotron-3.5-embed-8b:free","nvidia/nemotron-3.5-embed-1b:free"]
}
RERANK_OPTIONS={
    "dashscope":["qwen3-rerank","gte-rerank-v2"]
}

TAVILY_API_KEY= os.getenv("TAVILY_API_KEY")

# ========================================
# 6、项目路径配置
# ========================================
DATA_DIR = PROJECT_ROOT / "data"
KB_UPLOAD_DIR= DATA_DIR / "uploads"
KB_VECTOR_DIR= DATA_DIR / "vector_db"
SESSION_DIR= DATA_DIR / "sessions"
LOG_DIR= DATA_DIR / "logs"

# ========================================
# 7、默认检索参数
# ========================================
DEFAULT_TOP_K: int = 5           # 向量检索返回的 chunk 数量
DEFAULT_CHUNK_SIZE: int = 500    # 文本切分 chunk 大小
DEFAULT_CHUNK_OVERLAP: int = 50  # 文本切分重叠字符数

GRADE_OPTIONS=["llm","rule"]
GRADE_MODE = "llm"
DEFAULT_COLLECTION = "knowledge_base"
DEFAULT_RETRIEVE_TOP_K = 5

LLM_MAX_RETRIES = 4       # 最大重试次数
LLM_RETRY_INTERVAL = 8    # 每次重试间隔（秒）

# 日志保留天数（超过自动清理）
LOG_KEEP_DAYS = 1

def get_llm(temperature:Optional[float]=None)->BaseChatModel:
    """
    获取 LLM 实例的工厂函数


    Returns:
        BaseChatModel: LangChain 对话模型实例

    Raises:
        ValueError: 当 provider 不支持或缺少 API Key 时抛出
    """
    from langchain_openai import ChatOpenAI
    provider=streamlit.session_state["llm_provider"]
    if provider=='dashscope':
        if not DASHSCOPE_API_KEY:
            raise ValueError("DASHSCOPE_API_KEY未配置，请检查.env文件")
        return ChatOpenAI(
            api_key=SecretStr(DASHSCOPE_API_KEY),
            base_url=DASHSCOPE_BASE_URL,
            model=streamlit.session_state["llm_model"],
            temperature=temperature or 0.7,
            # 自动重试 429 错误：DashScope qwen3.5-plus 有 limit_burst_rate 限制
            # 详见 bug_docs/BUG-002_dashscope_rate_limit_429.md
            max_retries=3,
            timeout=120,
        )
    elif provider=="ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            base_url=OLLAMA_BASE_URL,
            model=streamlit.session_state["llm_model"],
            temperature=temperature or 0.7
        )
    elif provider=="deepseek":
        if not DEEPSEEK_API_KEY:
            raise ValueError("DEEPSEEK_API_KEY未配置，请检查.env文件")
        return ChatOpenAI(
            api_key=SecretStr(DEEPSEEK_API_KEY),
            base_url=DEEPSEEK_BASE_URL,
            model=streamlit.session_state["llm_model"],
            temperature=temperature or 0.7,
            max_retries=3,
            timeout=120,
        )
    elif provider=="openrouter":
        if not OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY未配置，请检查.env文件")
        return ChatOpenAI(
            api_key=SecretStr(OPENROUTER_API_KEY),
            base_url=OPENROUTER_BASE_URL,
            model=streamlit.session_state["llm_model"],
            temperature=temperature or 0.7,
            max_retries=3,
            timeout=120,
        )
    else:
        raise ValueError(f"不支持的LLM Provider:{provider}")

def get_embedding()->Embeddings:
    """
    获取 Embedding 实例的工厂函数

    Returns:
        Embeddings: LangChain Embedding 实例

    Raises:
        ValueError: 当 provider 不支持或缺少 API Key 时抛出
    """
    from langchain_openai import OpenAIEmbeddings
    provider=streamlit.session_state["embed_provider"]
    if provider == "dashscope":
        if not DASHSCOPE_API_KEY:
            raise ValueError("DASHSCOPE_API_KEY 未配置，请检查 .env 文件")
        return OpenAIEmbeddings(
            api_key=SecretStr(DASHSCOPE_API_KEY),
            base_url=DASHSCOPE_BASE_URL,
            model=streamlit.session_state["embed_model"],
            # 禁用 tiktoken 分词：DashScope 兼容模式只接受字符串输入，
            # 而 OpenAIEmbeddings 默认会用 tiktoken 分词后发送 token 列表，导致 400 错误
            # 也可直接使用DashscopeEmbeddings
            check_embedding_ctx_length=False,#禁用 tiktoken 分词和上下文长度检查
        )
    elif provider == "ollama":
        from langchain_ollama import OllamaEmbeddings
        return OllamaEmbeddings(
            base_url=OLLAMA_BASE_URL,
            model=streamlit.session_state["embed_model"]
        )
    elif provider == "openrouter":
        return OpenAIEmbeddings(
            api_key=SecretStr(OPENROUTER_API_KEY),
            base_url=OPENROUTER_BASE_URL,
            model=streamlit.session_state["embed_model"],
        )
    else:
        raise ValueError(f"不支持的 Embedding provider: {provider}")