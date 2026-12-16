"""
后端启动入口

用法：
    python main.py                 # 默认 127.0.0.1:8000
    uvicorn app.main:app --reload  # 开发热重载（等价）
"""
import os

def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=_env_bool("RELOAD", False),
    )
