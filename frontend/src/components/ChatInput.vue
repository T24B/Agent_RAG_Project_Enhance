<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import Icon from '@/components/Icon.vue'

const props = defineProps<{
  loading?: boolean
  statusText?: string
}>()

const emit = defineEmits<{
  (e: 'send', question: string): void
}>()

const draft = ref('')
const ta = ref<HTMLTextAreaElement | null>(null)

function autoGrow() {
  const el = ta.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 168)}px`
}

watch(draft, async () => {
  await nextTick()
  autoGrow()
})

function onSubmit() {
  const q = draft.value.trim()
  if (!q || props.loading) return
  emit('send', q)
  draft.value = ''
  nextTick(autoGrow)
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    onSubmit()
  }
}
</script>

<template>
  <div class="composer">
    <div class="composer__box" :class="{ 'is-loading': loading }">
      <div v-if="statusText" class="status">
        <span class="typing-dots"><i /><i /><i /></span>
        {{ statusText }}
      </div>

      <div class="row">
        <textarea
          ref="ta"
          v-model="draft"
          rows="1"
          placeholder="输入你的问题，Enter 发送…"
          :disabled="loading"
          @keydown="onKeydown"
        />
        <button
          type="button"
          class="send"
          :disabled="loading || !draft.trim()"
          :title="loading ? '思考中' : '发送'"
          @click="onSubmit"
        >
          <Icon name="arrowUp" class="send__icon" />
        </button>
      </div>

      <div class="composer__foot">
        <span><kbd>Enter</kbd> 发送</span>
        <span><kbd>Shift</kbd> + <kbd>Enter</kbd> 换行</span>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.composer {
  flex: 0 0 auto;
  padding: 10px 20px 18px;
  background: linear-gradient(180deg, rgba(246, 247, 249, 0), var(--bg) 40%);
}

.composer__box {
  max-width: var(--content-max);
  margin: 0 auto;
  background: var(--surface);
  border: 1px solid var(--line-strong);
  border-radius: var(--r-xl);
  padding: 12px 12px 9px 16px;
  box-shadow:
    0 12px 32px -14px rgba(16, 24, 40, 0.22),
    0 2px 6px -2px rgba(16, 24, 40, 0.06);
  transition:
    border-color var(--t-fast) var(--ease),
    box-shadow var(--t-fast) var(--ease);

  &:focus-within {
    border-color: rgba(37, 99, 235, 0.55);
    box-shadow:
      0 0 0 4px var(--brand-ring),
      0 14px 36px -14px rgba(37, 99, 235, 0.35);
  }

  &.is-loading {
    opacity: 0.92;
  }
}

.status {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 9px;
  padding: 7px 11px;
  border-radius: 10px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 12.5px;
  font-weight: 500;
}

.row {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}

textarea {
  flex: 1;
  resize: none;
  min-height: 26px;
  max-height: 168px;
  border: 0;
  outline: none;
  padding: 4px 2px;
  font: inherit;
  font-size: 14px;
  line-height: 1.6;
  color: var(--ink);
  background: transparent;

  &::placeholder {
    color: var(--ink-4);
  }
  &:disabled {
    cursor: not-allowed;
  }
}

.send {
  flex: 0 0 auto;
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 11px;
  background: var(--brand);
  color: #fff;
  cursor: pointer;
  box-shadow: var(--shadow-brand);
  transition:
    background var(--t-fast) var(--ease),
    transform var(--t-fast) var(--ease),
    opacity var(--t-fast) var(--ease);

  &__icon {
    width: 18px;
    height: 18px;
  }

  &:hover:not(:disabled) {
    background: var(--brand-deep);
    transform: translateY(-1px);
  }
  &:active:not(:disabled) {
    transform: translateY(0);
  }
  &:disabled {
    background: var(--surface-3);
    color: var(--ink-4);
    box-shadow: none;
    cursor: not-allowed;
  }
}

.composer__foot {
  display: flex;
  gap: 14px;
  margin-top: 7px;
  padding-left: 2px;
  font-size: 11px;
  color: var(--ink-4);

  kbd {
    display: inline-block;
    padding: 0 5px;
    margin: 0 1px;
    border: 1px solid var(--line);
    border-bottom-width: 2px;
    border-radius: 4px;
    background: var(--surface-2);
    font-family: var(--font-mono);
    font-size: 10px;
    color: var(--ink-3);
  }
}

@media (max-width: 640px) {
  .composer {
    padding: 8px 12px 12px;
  }
  .composer__foot {
    display: none;
  }
}
</style>
