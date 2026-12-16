import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getModelConfig, getModelOptions, updateModelConfig } from '@/api/settings'
import type { ModelConfig, ModelOptions } from '@/types/api'

const emptyOptions: ModelOptions = { llm: {}, embedding: {}, rerank: {} }
const emptyConfig: ModelConfig = {
  llm_provider: null,
  llm_model: null,
  embed_provider: null,
  embed_model: null,
  rerank_provider: null,
  rerank_model: null,
}

export const useSettingsStore = defineStore('settings', () => {
  const options = ref<ModelOptions>(emptyOptions)
  const config = ref<ModelConfig>({ ...emptyConfig })
  const loading = ref(false)
  const saving = ref(false)
  const errorText = ref('')

  async function load() {
    loading.value = true
    errorText.value = ''
    try {
      const [opts, cfg] = await Promise.all([getModelOptions(), getModelConfig()])
      options.value = opts
      config.value = { ...emptyConfig, ...cfg }
    } catch (e) {
      errorText.value = e instanceof Error ? e.message : String(e)
    } finally {
      loading.value = false
    }
  }

  async function save() {
    saving.value = true
    errorText.value = ''
    try {
      const updated = await updateModelConfig({ ...config.value })
      config.value = { ...emptyConfig, ...updated }
      return updated
    } catch (e) {
      errorText.value = e instanceof Error ? e.message : String(e)
      throw e
    } finally {
      saving.value = false
    }
  }

  return { options, config, loading, saving, errorText, load, save }
})
