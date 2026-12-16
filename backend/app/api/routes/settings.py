"""
模型设置路由

- 可选模型清单：MODEL_OPTIONS / EMBEDDING_OPTIONS / RERANK_OPTIONS
- 切换即写回 settings.set_model_config，节点调用时取最新配置，
  无需重建 Agent 图。
"""
from fastapi import APIRouter

from app.api.exceptions import BizException
from app.api.schemas import ModelConfig, ModelOptionsResponse
from app.config.logger import get_logger
from app.config.settings import (
    EMBEDDING_OPTIONS,
    MODEL_OPTIONS,
    RERANK_OPTIONS,
    get_model_config,
    set_model_config,
)

logger = get_logger("api.routes.settings")
router = APIRouter(prefix="/settings", tags=["settings"])

# provider/model 分组 → 可选清单（用于入口校验，防止写入无效配置）
_OPTION_GROUPS = {
    "llm": MODEL_OPTIONS,
    "embed": EMBEDDING_OPTIONS,
    "rerank": RERANK_OPTIONS,
}

_MODEL_LABELS = {"llm": "LLM", "embed": "Embedding", "rerank": "Rerank"}


@router.get("/model-options", response_model=ModelOptionsResponse, summary="可选模型清单")
def model_options():
    return ModelOptionsResponse(llm=MODEL_OPTIONS, embedding=EMBEDDING_OPTIONS, rerank=RERANK_OPTIONS)


@router.get("/model-config", response_model=ModelConfig, summary="当前模型配置")
def current_config():
    cfg = get_model_config()
    return ModelConfig(**cfg)


@router.put("/model-config", response_model=ModelConfig, summary="更新模型配置")
def update_config(payload: ModelConfig):
    # 合并当前配置（未传字段沿用旧值），再整组校验 provider/model 合法性
    merged = {**get_model_config(), **{k: v for k, v in payload.model_dump().items() if v is not None}}
    for prefix, options in _OPTION_GROUPS.items():
        label = _MODEL_LABELS[prefix]
        provider = merged.get(f"{prefix}_provider")
        model = merged.get(f"{prefix}_model")
        if provider not in options:
            raise BizException(400, f"不支持的 {label} 提供商", detail=f"provider={provider!r}")
        if model not in options[provider]:
            raise BizException(
                400,
                f"{label} 模型不可用",
                detail=f"provider={provider}, model={model!r}",
            )

    set_model_config(
        llm_provider=merged.get("llm_provider"),
        llm_model=merged.get("llm_model"),
        embed_provider=merged.get("embed_provider"),
        embed_model=merged.get("embed_model"),
        rerank_provider=merged.get("rerank_provider"),
        rerank_model=merged.get("rerank_model"),
    )
    logger.info(f"模型配置已更新: {get_model_config()}")
    return ModelConfig(**get_model_config())
