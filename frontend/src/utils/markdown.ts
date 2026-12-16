import { marked } from 'marked'

/**
 * 回答为 Markdown（来源标注、加粗、列表均由后端 prompt 约定），
 * 前端统一用 marked 渲染；开启 breaks 保留后端换行习惯。
 */
marked.setOptions({ breaks: true, gfm: true })

export function renderMarkdown(text: string): string {
  if (!text) return ''
  return String(marked.parse(text))
}
