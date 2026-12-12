import time
from typing import List
import json

import requests
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.agent.state import AgentState
from app.config import get_logger
from app.config.prompt import JUDGE_PROMPT, GRADE_SYSTEM_TEMPLATE, GRADE_USER_TEMPLATE, GENERATE_SYSTEM_TEMPLATE, \
    GENERATE_USER_TEMPLATE, GENERATE_DIRECT_TEMPLATE
from app.config.settings import get_llm, LLM_MAX_RETRIES, LLM_RETRY_INTERVAL, DEFAULT_COLLECTION, \
    DEFAULT_RETRIEVE_TOP_K, GRADE_MODE
from app.rag_pipeline import retrieve_with_strategy, STRATEGY_HYBRID
from app.tools.search_tool import format_search_results

logger = get_logger("agent.nodes")

def _invoke_chain_with_retry(chain,inputs:dict,node_name:str="")->str:
    """
    带重试的 LLM 调用包装函数

    当遇到 RateLimitError（429）或 APITimeoutError（超时）时，
    等待 LLM_RETRY_INTERVAL 秒后重试。最多重试 LLM_MAX_RETRIES 次。

    Args:
        chain: LangChain 链（prompt | llm | parser）
        inputs: 链的输入参数
        node_name: 调用节点名（用于日志标识）

    Returns:
        str: LLM 生成的文本

    Raises:
        Exception: 重试次数用尽后仍失败则抛出最后一次异常
    """
    last_exception=None
    for attempt in range(1,LLM_MAX_RETRIES+1):
        try:
            return chain.invoke(inputs)
        except Exception as e:
            last_exception=e
            error_type=type(e).__name__
            error_str=str(e)
            is_rate_limit="RateLimit" in error_type or "429" in error_str
            is_timeout="Timeout" in error_type or "timed out" in error_str
            if is_rate_limit or is_timeout:
                reason="速率限制 429" if is_rate_limit else "请求超时"
                logger.warning(f"[{node_name}]遇到{reason},第{attempt}/{LLM_MAX_RETRIES}次重试,等待{LLM_RETRY_INTERVAL}秒...")
                time.sleep(LLM_RETRY_INTERVAL)
            else:
                raise
    raise last_exception

def _format_documents_for_grade(documents:List[Document])->str:
    """
    将 Document 列表格式化为评估节点所需的文本

    Args:
        documents: 检索到的文档片段列表

    Returns:
        str: 格式化后的文档文本
    """
    if not documents:
        return "(未检索到任何文档)"
    formatted=[]
    for i,doc in enumerate(documents,start=1):
        formatted.append(f"[文档{i}]\n{doc.page_content}")
    return "\n\n".join(formatted)

# 规则判断模式的关键词匹配阈值
# 当问题关键词在文档中的匹配率低于此阈值时，判定为不相关，触发搜索兜底
KEYWORD_MATCH_THRESHOLD = 0.3
# 常见停用词（中文 + 英文），用于关键词提取时过滤
_STOP_WORDS = {
    "的", "是", "在", "哪", "什么", "怎么", "如何", "有", "和", "与", "及",
    "或", "了", "吗", "呢", "吧", "啊", "我", "你", "他", "她", "它", "们",
    "这", "那", "一", "个", "些", "多", "少", "大", "小", "新", "旧", "最",
    "更", "很", "太", "不", "没", "无", "可以", "能", "会", "要", "想",
    "需要", "请问", "请", "告诉", "知道", "了解", "年", "月", "日", "天",
    "the", "is", "are", "was", "were", "what", "how", "who", "when",
    "where", "why", "a", "an", "of", "in", "on", "at", "to", "for",
}

def _keyword_match_score(question:str,documents:List[Document])->float:
    """
    计算问题关键词在检索文档中的匹配率（用于规则判断模式）

    通过简单分词 + 停用词过滤提取问题关键词，
    然后检查关键词是否出现在文档内容中。

    Args:
        question: 用户问题
        documents: 检索到的文档片段列表

    Returns:
        float: 匹配率（0.0 ~ 1.0），1.0 表示所有关键词都在文档中找到
    """
    import jieba
    words=jieba.lcut(question)
    # 过滤停用词和长度为 1 的中文词
    logger.debug("_keyword_match_score函数")
    logger.debug(f"question:{question}")
    keywords=[w for w in words if w not in _STOP_WORDS and len(w)>1]
    logger.debug(f"keywords:{keywords}")
    if not keywords:
        return 0.0
    # 拼接所有文档内容（转小写便于匹配）
    doc_text=" ".join([doc.page_content for doc in documents]).lower()
    #计算匹配的关键词数
    matched=0
    for kw in keywords:
        if kw.lower() in doc_text:
            matched+=1
    return matched/len(keywords)


def _format_documents_for_context(documents:List[Document])->str:
    """
    将 Document 列表格式化为生成节点的上下文文本（含来源标注）

    Args:
        documents: 检索到的文档片段列表

    Returns:
        str: 格式化后的上下文文本
    """
    if not documents:
        return "(无相关上下文)"
    formatted=[]
    for i,doc in enumerate(documents,start=1):
        source=doc.metadata.get("source","未知来源")
        rerank_score=doc.metadata.get("rerank_score")
        tag=f"[来源{i}:{source}"
        if rerank_score is not None:
            tag+=f",rerank_score={rerank_score:.4f}"
        tag+="]"
        formatted.append(f"{tag}\n{doc.page_content}")
    return "\n\n".join(formatted)

def _format_chat_history(chat_history)->str:
    """
    格式化对话历史为文本（用于生成节点的 Prompt）

    Args:
        chat_history: 对话历史（BaseMessage 列表）

    Returns:
        str: 格式化后的对话历史文本
    """
    if not chat_history:
        return "(无对话历史)"
    formatted=[]
    for msg in chat_history[-6:]:
        role="用户" if isinstance(msg,HumanMessage) else "助手"
        formatted.append(f"{role}:{msg.content}")
    return "\n\n".join(formatted)

def _build_sources_from_documents(documents:List[Document])->List[dict]:
    """
    从 Document 列表构建来源信息列表

    Args:
        documents: 检索到的文档片段列表

    Returns:
        List[dict]: 来源信息列表，每个 dict 包含 source、rerank_score 等
    """
    sources = []
    seen = set()
    for doc in documents:
        source_name = doc.metadata.get("source", "未知来源")
        # 按 source 去重，避免同一文档产生多张相同来源卡片
        if source_name in seen:
            continue
        seen.add(source_name)
        source_info = {
            "source": source_name,
            "type": "knowledge_base",
        }
        if "rerank_score" in doc.metadata:
            source_info["rerank_score"] = doc.metadata["rerank_score"]
        sources.append(source_info)
    # 重新编号 index，保证连续
    for i, src in enumerate(sources, start=1):
        src["index"] = i
    return sources


def _build_sources_from_web(search_results:str)->List[dict]:
    """
    从网络搜索结果文本解析来源信息

    Args:
        search_results: 网络搜索结果文本（含 [来自网络] 标注）

    Returns:
        List[dict]: 来源信息列表，每个 dict 包含 type="web" 和原始文本片段
    """
    sources=[]
    parts=search_results.split("[来自网络")
    for i,part in enumerate(parts[1:],start=1):
        url_start=part.find("| http")
        url_end=part.find("]",url_start) if url_start!=-1 else -1
        url=part[url_start+2:url_end].strip() if url_start!=-1 and url_end!=-1 else ""
        sources.append({
            "index":i,
            "type":"web",
            "url":url
        })
    return sources

def judge_node(state:AgentState)->dict:
    question=state.get("question","")
    llm=get_llm(temperature=0)
    prompt=JUDGE_PROMPT.format(question=question)
    try:
        resp=llm.invoke(prompt)
        content=resp.content if hasattr(resp,"content") else str(resp)
        data=json.loads(content)
        route=data.get("route","direct")
    except Exception as e:
        if "429" in str(e):
            raise requests.HTTPError("该LLM模型限流请切换其他模型...")
        logger.warning(f"judge_node 解析失败，降级为 retrieve: {e}")
        route = "retrieve"
    if route not in ("direct","retrieve","search"):
        route="retrieve"
    logger.info(f"judge_node 路由结果: {route}")
    return {"route": route}

def retrieve_node(state:AgentState)->dict:
    """
    检索节点：从知识库检索相关文档

    使用阶段2 的混合检索策略（向量 + BM25 融合），兼顾语义匹配和关键词匹配。
    如果知识库为空或检索失败，返回空文档列表（由 grade_node 触发搜索兜底）。

    Args:
        state: 当前 Agent 状态

    Returns:
        Dict: 状态更新（documents 和 iteration 字段）
        documents:List[Document]
    """
    question=state["question"]
    iteration=state.get("iteration",0)
    logger.debug("进入retrieve_node")

    try:
        documents:List[Document]=retrieve_with_strategy(
            question=question,
            strategy=STRATEGY_HYBRID,
            top_k=DEFAULT_RETRIEVE_TOP_K,
            collection_name=DEFAULT_COLLECTION
        )
    except (ValueError, Exception) as e:
        logger.warning(f"知识库检索失败，将触发搜索兜底：{type(e).__name__}:{e}")
        documents=[]

    return {
        "documents":documents,
        "iteration":iteration+1
    }

def grade_node(state:AgentState)->dict:
    """
    评估节点：判断检索结果是否足以回答问题

    支持两种评估模式（通过 GRADE_MODE 配置）：
    - "rule"（默认）: 规则判断，不调用 LLM
      - 文档数量 = 0 → need_search=True（触发搜索兜底）
      - 文档数量 > 0 → need_search=False（用知识库回答）
      优点：不消耗 API 配额，避免速率限制
      缺点：精度不如 LLM 判断
    - "llm": LLM 判断，调用 LLM 评估相关性
      - "yes" → need_search=False（知识库足够回答）
      - "no"  → need_search=True（需要网络搜索兜底）
      优点：精度高
      缺点：消耗 API 配额，可能触发速率限制

    Args:
        state: 当前 Agent 状态

    Returns:
        Dict: 状态更新（need_search 字段）
    """
    logger.debug("进入grade_node")
    question=state["question"]
    documents:List[Document]=state.get("documents",[])

    if GRADE_MODE == "rule":
        score=_keyword_match_score(question,documents)
        print("score:",score)
        if score<KEYWORD_MATCH_THRESHOLD:
            logger.info(f"grade_node规则判断：关键词匹配率{score:.2f}<{KEYWORD_MATCH_THRESHOLD},判定为不相关，触发兜底搜索")
        else:
            logger.debug(f"grade_node 规则判断：关键词匹配率 {score:.2f} >= {KEYWORD_MATCH_THRESHOLD},判定为相关，不触发搜索兜底")
            return {
                "need_search":False
            }

    # LLM 判断模式：调用 LLM 评估相关性
    # 构造评估 Prompt
    docs_text=_format_documents_for_grade(documents)
    prompt=ChatPromptTemplate.from_messages([
        ("system",GRADE_SYSTEM_TEMPLATE),
        ("human",GRADE_USER_TEMPLATE)
    ])
    llm=get_llm()
    chain=prompt | llm | StrOutputParser()
    grade_result:str=_invoke_chain_with_retry(
        chain,
        {
            "question":question,
            "documents":docs_text,
        },
        node_name="grade_node"
    )#yes or no
    grade_lower=grade_result.strip().lower()
    nees_search=not grade_lower.startswith("yes")

    return {
        "need_search":nees_search
    }

def search_node(state:AgentState)->dict:
    """
    搜索节点：调用 Tavily 网络搜索兜底

    当 grade_node 判断知识库不足以回答时，调用此节点。
    搜索结果会标注"[来自网络]"前缀，便于后续生成节点区分来源。

    Args:
        state: 当前 Agent 状态

    Returns:
        Dict: 状态更新（search_results 和 source_type 字段）
    """
    logger.debug("进入search_node")
    question=state["question"]
    search_results:str=format_search_results(question,max_results=3)
    return {
        "search_results":search_results,
        "source_type":"web"
    }

def generate_node(state:AgentState)->dict:
    """
    生成节点：基于检索结果（知识库或网络）生成回答

    根据状态中的 need_search 和 search_results 决定使用哪种上下文：
    - 如果有 search_results（走了搜索节点），用网络搜索结果作为上下文
    - 否则用知识库检索结果（documents）作为上下文

    生成回答时：
    - 包含对话历史（支持多轮追问）
    - 标注来源（知识库来源或网络来源）
    - 如果来自网络，在回答中明确说明

    Args:
        state: 当前 Agent 状态

    Returns:
        Dict: 状态更新（answer, sources, source_type, retrieved_context, chat_history 字段）
    """
    logger.debug("进入generate_node")
    question=state["question"]
    documents=state.get("documents",[])
    search_results=state.get("search_results",[])
    chat_history=state.get("chat_history",[])

    route=state.get("route","")
    if route=="direct":
        history_text=_format_chat_history(chat_history)
        prompt=ChatPromptTemplate.from_messages([
            ("system",GENERATE_DIRECT_TEMPLATE),
        ])
        llm=get_llm()
        chain=prompt | llm | StrOutputParser()
        answer=_invoke_chain_with_retry(
            chain,
            {"question":question,"chat_history":history_text},
            node_name="generate_node"
        )
        new_messages=[HumanMessage(content=question),AIMessage(content=answer)]
        return {
            "answer":answer,
            "sources":[],
            "source_type":"direct",
            "retrieved_context":"",
            "chat_history":new_messages
        }

    kb_context=_format_documents_for_context(documents) if documents else ""
    has_kb=bool(documents) and kb_context.strip() and kb_context!="(无相关上下文)"
    has_wb=bool(search_results) and str(search_results).strip() and str(search_results)!="(网络搜索未返回结果)"
    context_parts=[]
    if has_kb:
        context_parts.append("【知识库检索结果】\n"+kb_context)
    if has_wb:
        context_parts.append("【网络搜索结果】\n"+str(search_results))
    if context_parts:
        context_text="\n\n".join(context_parts)
    else:
        context_text="(无相关上下文)"

    sources=[]
    if has_kb:
        sources.extend(_build_sources_from_documents(documents))
    if has_wb:
        sources.extend(_build_sources_from_web(search_results))

    if has_kb and has_wb:
        source_type="mixed"
    elif has_kb:
        source_type="knowledge_base"
    else:
        source_type="web"

    history_text=_format_chat_history(chat_history)
    prompt=ChatPromptTemplate.from_messages([
        ("system",GENERATE_SYSTEM_TEMPLATE),
        ("human",GENERATE_USER_TEMPLATE)
    ])

    # 调用 LLM 生成回答
    llm = get_llm()
    chain = prompt | llm | StrOutputParser()
    answer = _invoke_chain_with_retry(
        chain,
        {"context": context_text, "question": question, "chat_history": history_text},
        node_name="generate_node",
    )

    # 附加来源标注
    if source_type == "web":
        answer += "\n\n---\n**📎 本回答来自网络搜索，请注意核实信息准确性。**"
    elif source_type == "mixed":
        if sources:
            kb_sources=[s for s in sources if s.get("type")=="knowledge_base"]
            web_sources=[s for s in sources if s.get("type")=="web"]
            lines=["\n\n---\n\n**📎 引用来源：**\n"]
            if kb_sources:
                lines.append("**知识库：**\n")
                for src in kb_sources:
                    lines.append(f"{src['index']}. {src['source']}\n")
            if web_sources:
                lines.append("\n**网络：**\n")
                for src in web_sources:
                    lines.append(f"{src['index']}. {src.get('url', '')}\n")
            answer += "\n".join(lines)
    else:
        # 知识库来源：列出引用的文档
        if sources:
            source_lines = ["\n\n---\n**📎 引用来源（知识库）：**"]
            for src in sources:
                line = f"{src['index']}. {src['source']}"
                if "rerank_score" in src:
                    line += f" [rerank={src['rerank_score']:.4f}]"
                source_lines.append(line)
            answer += "\n".join(source_lines)

    # 更新对话历史：只返回本轮新增的消息（HumanMessage + AIMessage）
    # 由于 chat_history 字段使用了 add_messages reducer，
    # LangGraph 会自动将这些消息追加到已有的 chat_history 中，实现跨轮累积
    new_messages = [HumanMessage(content=question), AIMessage(content=answer)]

    return {
        "answer": answer,
        "sources": sources,
        "source_type": source_type,
        "retrieved_context": context_text,
        "chat_history": new_messages,
    }
