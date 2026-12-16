import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  deleteDocument,
  deleteUpload,
  getKbStats,
  importFiles,
  listUploads,
  rebuildIndex,
  uploadFiles,
} from '@/api/knowledge'
import type { KbFileItem, UploadFileItem } from '@/types/api'

export const useKnowledgeStore = defineStore('knowledge', () => {
  const totalChunks = ref(0)
  const kbFiles = ref<KbFileItem[]>([])
  const uploads = ref<UploadFileItem[]>([])
  const loading = ref(false)
  const errorText = ref('')

  async function refresh() {
    loading.value = true
    errorText.value = ''
    try {
      const [stats, ups] = await Promise.all([getKbStats(), listUploads()])
      totalChunks.value = stats.total_chunks
      kbFiles.value = stats.files
      uploads.value = ups
    } catch (e) {
      errorText.value = e instanceof Error ? e.message : String(e)
    } finally {
      loading.value = false
    }
  }

  async function upload(files: File[]) {
    errorText.value = ''
    const res = await uploadFiles(files)
    await refresh()
    return res
  }

  async function doImport(names: string[]) {
    errorText.value = ''
    const res = await importFiles(names)
    await refresh()
    return res
  }

  async function removeDocument(sourceName: string) {
    const res = await deleteDocument(sourceName)
    await refresh()
    return res
  }

  async function removeUpload(name: string) {
    await deleteUpload(name)
    await refresh()
  }

  async function doRebuild() {
    const res = await rebuildIndex()
    await refresh()
    return res
  }

  return {
    totalChunks,
    kbFiles,
    uploads,
    loading,
    errorText,
    refresh,
    upload,
    doImport,
    removeDocument,
    removeUpload,
    doRebuild,
  }
})
