<script setup lang="ts">
import { computed } from 'vue'
import type { SourceItem } from '@/types/api'
import Icon from '@/components/Icon.vue'

const props = defineProps<{
  sources?: SourceItem[]
  sourceType?: string
}>()

const title = computed(() => {
  if (props.sourceType === 'web') return '网络来源'
  if (props.sourceType === 'knowledge_base') return '知识库来源'
  return '混合来源'
})

const titleIcon = computed(() => {
  if (props.sourceType === 'web') return 'globe'
  if (props.sourceType === 'knowledge_base') return 'book'
  return 'mixed'
})

const uniqueSources = computed<SourceItem[]>(() => {
  const seen = new Set<string>()
  const out: SourceItem[] = []
  for (const s of props.sources ?? []) {
    const key = s.source || s.url || String(s.index)
    if (seen.has(key)) continue
    seen.add(key)
    out.push({ ...s })
  }
  out.forEach((s, i) => {
    s.index = i + 1
  })
  return out
})
</script>

<template>
  <details v-if="uniqueSources.length" class="source-card">
    <summary>
      <span class="source-card__summary-icon"><Icon :name="titleIcon" /></span>
      <span>{{ title }}</span>
      <span class="source-card__count">{{ uniqueSources.length }}</span>
      <Icon name="chev" class="source-card__chev" />
    </summary>

    <ol class="source-list">
      <li
        v-for="s in uniqueSources"
        :key="`${s.type}-${s.index}-${s.source ?? s.url}`"
        class="source-item"
      >
        <span class="source-item__idx">{{ s.index }}</span>

        <template v-if="s.type === 'web'">
          <span class="source-item__body">
            <a
              v-if="s.url"
              :href="s.url"
              target="_blank"
              rel="noopener noreferrer"
              class="source-item__link"
            >
              {{ s.title || s.url }}
            </a>
            <span v-else class="source-item__muted">网络搜索结果</span>
          </span>
        </template>

        <template v-else>
          <span class="source-item__body">
            <code class="source-item__file">{{ s.source || '未知文档' }}</code>
            <span v-if="typeof s.rerank_score === 'number'" class="source-item__score">
              rerank {{ s.rerank_score.toFixed(4) }}
            </span>
          </span>
        </template>
      </li>
    </ol>
  </details>
</template>

<style scoped lang="scss">
.source-card {
  margin-top: 12px;
  border: 1px solid var(--line);
  border-radius: var(--r-md);
  background: var(--surface-2);
  overflow: hidden;
  font-size: 12.5px;
  color: var(--ink-2);

  summary {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 8px 11px;
    cursor: pointer;
    user-select: none;
    font-weight: 600;
    font-size: 12.5px;
    color: var(--ink-2);
    list-style: none;

    &::-webkit-details-marker {
      display: none;
    }

    &:hover {
      color: var(--ink);
      background: var(--surface-3);
    }
  }

  &__summary-icon {
    display: inline-flex;
    font-size: 13px;
    color: var(--brand);
  }

  &__count {
    padding: 0 6px;
    border-radius: 99px;
    background: var(--surface-3);
    color: var(--ink-3);
    font-size: 11px;
    font-weight: 600;
    line-height: 1.7;
  }

  &__chev {
    margin-left: auto;
    font-size: 14px;
    color: var(--ink-4);
    transition: transform var(--t-fast) var(--ease);
  }

  &[open] &__chev {
    transform: rotate(180deg);
  }
}

.source-list {
  list-style: none;
  margin: 0;
  padding: 4px 11px 10px;
  border-top: 1px solid var(--line);
  animation: fade-in var(--t-fast) var(--ease) both;
}

.source-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 7px 0;
  border-bottom: 1px dashed var(--line);

  &:last-child {
    border-bottom: 0;
  }

  &__idx {
    flex: 0 0 18px;
    width: 18px;
    height: 18px;
    display: grid;
    place-items: center;
    margin-top: 1px;
    border-radius: 6px;
    background: var(--brand-soft);
    color: var(--brand-deep);
    font-size: 10.5px;
    font-weight: 700;
  }

  &__body {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    word-break: break-all;
  }

  &__link {
    color: var(--brand);
    text-decoration: none;

    &:hover {
      text-decoration: underline;
    }
  }

  &__file {
    font-size: 12px;
    color: var(--ink);
    background: transparent;
    word-break: break-all;
  }

  &__score {
    padding: 1px 7px;
    border-radius: 99px;
    background: var(--surface-3);
    color: var(--ink-3);
    font-family: var(--font-mono);
    font-size: 10.5px;
    white-space: nowrap;
  }

  &__muted {
    color: var(--ink-3);
  }
}
</style>
