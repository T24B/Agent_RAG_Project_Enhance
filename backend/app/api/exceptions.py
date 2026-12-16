"""
统一异常

业务代码抛 BizException，main.py 注册处理器渲染为
{code, msg, data, detail?} 信封；未捕获异常统一 500 且不泄露堆栈。
"""


class BizException(Exception):
    def __init__(self, status_code: int = 400, message: str = "biz error", detail: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.detail = detail