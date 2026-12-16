"""API 层（企业化新增）：FastAPI 路由、请求/响应模型、依赖注入。

分层：HTTP 入口只负责参数校验与响应塑形，业务逻辑仍在
app/services / app/agent / app/retrievers，本层不写业务规则。
"""
