<script setup lang="ts">
import { computed } from 'vue'
import SourceCard from './SourceCard.vue'
import Icon from './Icon.vue'
import type { ChatMessage } from '@/types/api'
import { renderMarkdown } from '@/utils/markdown'
import { sourceTypeLabel, sourceTypeIcon } from '@/utils/format'

const props = defineProps<{ message: ChatMessage }>()

const html = computed(() => renderMarkdown(props.message.content))
const caption = computed(() => sourceTypeLabel(props.message.source_type))
const captionIcon = computed(() => sourceTypeIcon(props.message.source_type))
const captionType = computed(() => props.message.source_type || 'direct')
const isUser = computed(() => props.message.role === 'user')
</script>

<template>
  <div class="bubble-row" :class="{ 'bubble-row--user': isUser }">
    <div class="avatar" :class="isUser ? 'avatar--user' : 'avatar--ai'">
      <span v-if="isUser">你</span>
      <Icon v-else name="spark" />
    </div>
    <div class="bubble" :class="{ 'bubble--user': isUser }">
      <div v-if="isUser" class="bubble-text">{{ message.content }}</div>
      <div v-else class="bubble-md" v-html="html" />
      <SourceCard
        v-if="message.sources?.length"
        :sources="message.sources"
        :source-type="message.source_type"
      />
      <div v-if="caption" class="bubble-caption" :class="`is-${captionType}`">
        <Icon :name="captionIcon" class="bubble-caption__icon" />
        {{ caption }}
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.bubble-row {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  animation: rise-in var(--t-med) var(--ease) both;

  &--user {
    flex-direction: row-reverse;
  }
}

.avatar {
  flex: 0 0 34px;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  font-size: 15px;
  margin-top: 2px;

  &--ai {
    background: linear-gradient(145deg, #3b82f6, #1d4ed8);
    color: #fff;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.28),
      0 6px 14px -6px rgba(37, 99, 235, 0.65);

    :deep(svg) {
      width: 18px;
      height: 18px;
    }
  }

  &--user {
    background: var(--surface);
    border: 1px solid var(--line-strong);
    color: var(--ink-2);
    font-size: 13px;
    font-weight: 650;
  }
}

.bubble {
  position: relative;
  max-width: min(720px, 82%);
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 4px 16px 16px 16px;
  padding: 13px 17px;
  box-shadow: var(--shadow-sm);
  line-height: 1.72;
  word-break: break-word;
  font-size: 14px;
  color: var(--ink);

  &--user {
    background: linear-gradient(145deg, #3b82f6, #2563eb);
    border-color: transparent;
    border-radius: 16px 4px 16px 16px;
    color: #fff;
    box-shadow: var(--shadow-brand);
    padding: 11px 16px;
  }
}

.bubble-text {
  white-space: pre-wrap;
}

.bubble-caption {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 10px;
  padding: 2px 9px;
  border-radius: 99px;
  background: var(--surface-3);
  color: var(--ink-3);
  font-size: 11.5px;
  font-weight: 500;
  line-height: 1.8;

  &__icon {
    font-size: 12px;
  }

  &.is-error {
    background: var(--danger-soft);
    color: var(--danger-deep);
  }
  &.is-knowledge_base {
    background: var(--brand-soft);
    color: var(--brand-deep);
  }
  &.is-web {
    background: #e8f6f1;
    color: #067647;
  }
}

.bubble-md {
  :deep(p) {
    margin: 7px 0;

    &:first-child {
      margin-top: 0;
    }
    &:last-child {
      margin-bottom: 0;
    }
  }

  :deep(ul),
  :deep(ol) {
    margin: 7px 0;
    padding-left: 22px;
  }
  :deep(li) {
    margin: 3px 0;
  }

  :deep(a) {
    color: var(--brand);
    text-decoration: none;
    border-bottom: 1px solid rgba(37, 99, 235, 0.35);

    &:hover {
      border-bottom-color: var(--brand);
    }
  }

  :deep(code) {
    background: #eef1f5;
    color: #1e293b;
    padding: 1px 6px;
    border-radius: 5px;
    font-size: 0.89em;
  }

  :deep(pre) {
    background: #0f172a;
    color: #e2e8f0;
    padding: 13px 15px;
    border-radius: 10px;
    overflow: auto;
    font-size: 12.5px;
    line-height: 1.65;

    code {
      background: transparent;
      padding: 0;
      color: inherit;
      font-size: inherit;
    }
  }

  :deep(blockquote) {
    margin: 9px 0;
    padding: 2px 0 2px 12px;
    border-left: 3px solid var(--line-strong);
    color: var(--ink-2);
  }

  :deep(h1),
  :deep(h2),
  :deep(h3),
  :deep(h4) {
    margin: 12px 0 6px;
    line-height: 1.4;
    font-weight: 650;
  }
  :deep(h1) {
    font-size: 18px;
  }
  :deep(h2) {
    font-size: 16px;
  }
  :deep(h3) {
    font-size: 14.5px;
  }

  :deep(hr) {
    border: 0;
    border-top: 1px solid var(--line);
    margin: 14px 0;
  }

  :deep(table) {
    border-collapse: collapse;
    margin: 10px 0;
    font-size: 13px;
    width: 100%;
    display: block;
    overflow-x: auto;
  }
  :deep(th),
  :deep(td) {
    border: 1px solid var(--line);
    padding: 6px 10px;
    text-align: left;
  }
  :deep(th) {
    background: var(--surface-2);
    font-weight: 600;
  }
}
</style>
