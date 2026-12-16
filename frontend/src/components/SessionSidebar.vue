<script setup lang="ts">
import { onMounted } from 'vue'
import { useChatStore } from '@/stores/chat'
import { formatTime } from '@/utils/format'
import Icon from '@/components/Icon.vue'

const chat = useChatStore()

onMounted(() => {
  void chat.refreshSessions()
})

async function onNew() {
  try {
    await chat.newSession()
  } catch (e) {
    chat.errorText = e instanceof Error ? e.message : String(e)
  }
}

async function onOpen(id: string) {
  try {
    await chat.openSession(id)
  } catch (e) {
    chat.errorText = e instanceof Error ? e.message : String(e)
  }
}

async function onDelete(id: string) {
  if (!confirm('确认删除该会话？此操作不可恢复。')) return
  try {
    await chat.removeSession(id)
  } catch (e) {
    chat.errorText = e instanceof Error ? e.message : String(e)
  }
}
</script>

<template>
  <aside class="sidebar">
    <div class="sidebar__top">
      <button type="button" class="new-btn" @click="onNew">
        <Icon name="plus" class="new-btn__icon" />
        新建会话
      </button>

      <div class="sidebar__heading">
        <Icon name="history" class="sidebar__heading-icon" />
        <span>历史会话</span>
        <span class="sidebar__count">{{ chat.sessions.length }}</span>
      </div>
    </div>

    <p v-if="!chat.sessions.length" class="empty">
      暂无已保存的会话<br />
      <span>发送一条消息后会自动记录</span>
    </p>

    <ul v-else class="list">
      <li
        v-for="s in chat.sessions"
        :key="s.thread_id"
        class="item"
        :class="{ active: s.thread_id === chat.threadId }"
        @click="onOpen(s.thread_id)"
      >
        <span class="item__dot" />
        <div class="main">
          <div class="title" :title="s.title">{{ s.title }}</div>
          <div class="meta">
            <Icon name="clock" class="meta__icon" />
            {{ formatTime(s.updated_at) }}
          </div>
        </div>
        <button type="button" class="del" title="删除会话" @click.stop="onDelete(s.thread_id)">
          <Icon name="trash" />
        </button>
      </li>
    </ul>

    <div v-if="chat.threadId" class="tid">
      <span class="tid__label">会话 ID</span>
      <code>{{ chat.threadId }}</code>
    </div>
  </aside>
</template>

<style scoped lang="scss">
.sidebar {
  width: 268px;
  flex: 0 0 268px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  border-right: 1px solid var(--line);
  background: var(--surface);
  padding: 16px 14px 12px;
  overflow-y: auto;

  &__top {
    flex: 0 0 auto;
    margin-bottom: 6px;
  }

  &__heading {
    display: flex;
    align-items: center;
    gap: 7px;
    margin: 18px 4px 10px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--ink-3);
    text-transform: uppercase;

    &-icon {
      font-size: 14px;
    }
  }

  &__count {
    margin-left: auto;
    padding: 1px 7px;
    border-radius: 99px;
    background: var(--surface-3);
    color: var(--ink-3);
    font-size: 11px;
    letter-spacing: 0;
  }
}

.new-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  height: 40px;
  border: 1px solid var(--line-strong);
  border-radius: var(--r-md);
  background: var(--surface);
  color: var(--ink);
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background var(--t-fast) var(--ease),
    border-color var(--t-fast) var(--ease),
    box-shadow var(--t-fast) var(--ease),
    transform var(--t-fast) var(--ease);

  &__icon {
    font-size: 15px;
    color: var(--brand);
  }

  &:hover {
    border-color: var(--brand);
    color: var(--brand);
    box-shadow: 0 0 0 3px var(--brand-ring);
  }
  &:active {
    transform: translateY(1px);
  }
}

.empty {
  margin: 6px 4px;
  color: var(--ink-3);
  font-size: 13px;
  line-height: 1.7;

  span {
    font-size: 12px;
    color: var(--ink-4);
  }
}

.list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px 10px 9px 12px;
  border-radius: var(--r-md);
  cursor: pointer;
  transition:
    background var(--t-fast) var(--ease),
    box-shadow var(--t-fast) var(--ease);

  &__dot {
    width: 6px;
    height: 6px;
    flex: 0 0 6px;
    border-radius: 50%;
    background: var(--line-strong);
    transition: background var(--t-fast) var(--ease), box-shadow var(--t-fast) var(--ease);
  }

  &:hover {
    background: var(--surface-2);

    .del {
      opacity: 1;
    }
  }

  &.active {
    background: var(--brand-soft);
    box-shadow: inset 0 0 0 1px rgba(37, 99, 235, 0.16);

    .item__dot {
      background: var(--brand);
      box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.16);
    }
    .title {
      color: var(--brand-deep);
    }
  }

  .main {
    flex: 1;
    min-width: 0;
  }

  .title {
    font-size: 13px;
    font-weight: 550;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .meta {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-top: 2px;
    font-size: 11px;
    color: var(--ink-4);

    &__icon {
      font-size: 11px;
    }
  }

  .del {
    flex: 0 0 auto;
    width: 26px;
    height: 26px;
    display: grid;
    place-items: center;
    border: 0;
    padding: 0;
    border-radius: 7px;
    background: transparent;
    color: var(--ink-4);
    font-size: 14px;
    cursor: pointer;
    opacity: 0;
    transition:
      opacity var(--t-fast) var(--ease),
      background var(--t-fast) var(--ease),
      color var(--t-fast) var(--ease);

    &:hover {
      background: var(--danger-soft);
      color: var(--danger);
    }
  }
}

.tid {
  margin-top: auto;
  padding-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 11px;
  color: var(--ink-4);
  word-break: break-all;

  &__label {
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  code {
    font-size: 11px;
    color: var(--ink-3);
  }
}

@media (max-width: 980px) {
  .sidebar {
    width: 220px;
    flex-basis: 220px;
  }
}
</style>
