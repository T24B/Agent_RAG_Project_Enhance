export function formatTime(ts: number): string {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function sourceTypeLabel(sourceType?: string): string {
  switch (sourceType) {
    case 'web':
      return '本回答来自网络搜索'
    case 'knowledge_base':
      return '本回答来自知识库'
    case 'mixed':
      return '本回答来自知识库与网络搜索'
    case 'direct':
      return '来自 AI 直接回答'
    case 'error':
      return '本条为错误信息'
    default:
      return ''
  }
}

export type SourceType = 'web' | 'knowledge_base' | 'mixed' | 'direct' | 'error' | ''

export function sourceTypeIcon(sourceType?: string): string {
  switch (sourceType) {
    case 'web':
      return 'globe'
    case 'knowledge_base':
      return 'book'
    case 'mixed':
      return 'mixed'
    case 'direct':
      return 'spark'
    case 'error':
      return 'alert'
    default:
      return 'info'
  }
}

export function fileExt(name: string): string {
  const idx = name.lastIndexOf('.')
  return idx >= 0 ? name.slice(idx + 1).toLowerCase() : ''
}
