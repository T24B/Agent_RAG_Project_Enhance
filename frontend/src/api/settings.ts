import { http } from './http'
import type { ModelConfig, ModelOptions } from '@/types/api'

export async function getModelOptions(): Promise<ModelOptions> {
  const { data } = await http.get<ModelOptions>('/settings/model-options')
  return data
}

export async function getModelConfig(): Promise<ModelConfig> {
  const { data } = await http.get<ModelConfig>('/settings/model-config')
  return data
}

export async function updateModelConfig(payload: ModelConfig): Promise<ModelConfig> {
  const { data } = await http.put<ModelConfig>('/settings/model-config', payload)
  return data
}

export async function getHealth(): Promise<{ status: string }> {
  const { data } = await http.get<{ status: string }>('/health')
  return data
}
