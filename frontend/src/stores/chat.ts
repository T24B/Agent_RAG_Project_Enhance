import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import {
  createSession,
  deleteSession,
  getSession,
  listSessions,
  sendChatStream,
} from '@/api/chat'
import type { ChatMessage, SessionSummary } from '@/types/api'

const NODE_LABELS: Record<string, string> = {
  classify: '正在理解问题意图…',
  list_kb: '正在读取知识库清单…',
  retrieve: '正在检索知识库…',
  grade: '正在评估检索结果…',
  rewrite: '信息不足，正在改写查询重试…',
  search_web: '知识库不足，正在联网搜索…',
  generate: '正在生成回答…',
  agent: 'Agent 正在思考与调用工具…',
  tools: '正在执行工具调用…',
  finalize: '正在整理引用来源…',
}

export const useChatStore = defineStore('chat', () => {
  const threadId = ref<string | null>(null)
  const messages = ref<ChatMessage[]>([])
  const sessions = ref<SessionSummary[]>([])
  const loading = ref(false)
  const statusText = ref('')
  const errorText = ref('')

  const hasMessages = computed(() => messages.value.length > 0)

  function setStatusByNode(node: string) {
    statusText.value = NODE_LABELS[node] ?? `正在执行：${node}…`
  }

  async function refreshSessions() {
    try {
      sessions.value = await listSessions()
    } catch {
      sessions.value = []
    }
  }

  async function newSession() {
    const res = await createSession()
    threadId.value = res.thread_id
    messages.value = []
    errorText.value = ''
    statusText.value = ''
    await refreshSessions()
    return res.thread_id
  }

  async function openSession(id: string) {
    const detail = await getSession(id)
    threadId.value = detail.thread_id
    messages.value = detail.messages.map((m) => ({
      role: m.role,
      content: m.content,
      sources: m.sources ?? [],
      source_type: m.source_type ?? '',
    }))
  }

  async function removeSession(id: string) {
    await deleteSession(id)
    if (threadId.value === id) {
      threadId.value = null
      messages.value = []
    }
    await refreshSessions()
  }

  async function send(question: string) {
    const q = question.trim()
    if (!q || loading.value) return
    errorText.value = ''
    if (!threadId.value) {
      await newSession()
    }
    messages.value.push({ role: 'user', content: q })
    loading.value = true
    statusText.value = '正在思考…'
    const assistantIdx = messages.value.push({
      role: 'assistant',
      content: '',
      sources: [],
      source_type: '',
    }) - 1

    let done = false
    try {
      await sendChatStream(
        q,
        threadId.value,
        {
          onNode(node) {
            setStatusByNode(node)
          },
          onDone(data) {
            done = true
            threadId.value = data.thread_id
            messages.value[assistantIdx] = {
              role: 'assistant',
              content: data.answer,
              sources: data.sources ?? [],
              source_type: data.source_type ?? '',
            }
            statusText.value = ''
          },
          onError(msg) {
            errorText.value = msg
            messages.value[assistantIdx] = {
              role: 'assistant',
              content: `❌ 调用失败：${msg}`,
              sources: [],
              source_type: 'error',
            }
            statusText.value = ''
          },
        },
      )
      if (!done && !errorText.value) {
        messages.value[assistantIdx] = {
          role: 'assistant',
          content: '（未收到流式结果，请稍后重试或检查后端日志）',
          source_type: 'error',
        }
      }
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e)
      errorText.value = msg
      messages.value[assistantIdx] = {
        role: 'assistant',
        content: `❌ 调用失败：${msg}`,
        source_type: 'error',
      }
    } finally {
      loading.value = false
      if (!statusText.value) statusText.value = ''
      await refreshSessions()
    }
  }

  function clearError() {
    errorText.value = ''
  }

  return {
    threadId,
    messages,
    sessions,
    loading,
    statusText,
    errorText,
    hasMessages,
    refreshSessions,
    newSession,
    openSession,
    removeSession,
    send,
    clearError,
    setStatusByNode,
  }
})
