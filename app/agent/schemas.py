from typing import Literal

from pydantic import BaseModel, Field


class RouteDecision(BaseModel):
    route:Literal["list","retrieve","search","direct"]=Field(description="list=查文件清单;retrieve=查知识库内容;search=实时信息联网;direct=常识直答")
    reason:str=Field(default="",description="一句话路由理由")

class GradeDecision(BaseModel):
    sufficient:bool=Field(description="检索片段是否足以回答问题")
    reason:str=Field(default="",description="一句话判断理由")