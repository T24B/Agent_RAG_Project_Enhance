from typing import Literal

from pydantic import BaseModel, Field


class RouteDecision(BaseModel):
    route:Literal["list","retrieve","search","direct"]=Field(description="list=查文件清单;retrieve=查知识库内容;search=实时信息联网;direct")