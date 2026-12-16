"""
API 请求/响应模型（企业化新增）。

原则：
- 出参不直接暴露内部 dataclass / LangChain 对象，统一在此塑形；
- 入参用 pydantic 校验长度与枚举，非法值在入口即 422。
"""
from typing import Any, List, Optional

from pydantic import BaseModel, Field, field_validator


# ===================== 通用 =====================

class ApiResponse(BaseModel):
    """错误响应信封（4xx/5xx）：code 为 HTTP 状态码，msg 人读信息，data 为空。"""

    code: int = 0
    msg: str = "ok"
    data: Optional[Any] = None


# ===================== 对话 =====================

class ChatRequest(BaseModel):
    question: str = Field(..., description="用户问题")
    thread_id: Optional[str] = Field(None, max_length=128, description="会话 ID，不传则新建")

    @field_validator("question")
    @classmethod
    def _strip_question(cls,v:str)->str:
        v=v.strip()
        if not v:
            raise ValueError("问题不能为空")
        if len(v)>4000:
            raise ValueError("问题长度不能超过4000")
        return v

class SourceItem(BaseModel):
    index: int
    type: str  # knowledge_base | web
    source: Optional[str] = None  # 知识库文件名
    url: Optional[str] = None  # 网络来源 URL
    title: Optional[str] = None  # 网络来源标题
    rerank_score: Optional[float] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[SourceItem] = Field(default_factory=list)
    source_type: str = "direct"  # knowledge_base | web | mixed | direct
    thread_id: str


class ChatStreamEvent(BaseModel):
    """SSE 事件：type=node 表示图节点进度，type=done 表示最终结果，type=error 表示异常。"""

    type: str
    node: Optional[str] = None
    data: Optional[Any] = None


# ===================== 会话 =====================

class SessionSummary(BaseModel):
    thread_id: str
    title: str
    updated_at: float


class SessionDetail(BaseModel):
    thread_id: str
    messages: List[dict] = Field(default_factory=list)


# ===================== 知识库 =====================

class KbFileItem(BaseModel):
    source: str  # 向量库中的 source 标识（完整路径或文件名）
    name: str  # 展示文件名
    chunks: int


class KbStatsResponse(BaseModel):
    total_chunks: int
    files: List[KbFileItem]


class UploadFileItem(BaseModel):
    name: str
    in_kb: bool
    ext: str = ""


class ImportRequest(BaseModel):
    names: List[str] = Field(..., min_length=1, description="要导入的 uploads 文件名列表")


class ImportResult(BaseModel):
    imported: List[dict]  # [{"name": ..., "chunks": ...}]
    skipped: List[str]
    failed: List[dict]  # [{"name": ..., "error": ...}]


class RebuildResult(BaseModel):
    success_count: int
    total_chunks: int


class DeleteResult(BaseModel):
    deleted_chunks: int


# ===================== 模型配置 =====================

class ModelOptionsResponse(BaseModel):
    llm: dict  # provider -> [models]
    embedding: dict
    rerank: dict


class ModelConfig(BaseModel):
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    embed_provider: Optional[str] = None
    embed_model: Optional[str] = None
    rerank_provider: Optional[str] = None
    rerank_model: Optional[str] = None


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "agent-rag-backend"
    version: str = "1.0.0"
