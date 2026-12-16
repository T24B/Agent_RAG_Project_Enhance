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

from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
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

# 默认检索策略：vector / hybrid / rerank / full
# hybrid = 语义 + BM25 关键词融合，召回最好，作为默认；
# 如果觉得每次检索偏慢（BM25 每次都要重建索引），改成 "vector"。
DEFAULT_RETRIEVE_STRATEGY = "hybrid"

DEFAULT_COLLECTION = "knowledge_base"

LLM_MAX_RETRIES = 4       # 最大重试次数
LLM_RETRY_INTERVAL = 8    # 每次重试间隔（秒）

# 日志保留天数（超过自动清理）
LOG_KEEP_DAYS = 1

_LLM_CACHE:dict[tuple,BaseChatModel]={}
_EMBED_CACHE:dict[tuple,Embeddings]={}

# settings.py，_current 初始化时直接用选项字典的首项播种
# 企业化改造（前后端分离）：原实现为 None，靠 Streamlit session_state 双路同步注入。
# 现改为：启动即用字典首项播种，前端可通过 /api/v1/settings/model-config 覆盖。
_current={
    "llm_provider": next(iter(MODEL_OPTIONS), "dashscope"),
    "llm_model":    next(iter(MODEL_OPTIONS.values()), [""])[0],
    "embed_provider": next(iter(EMBEDDING_OPTIONS), "dashscope"),
    "embed_model":    next(iter(EMBEDDING_OPTIONS.values()), [""])[0],
    "rerank_provider": next(iter(RERANK_OPTIONS), "dashscope"),
    "rerank_model":    next(iter(RERANK_OPTIONS.values()), [""])[0],
}

def get_model_config() -> dict:
    """返回当前全局模型配置的副本（API 层读取用，不暴露内部引用）。"""
    return dict(_current)

def get_rerank_config() -> tuple[str, str]:
    """返回 (rerank_provider, rerank_model)，供 Reranker 在非 Streamlit 环境下取默认。"""
    return _current.get("rerank_provider", "dashscope"), _current.get("rerank_model", "")

def set_model_config(*,llm_provider=None,llm_model=None,embed_provider=None,embed_model=None,rerank_provider=None,rerank_model=None):
    for k,v in dict(llm_provider=llm_provider,llm_model=llm_model,embed_provider=embed_provider,embed_model=embed_model,rerank_provider=rerank_provider,rerank_model=rerank_model).items():
        if v is not None:
            _current[k]=v

def _build_llm(provider,model,temp):
    if provider=='dashscope':
        if not DASHSCOPE_API_KEY:
            raise ValueError("DASHSCOPE_API_KEY未配置，请检查.env文件")
        return ChatOpenAI(
            api_key=SecretStr(DASHSCOPE_API_KEY),
            base_url=DASHSCOPE_BASE_URL,
            model=model,
            temperature=temp,
            # 自动重试 429 错误：DashScope qwen3.5-plus 有 limit_burst_rate 限制
            # 详见 bug_docs/BUG-002_dashscope_rate_limit_429.md
            max_retries=3,
            timeout=120,
        )
    elif provider=="ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            base_url=OLLAMA_BASE_URL,
            model=model,
            temperature=temp
        )
    elif provider=="deepseek":
        if not DEEPSEEK_API_KEY:
            raise ValueError("DEEPSEEK_API_KEY未配置，请检查.env文件")
        return ChatOpenAI(
            api_key=SecretStr(DEEPSEEK_API_KEY),
            base_url=DEEPSEEK_BASE_URL,
            model=model,
            temperature=temp,
            max_retries=3,
            timeout=120,
        )
    elif provider=="openrouter":
        if not OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY未配置，请检查.env文件")
        return ChatOpenAI(
            api_key=SecretStr(OPENROUTER_API_KEY),
            base_url=OPENROUTER_BASE_URL,
            model=model,
            temperature=temp,
            max_retries=3,
            timeout=120,
        )
    else:
        raise ValueError(f"不支持的LLM Provider:{provider}")

def get_llm(llm_model:str="",llm_provider:str|None=None,temperature:Optional[float]=None)->BaseChatModel:
    """
    获取 LLM 实例的工厂函数
    Returns:
        BaseChatModel: LangChain 对话模型实例

    Raises:
        ValueError: 当 provider 不支持或缺少 API Key 时抛出
    """
    provider=llm_provider or _current["llm_provider"]
    model=llm_model or _current["llm_model"]
    temp=0.7 if temperature is None else temperature
    key=(provider,model,temp)
    if key not in _LLM_CACHE:
        _LLM_CACHE[key]=_build_llm(provider,model,temp)
    return _LLM_CACHE[key]

def _build_embedding(provider,model):
    if provider == "dashscope":
        if not DASHSCOPE_API_KEY:
            raise ValueError("DASHSCOPE_API_KEY 未配置，请检查 .env 文件")
        return OpenAIEmbeddings(
            api_key=SecretStr(DASHSCOPE_API_KEY),
            base_url=DASHSCOPE_BASE_URL,
            model=model,
            # 禁用 tiktoken 分词：DashScope 兼容模式只接受字符串输入，
            # 而 OpenAIEmbeddings 默认会用 tiktoken 分词后发送 token 列表，导致 400 错误
            # 也可直接使用DashscopeEmbeddings
            check_embedding_ctx_length=False,#禁用 tiktoken 分词和上下文长度检查
        )
    elif provider == "ollama":
        from langchain_ollama import OllamaEmbeddings
        return OllamaEmbeddings(
            base_url=OLLAMA_BASE_URL,
            model=model
        )
    elif provider == "openrouter":
        return OpenAIEmbeddings(
            api_key=SecretStr(OPENROUTER_API_KEY),
            base_url=OPENROUTER_BASE_URL,
            model=model,
        )
    else:
        raise ValueError(f"不支持的 Embedding provider: {provider}")

def get_embedding(embed_model:str="",embed_provider:str|None=None)->Embeddings:
    """
    获取 Embedding 实例的工厂函数

    Returns:
        Embeddings: LangChain Embedding 实例

    Raises:
        ValueError: 当 provider 不支持或缺少 API Key 时抛出
    """
    provider=embed_provider or _current["embed_provider"]
    model=embed_model or _current["embed_model"]
    key=(provider,model)
    if key not in _EMBED_CACHE:
        _EMBED_CACHE[key]=_build_embedding(provider,model)
    return _EMBED_CACHE[key]
