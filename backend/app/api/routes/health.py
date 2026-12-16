"""
健康检查（企业化新增）：供负载均衡 / 探针使用。
只回存活状态，不做重型检查（向量库/LLM 可用性另由业务接口暴露）。
"""
from fastapi import APIRouter

from app.api.schemas import HealthResponse

router = APIRouter(tags=["health"])

@router.get("/health", response_model=HealthResponse, summary="健康检查")
def health():
    return HealthResponse()