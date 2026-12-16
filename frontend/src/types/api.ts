/**
 * 与后端 app/api/schemas.py 一一对应的前端类型定义。
 * 改后端字段时同步改这里，前端编译期即可发现不一致。
 */

export interface ApiEnvelope {
  code: number
  msg: string
  detail?: string
}

export interface SourceItem {
  index: number
  type: 'knowledge_base' | 'web' | string
  source?: string | null
  url?: string | null
  title?: string | null
  rerank_score?: number | null
}

export type SourceType = 'knowledge_base' | 'web' | 'mixed' | 'direct'

export interface ChatResponse {
  answer: string
  sources: SourceItem[]
  source_type: SourceType | string
  thread_id: string
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  sources?: SourceItem[]
  source_type?: string
}

export interface SessionSummary {
  thread_id: string
  title: string
  updated_at: number
}

export interface SessionDetail {
  thread_id: string
  messages: ChatMessage[]
}

export interface KbFileItem {
  source: string
  name: string
  chunks: number
}

export interface KbStats {
  total_chunks: number
  files: KbFileItem[]
}

export interface UploadFileItem {
  name: string
  in_kb: boolean
  ext: string
}

export interface ImportResult {
  imported: Array<{ name: string; chunks: number }>
  skipped: string[]
  failed: Array<{ name: string; error: string }>
}

export interface UploadResult {
  saved: string[]
  failed: Array<{ name: string; error: string }>
}

export interface ModelOptions {
  llm: Record<string, string[]>
  embedding: Record<string, string[]>
  rerank: Record<string, string[]>
}

export interface ModelConfig {
  llm_provider: string | null
  llm_model: string | null
  embed_provider: string | null
  embed_model: string | null
  rerank_provider: string | null
  rerank_model: string | null
}

export interface ChatStreamNodeEvent {
  type: 'node'
  node: string
}

export interface ChatStreamDoneEvent {
  type: 'done'
  data: ChatResponse
}

export interface ChatStreamErrorEvent {
  type: 'error'
  data: { message: string }
}

export type ChatStreamEvent = ChatStreamNodeEvent | ChatStreamDoneEvent | ChatStreamErrorEvent
