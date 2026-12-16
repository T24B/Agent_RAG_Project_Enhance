"""
FastAPI 应用入口

职责：
- lifespan：进程启动时编译一次 Agent 图挂到 app.state（等价原 Streamlit
  的 @st.cache_resource 单例），调试模式下不阻塞无 Key 环境导入；
- 中间件：CORS（允许 Vue 开发服务器跨域）、请求日志耗时；
- 异常：统一渲染为 {code, msg, data, detail?} 信封；
- 路由：全部挂在 /api/v1 下，根路径仅健康检查别名。

图流程逻辑（app/agent）未做任何改动，此文件只是 HTTP 适配层。
"""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.exceptions import BizException
from app.api.routes import chat, health, knowledge, sessions, settings as settings_routes
from app.config.logger import get_logger

logger = get_logger("main")

API_PREFIX = "/api/v1"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 构建 Agent 图（失败不阻断进程：健康检查仍应可达，无 Key 时由业务接口报错）
    try:
        from app.agent.graph import build_agent

        app.state.agent = build_agent()
        logger.info("Agent 图已编译并挂载到 app.state")
    except Exception as e:
        app.state.agent = None
        logger.error(f"Agent 图构建失败（服务降级，业务接口将返回 502）: {type(e).__name__}: {e}")
    yield
    logger.info("服务关闭")


def _envelope(status_code: int, message: str, detail: str | None = None):
    body: dict = {"code": status_code, "msg": message}
    if detail:
        body["detail"] = detail
    return JSONResponse(status_code=status_code, content=body)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Agent RAG 后端",
        description="基于 LangGraph 四车道状态机的企业知识库问答服务（前后端分离）",
        version="1.0.0",
        lifespan=lifespan,
    )

    # ---------- CORS：开发期允许 Vite（5173）；生产由同源网关代理时亦无害 ----------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        elapsed_ms = (time.time() - start) * 1000
        logger.info(
            f"{request.method} {request.url.path} -> {response.status_code} ({elapsed_ms:.0f}ms)"
        )
        return response

    # ---------- 统一异常信封 ----------
    @app.exception_handler(BizException)
    async def handle_biz(_request: Request, exc: BizException):
        return _envelope(exc.status_code, exc.message, detail=exc.detail)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_request: Request, exc: RequestValidationError):
        # exc.errors() 可能含非 JSON 原生类型（如 ValueError），用 jsonable_encoder 兜底
        return _envelope(422, "请求参数校验失败", detail=jsonable_encoder(exc.errors()))

    @app.exception_handler(Exception)
    async def handle_unexpected(_request: Request, exc: Exception):
        logger.exception(f"未捕获异常: {type(exc).__name__}: {exc}")
        # 生产接口不向客户端泄露异常类型/堆栈，详情只进服务端日志
        return _envelope(500, "服务器内部错误")

    # ---------- 路由 ----------
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(chat.router, prefix=API_PREFIX)
    app.include_router(sessions.router, prefix=API_PREFIX)
    app.include_router(knowledge.router, prefix=API_PREFIX)
    app.include_router(settings_routes.router, prefix=API_PREFIX)

    # 根路径别名：探针常用 /health
    @app.get("/health", include_in_schema=False)
    def root_health():
        return {"status": "ok", "docs": "/docs", "api_prefix": API_PREFIX}

    return app


app = create_app()