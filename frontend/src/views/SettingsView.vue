<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useSettingsStore } from '@/stores/settings'
import Icon from '@/components/Icon.vue'

const store = useSettingsStore()
const notice = ref('')

onMounted(() => {
  void store.load()
})

const llmProviders = computed(() => Object.keys(store.options.llm))
const embedProviders = computed(() => Object.keys(store.options.embedding))
const rerankProviders = computed(() => Object.keys(store.options.rerank))

const llmModels = computed(() =>
  store.config.llm_provider ? (store.options.llm[store.config.llm_provider] ?? []) : [],
)
const embedModels = computed(() =>
  store.config.embed_provider ? (store.options.embedding[store.config.embed_provider] ?? []) : [],
)
const rerankModels = computed(() =>
  store.config.rerank_provider ? (store.options.rerank[store.config.rerank_provider] ?? []) : [],
)

// provider 变了就把 model 拨到首项，与原 Streamlit 面板行为一致
watch(
  () => store.config.llm_provider,
  (p) => {
    const models = p ? store.options.llm[p] : undefined
    if (models?.length && !(store.config.llm_model && models.includes(store.config.llm_model))) {
      store.config.llm_model = models[0]
    }
  },
)
watch(
  () => store.config.embed_provider,
  (p) => {
    const models = p ? store.options.embedding[p] : undefined
    if (models?.length && !(store.config.embed_model && models.includes(store.config.embed_model))) {
      store.config.embed_model = models[0]
    }
  },
)
watch(
  () => store.config.rerank_provider,
  (p) => {
    const models = p ? store.options.rerank[p] : undefined
    if (models?.length && !(store.config.rerank_model && models.includes(store.config.rerank_model))) {
      store.config.rerank_model = models[0]
    }
  },
)

async function onSave() {
  notice.value = ''
  try {
    await store.save()
    notice.value = '模型配置已保存，立即全局生效（无需重建 Agent 图）'
  } catch (e) {
    notice.value = e instanceof Error ? e.message : String(e)
  }
}
</script>

<template>
  <div class="page">
    <div class="page-inner page-inner--narrow">
      <header class="page-head">
        <div>
          <span class="page-head__eyebrow">Model Settings</span>
          <h1>模型设置</h1>
          <p>LLM / Embedding / Rerank 三组独立切换，保存即全局生效。</p>
        </div>
        <button
          type="button"
          class="btn primary save-btn"
          :disabled="store.saving || store.loading"
          @click="onSave"
        >
          <Icon name="check" class="btn__icon" />
          {{ store.saving ? '保存中…' : '保存配置' }}
        </button>
      </header>

      <div v-if="store.errorText" class="alert alert-error">
        <Icon name="alert" class="alert__icon" />
        <span>{{ store.errorText }}</span>
      </div>
      <div v-if="notice" class="alert">
        <Icon name="check" class="alert__icon" />
        <span>{{ notice }}</span>
      </div>
      <p v-if="store.loading" class="muted loading-line">
        <span class="typing-dots"><i /><i /><i /></span>
        加载配置中…
      </p>

      <section class="card">
        <div class="card-head">
          <span class="card-head__icon"><Icon name="cpu" /></span>
          <div>
            <h2 class="card__title">LLM</h2>
            <p class="card__desc">负责理解问题、规划与生成回答的主模型。</p>
          </div>
        </div>
        <div class="field-grid">
          <div class="field">
            <label>提供商</label>
            <select v-model="store.config.llm_provider" :disabled="store.loading">
              <option v-for="p in llmProviders" :key="p" :value="p">{{ p }}</option>
            </select>
          </div>
          <div class="field">
            <label>模型</label>
            <select v-model="store.config.llm_model" :disabled="store.loading">
              <option v-for="m in llmModels" :key="m" :value="m">{{ m }}</option>
            </select>
          </div>
        </div>
      </section>

      <section class="card">
        <div class="card-head">
          <span class="card-head__icon"><Icon name="vector" /></span>
          <div>
            <h2 class="card__title">Embedding</h2>
            <p class="card__desc">负责将文档切片转为向量，用于知识库检索。</p>
          </div>
        </div>
        <div class="field-grid">
          <div class="field">
            <label>提供商</label>
            <select v-model="store.config.embed_provider" :disabled="store.loading">
              <option v-for="p in embedProviders" :key="p" :value="p">{{ p }}</option>
            </select>
          </div>
          <div class="field">
            <label>模型</label>
            <select v-model="store.config.embed_model" :disabled="store.loading">
              <option v-for="m in embedModels" :key="m" :value="m">{{ m }}</option>
            </select>
          </div>
        </div>
        <div class="hint-box">
          <Icon name="alert" class="hint-box__icon" />
          <span>切换 Embedding 后向量维度可能不一致，请在「知识库管理」执行重建索引。</span>
        </div>
      </section>

      <section class="card">
        <div class="card-head">
          <span class="card-head__icon"><Icon name="filter" /></span>
          <div>
            <h2 class="card__title">Rerank</h2>
            <p class="card__desc">对检索结果做二次精排，提升相关片段命中率。</p>
          </div>
        </div>
        <div class="field-grid">
          <div class="field">
            <label>提供商</label>
            <select v-model="store.config.rerank_provider" :disabled="store.loading">
              <option v-for="p in rerankProviders" :key="p" :value="p">{{ p }}</option>
            </select>
          </div>
          <div class="field">
            <label>模型</label>
            <select v-model="store.config.rerank_model" :disabled="store.loading">
              <option v-for="m in rerankModels" :key="m" :value="m">{{ m }}</option>
            </select>
          </div>
        </div>
      </section>

      <div class="foot-actions">
        <span class="foot-actions__note">配置保存在后端，保存后立即对所有会话生效。</span>
        <button
          type="button"
          class="btn primary"
          :disabled="store.saving || store.loading"
          @click="onSave"
        >
          <Icon name="check" class="btn__icon" />
          {{ store.saving ? '保存中…' : '保存配置' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.page-inner--narrow {
  max-width: 820px;
}

.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;

  &__eyebrow {
    display: inline-block;
    margin-bottom: 8px;
    font-size: 11px;
    font-weight: 650;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--brand);
  }

  h1 {
    margin: 0 0 6px;
    font-size: 24px;
    font-weight: 680;
    letter-spacing: -0.02em;
    color: var(--ink);
  }

  p {
    margin: 0;
    color: var(--ink-3);
    font-size: 13.5px;
  }
}

.save-btn {
  margin-top: 4px;
  flex: 0 0 auto;
}

.loading-line {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 14px;
}

.card-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 16px;

  &__icon {
    flex: 0 0 36px;
    width: 36px;
    height: 36px;
    display: grid;
    place-items: center;
    border-radius: 10px;
    background: var(--brand-soft);
    color: var(--brand);
    font-size: 17px;
  }

  .card__title {
    margin: 0 0 3px;
  }
  .card__desc {
    margin: 0;
  }
}

.field-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;

  select {
    width: 100%;
  }
}

.hint-box {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 14px;
  padding: 10px 13px;
  border-radius: var(--r-md);
  background: var(--warning-soft);
  border: 1px solid #f6e0bd;
  color: var(--warning);
  font-size: 12.5px;
  line-height: 1.55;

  &__icon {
    flex: 0 0 auto;
    margin-top: 2px;
    font-size: 14px;
  }
}

.foot-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-top: 6px;
  padding: 14px 2px 0;

  &__note {
    font-size: 12.5px;
    color: var(--ink-3);
  }
}

@media (max-width: 640px) {
  .page-head {
    flex-direction: column;
  }
  .field-grid {
    grid-template-columns: 1fr;
  }
  .foot-actions {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
