import re
from typing import Literal

from app.agent.schemas import RouteDecision
from app.config import get_logger
from app.config.prompt import JUDGE_PROMPT
from app.config.settings import get_llm

logger=get_logger("services.router")

Route=Literal["list","retrieve","search","direct"]
_RULE_LIST = [
    r"(知识库|资料库|文档库|库里|库中|已上传|上传的|导入的).{0,6}?(有哪些|有什么|都有哪些|包含哪些|存了|多少个|清单|目录)",
    r"(有哪些|有什么|列出|列一下|看看|看一下|清单).{0,8}?(文件|文档|资料)",
    r"(上传|导入)了?.{0,4}?(哪些|什么).{0,4}?(文件|文档|资料)",
]
_RULE_LIST_RE=[re.compile(p) for p in _RULE_LIST]

def is_list_files_query(question:str)->bool:
    """判断question是否有列出文件的意图"""
    q=re.sub(r"[\s？?。！!，,、；;:：（）()\[\]【】]","",question.lower())
    if re.search(r"(有没有|是否存在|是否包含).*(关于|有关)",q):
        return False
    return any(p.search(q) for p in _RULE_LIST_RE)

def decide_route(question:str,chat_history)->Route:
    if is_list_files_query(question):
        logger.info("规则命中清单类问题->list")
        return "list"
    llm=get_llm(temperature=0)
    structured=llm.with_structured_output(RouteDecision,method="function_calling")
    try:
        decision:RouteDecision=structured.invoke(JUDGE_PROMPT.format(question=question,chat_history=chat_history))
        logger.info(f"LLM路由:{decision.route}({decision.reason})")
        return decision.route
    except Exception as e:
        if "429" in str(e):
            raise RuntimeError("该LLM模型限流请切换其他模型...") from e
        logger.warning(f"结构化路由失败，降级为retrieve:{e}")
        return "retrieve"