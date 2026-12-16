import { http } from './http'
import type {
  ImportResult,
  KbStats,
  UploadFileItem,
  UploadResult,
} from '@/types/api'

export async function getKbStats(): Promise<KbStats> {
  const { data } = await http.get<KbStats>('/knowledge/stats')
  return data
}

export async function listUploads(): Promise<UploadFileItem[]> {
  const { data } = await http.get<UploadFileItem[]>('/knowledge/uploads')
  return data
}

export async function uploadFiles(files: File[]): Promise<UploadResult> {
  const form = new FormData()
  for (const f of files) form.append('files', f)
  // 不手动设置 Content-Type：浏览器/axios 会补上带 boundary 的 multipart 头
  const { data } = await http.post<UploadResult>('/knowledge/uploads', form)
  return data
}

export async function importFiles(names: string[]): Promise<ImportResult> {
  const { data } = await http.post<ImportResult>('/knowledge/import', { names })
  return data
}

export async function deleteDocument(sourceName: string): Promise<{ deleted_chunks: number }> {
  const { data } = await http.delete<{ deleted_chunks: number }>(
    `/knowledge/documents/${encodeURIComponent(sourceName)}`,
  )
  return data
}

export async function deleteUpload(name: string): Promise<void> {
  await http.delete(`/knowledge/uploads/${encodeURIComponent(name)}`)
}

export async function rebuildIndex(): Promise<{ success_count: number; total_chunks: number }> {
  const { data } = await http.post<{ success_count: number; total_chunks: number }>('/knowledge/rebuild')
  return data
}
