import { http } from './http'
import type {
  ApiEnvelope,
  ChatResponse,
  ChatStreamEvent,
  SessionDetail,
  SessionSummary,
} from '@/types/api'

export async function sendChat(question: string, threadId?: string | null): Promise<ChatResponse> {
  const { data } = await http.post<ChatResponse>('/chat', {
    question,
    thread_id: threadId || undefined,
  })
  return data
}

/**
 * SSE 流式对话：后端 POST /chat/stream 以 text/event-stream 逐条推送
 * {type:node} 进度与最终 {type:done,data}。
 * 用 fetch（而非 EventSource）是因为需要 POST body。
 */
export async function sendChatStream(
  question: string,
  threadId: string | null,
  handlers: {
    onNode?: (node: string) => void
    onDone?: (data: ChatResponse) => void
    onError?: (message: string) => void
  },
  signal?: AbortSignal,
): Promise<void> {
  const base = import.meta.env.VITE_API_BASE || '/api/v1'
  const res = await fetch(`${base}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, thread_id: threadId || undefined }),
    signal,
  })
  if (!res.ok || !res.body) {
    let message = `流式请求失败：HTTP ${res.status}`
    try {
      const text = await res.text()
      const parsed = JSON.parse(text) as Partial<ApiEnvelope>
      if (parsed && typeof parsed.msg === 'string') message = parsed.msg
    } catch {
      // 非 JSON 错误体，保留 HTTP 状态描述
    }
    throw new Error(message)
  }

  const handleLine = (line: string) => {
    const trimmed = line.trim()
    if (!trimmed.startsWith('data:')) return
    const jsonStr = trimmed.slice(5).trim()
    if (!jsonStr) return
    try {
      const evt = JSON.parse(jsonStr) as ChatStreamEvent
      if (evt.type === 'node') handlers.onNode?.(evt.node)
      else if (evt.type === 'done') handlers.onDone?.(evt.data)
      else if (evt.type === 'error') handlers.onError?.(evt.data.message)
    } catch {
      // 忽略半包/心跳行
    }
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''
    for (const line of lines) handleLine(line)
  }
  // 处理末尾没有换行符的残余事件
  if (buffer) handleLine(buffer)
}

export async function listSessions(): Promise<SessionSummary[]> {
  const { data } = await http.get<SessionSummary[]>('/sessions')
  return data
}

export async function createSession(): Promise<{ thread_id: string }> {
  const { data } = await http.post<{ thread_id: string }>('/sessions')
  return data
}

export async function getSession(threadId: string): Promise<SessionDetail> {
  const { data } = await http.get<SessionDetail>(`/sessions/${encodeURIComponent(threadId)}`)
  return data
}

export async function deleteSession(threadId: string): Promise<void> {
  await http.delete(`/sessions/${encodeURIComponent(threadId)}`)
}
