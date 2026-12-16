<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import ChatInput from '@/components/ChatInput.vue'
import MessageBubble from '@/components/MessageBubble.vue'
import SessionSidebar from '@/components/SessionSidebar.vue'
import Icon from '@/components/Icon.vue'
import { useChatStore } from '@/stores/chat'

const chat = useChatStore()
const scrollBox = ref<HTMLElement | null>(null)

const SUGGESTIONS = [
  { icon: 'layers', text: '知识库里有哪些文件？', hint: '查看已入库文档清单' },
  { icon: 'book', text: '总结一下报销制度的关键条款', hint: '基于文档摘要回答' },
  { icon: 'mixed', text: '对比两份文档的差异，先列清单再挑文件看', hint: '多步清单 + 检索反思' },
]

const showThinking = computed(
  () => chat.loading && !chat.messages[chat.messages.length - 1]?.content,
)

async function scrollToBottom() {
  await nextTick()
  const el = scrollBox.value
  if (el) el.scrollTop = el.scrollHeight
}

watch(() => chat.messages.length, scrollToBottom)
watch(() => chat.loading, scrollToBottom)

async function onSend(question: string) {
  await chat.send(question)
}

function ask(text: string) {
  if (chat.loading) return
  void onSend(text)
}
</script>

<template>
  <div class="chat-layout">
    <SessionSidebar />

    <section class="chat-main">
      <header class="chat-head">
        <div class="chat-head__text">
          <h1>企业知识库问答</h1>
          <p>支持多轮追问 · 知识库无法回答时自动联网搜索 · 四车道状态机（清单 / 检索反思 / 直答 / 自主工具）</p>
        </div>
        <button v-if="chat.errorText" type="button" class="err" @click="chat.clearError()">
          <Icon name="alert" class="err__icon" />
          <span>{{ chat.errorText }}</span>
          <Icon name="x" class="err__close" />
        </button>
      </header>

      <div ref="scrollBox" class="messages">
        <div v-if="!chat.hasMessages" class="welcome">
          <div class="welcome__logo">
            <Icon name="spark" />
          </div>
          <h2>你好，我可以帮你查知识库里的资料</h2>
          <p class="welcome__sub">从下面的问题开始，或直接在下方输入你的需求</p>

          <div class="suggestions">
            <button
              v-for="s in SUGGESTIONS"
              :key="s.text"
              type="button"
              class="suggestion"
              @click="ask(s.text)"
            >
              <span class="suggestion__icon"><Icon :name="s.icon" /></span>
              <span class="suggestion__body">
                <span class="suggestion__text">{{ s.text }}</span>
                <span class="suggestion__hint">{{ s.hint }}</span>
              </span>
              <Icon name="arrowUp" class="suggestion__arrow" />
            </button>
          </div>

          <p class="welcome__foot">
            左侧可新建 / 切换历史会话；顶栏「知识库管理」可上传并导入文档。
          </p>
        </div>

        <MessageBubble
          v-for="(m, i) in chat.messages"
          :key="i"
          :message="m"
        />

        <div v-if="showThinking" class="thinking">
          <div class="avatar-thinking"><Icon name="spark" /></div>
          <div class="thinking__bubble">
            <span class="typing-dots"><i /><i /><i /></span>
            <span>正在检索与思考…</span>
          </div>
        </div>
      </div>

      <ChatInput :loading="chat.loading" :status-text="chat.statusText" @send="onSend" />
    </section>
  </div>
</template>

<style scoped lang="scss">
.chat-layout {
  display: flex;
  height: 100%;
  min-height: 0;
}

.chat-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}

.chat-head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 24px;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--line);

  &__text {
    min-width: 0;
  }

  h1 {
    margin: 0;
    font-size: 17px;
    font-weight: 650;
    letter-spacing: -0.01em;
    color: var(--ink);
  }

  p {
    margin: 4px 0 0;
    font-size: 12px;
    color: var(--ink-3);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .err {
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    max-width: 420px;
    background: var(--danger-soft);
    color: var(--danger-deep);
    border: 1px solid #f3caca;
    border-radius: 10px;
    padding: 7px 10px;
    font: inherit;
    font-size: 12px;
    cursor: pointer;
    text-align: left;
    transition: background var(--t-fast) var(--ease);

    &:hover {
      background: #fbe2e2;
    }
  }

  .err__icon {
    font-size: 14px;
    flex: 0 0 auto;
  }
  .err__close {
    font-size: 13px;
    flex: 0 0 auto;
    opacity: 0.65;
  }
}

.messages {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 24px max(20px, calc((100% - var(--content-max)) / 2)) 24px;
  scroll-behavior: smooth;
}

// ── 欢迎页 ──────────────────────────────────────────────────
.welcome {
  margin: auto;
  width: 100%;
  max-width: 640px;
  text-align: center;
  animation: rise-in 320ms var(--ease) both;

  &__logo {
    width: 56px;
    height: 56px;
    margin: 0 auto 18px;
    display: grid;
    place-items: center;
    border-radius: 16px;
    background: linear-gradient(145deg, #3b82f6, #1d4ed8);
    color: #fff;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.3),
      0 16px 32px -14px rgba(37, 99, 235, 0.75);

    :deep(svg) {
      width: 28px;
      height: 28px;
    }
  }

  h2 {
    margin: 0 0 8px;
    font-size: 22px;
    font-weight: 680;
    letter-spacing: -0.015em;
    color: var(--ink);
  }

  &__sub {
    margin: 0 auto 24px;
    font-size: 13.5px;
    color: var(--ink-3);
  }

  &__foot {
    margin: 22px 0 0;
    font-size: 12.5px;
    color: var(--ink-4);
  }
}

.suggestions {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  text-align: left;
}

.suggestion {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 14px 14px 13px;
  border: 1px solid var(--line);
  border-radius: var(--r-lg);
  background: var(--surface);
  color: var(--ink);
  font: inherit;
  text-align: left;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
  transition:
    border-color var(--t-fast) var(--ease),
    box-shadow var(--t-fast) var(--ease),
    transform var(--t-fast) var(--ease);

  &:hover {
    border-color: rgba(37, 99, 235, 0.45);
    box-shadow: var(--shadow-md);
    transform: translateY(-2px);

    .suggestion__arrow {
      color: var(--brand);
      transform: translateY(-2px) rotate(45deg);
    }
    .suggestion__icon {
      color: var(--brand);
      background: var(--brand-soft);
    }
  }

  &__icon {
    flex: 0 0 30px;
    width: 30px;
    height: 30px;
    display: grid;
    place-items: center;
    border-radius: 9px;
    background: var(--surface-3);
    color: var(--ink-2);
    font-size: 16px;
    transition:
      background var(--t-fast) var(--ease),
      color var(--t-fast) var(--ease);
  }

  &__body {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  &__text {
    font-size: 13px;
    font-weight: 600;
    line-height: 1.45;
    color: var(--ink);
  }

  &__hint {
    font-size: 11.5px;
    color: var(--ink-4);
  }

  &__arrow {
    flex: 0 0 auto;
    font-size: 14px;
    color: var(--ink-4);
    transform: rotate(45deg);
    transition:
      color var(--t-fast) var(--ease),
      transform var(--t-fast) var(--ease);
  }
}

// ── 思考状态 ────────────────────────────────────────────────
.thinking {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.avatar-thinking {
  flex: 0 0 34px;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  background: linear-gradient(145deg, #3b82f6, #1d4ed8);
  color: #fff;
  margin-top: 2px;
  opacity: 0.85;

  :deep(svg) {
    width: 18px;
    height: 18px;
  }
}

.thinking__bubble {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border: 1px solid var(--line);
  border-radius: 4px 16px 16px 16px;
  background: var(--surface);
  box-shadow: var(--shadow-sm);
  font-size: 13px;
  color: var(--ink-2);
}

@media (max-width: 860px) {
  .chat-head p {
    display: none;
  }
  .suggestions {
    grid-template-columns: 1fr;
  }
  .messages {
    padding: 16px 14px;
  }
}
</style>
