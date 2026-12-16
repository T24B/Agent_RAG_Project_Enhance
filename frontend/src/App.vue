<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { RouterLink, RouterView, useRoute } from "vue-router";
import { getHealth } from "@/api/settings";
import Icon from "@/components/Icon.vue";

const backendOk = ref<boolean | null>(null);
const route = useRoute();

const pageTitle = computed(() => {
  switch (route.name) {
    case "knowledge":
      return "知识库管理";
    case "settings":
      return "模型设置";
    case "chat":
      return "知识库问答";
  }
});

onMounted(async () => {
  try {
    const h = await getHealth();
    backendOk.value = h.status === "ok";
  } catch {
    backendOk.value = false;
  }
});
</script>

<template>
  <div class="shell">
    <aside class="rail">
      <div class="rail-brand">
        <span class="rail-logo">
          <Icon name="book" />
        </span>
        <span class="rail-brand-text">
          <strong>Agent RAG</strong>
          <small>企业知识库</small>
        </span>
      </div>

      <nav class="rail-nav">
        <span class="rail-nav__label">工作台</span>
        <RouterLink to="/" class="rail-link" active-class="active">
          <Icon name="chat" class="rail-link__icon" />
          知识库问答
        </RouterLink>
        <RouterLink to="/knowledge" class="rail-link" active-class="active">
          <Icon name="folder" class="rail-link__icon" />
          知识库管理
        </RouterLink>
        <RouterLink to="/settings" class="rail-link" active-class="active">
          <Icon name="gear" class="rail-link__icon" />
          模型设置
        </RouterLink>
      </nav>

      <div class="rail-foot">
        <div
          class="rail-status"
          :class="{
            'is-bad': backendOk === false,
            'is-pending': backendOk === null,
          }"
        >
          <span class="rail-status__dot" />
          <span class="rail-status__text">
            {{
              backendOk === null
                ? "后端检测中…"
                : backendOk
                  ? "后端服务已连接"
                  : "后端未连接 · 127.0.0.1:8000"
            }}
          </span>
        </div>
        <p class="rail-foot__note">Agent RAG v1.0</p>
      </div>
    </aside>

    <div class="workspace">
      <header class="crumbbar">
        <span class="crumbbar__root">Agent RAG</span>
        <span class="crumbbar__sep">/</span>
        <span class="crumbbar__cur">{{ pageTitle }}</span>
      </header>
      <main class="content">
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </main>
    </div>
  </div>
</template>

<style scoped lang="scss">
.shell {
  height: 100dvh;
  display: flex;
  background: var(--bg);
}

// ── 左侧轨栏 ────────────────────────────────────────────────
.rail {
  width: var(--rail-w);
  flex: 0 0 var(--rail-w);
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, var(--rail-2), var(--rail) 40%);
  color: var(--rail-ink);
  border-right: 1px solid rgba(0, 0, 0, 0.35);
  position: relative;
  z-index: 20;

  &-brand {
    display: flex;
    align-items: center;
    gap: 11px;
    padding: 20px 18px 18px;
    border-bottom: 1px solid var(--rail-line);
  }

  &-logo {
    width: 36px;
    height: 36px;
    flex: 0 0 36px;
    display: grid;
    place-items: center;
    border-radius: 10px;
    background: linear-gradient(145deg, #3b82f6, #1d4ed8);
    color: #fff;
    font-size: 18px;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.25),
      0 8px 18px -8px rgba(59, 130, 246, 0.7);

    :deep(svg) {
      width: 19px;
      height: 19px;
    }
  }

  &-brand-text {
    display: flex;
    flex-direction: column;
    line-height: 1.25;

    strong {
      font-size: 15px;
      font-weight: 650;
      letter-spacing: 0.01em;
      color: var(--rail-ink-strong);
    }
    small {
      font-size: 11.5px;
      color: var(--rail-ink);
      letter-spacing: 0.08em;
    }
  }

  &-nav {
    flex: 1;
    padding: 16px 12px;
    display: flex;
    flex-direction: column;
    gap: 3px;
    overflow-y: auto;

    &__label {
      padding: 2px 10px 8px;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: #5b6675;
    }
  }

  &-link {
    position: relative;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 11px;
    border-radius: 9px;
    color: var(--rail-ink);
    text-decoration: none;
    font-size: 13.5px;
    font-weight: 500;
    transition:
      background var(--t-fast) var(--ease),
      color var(--t-fast) var(--ease);

    &__icon {
      font-size: 17px;
    }

    &:hover {
      background: rgba(255, 255, 255, 0.05);
      color: var(--rail-ink-strong);
    }

    &.active {
      background: rgba(59, 130, 246, 0.16);
      color: #fff;

      &::before {
        content: "";
        position: absolute;
        left: -12px;
        top: 50%;
        transform: translateY(-50%);
        width: 3px;
        height: 18px;
        border-radius: 0 3px 3px 0;
        background: #3b82f6;
        box-shadow: 0 0 10px rgba(59, 130, 246, 0.8);
      }
    }
  }

  &-foot {
    padding: 14px 16px 16px;
    border-top: 1px solid var(--rail-line);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  &-status {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 12px;
    color: #7ee2b8;

    &__dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #34d399;
      box-shadow: 0 0 8px rgba(52, 211, 153, 0.9);
      flex: 0 0 auto;
    }

    &.is-pending {
      color: var(--rail-ink);
      .rail-status__dot {
        background: var(--ink-3);
        box-shadow: none;
        animation: pulse-dot 1.1s ease-in-out infinite;
      }
    }

    &.is-bad {
      color: #fda4a4;
      .rail-status__dot {
        background: #f87171;
        box-shadow: 0 0 8px rgba(248, 113, 113, 0.9);
      }
    }
  }

  &-foot__note {
    margin: 0;
    font-size: 11px;
    color: #4d5765;
    letter-spacing: 0.04em;
  }
}

@keyframes pulse-dot {
  0%,
  100% {
    opacity: 0.35;
  }
  50% {
    opacity: 1;
  }
}

// ── 右侧工作区 ──────────────────────────────────────────────
.workspace {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.crumbbar {
  height: 48px;
  flex: 0 0 48px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 24px;
  background: rgba(255, 255, 255, 0.75);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  z-index: 10;

  &__root {
    color: var(--ink-3);
    font-weight: 550;
  }
  &__sep {
    color: var(--ink-4);
  }
  &__cur {
    color: var(--ink);
    font-weight: 600;
  }
}

.content {
  flex: 1;
  min-height: 0;
  position: relative;
}

// 路由切换过渡
.page-enter-active,
.page-leave-active {
  transition:
    opacity var(--t-med) var(--ease),
    transform var(--t-med) var(--ease);
}
.page-enter-from {
  opacity: 0;
  transform: translateY(6px);
}
.page-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

// 窄屏：轨栏收成顶部横条
@media (max-width: 860px) {
  .shell {
    flex-direction: column;
  }
  .rail {
    width: 100%;
    flex: 0 0 auto;
    flex-direction: row;
    align-items: center;
    padding-right: 12px;

    &-brand {
      border-bottom: 0;
      padding: 12px 14px;
    }
    &-brand-text small {
      display: none;
    }
    &-nav {
      flex-direction: row;
      align-items: center;
      padding: 8px 0;
      overflow-x: auto;

      &__label {
        display: none;
      }
    }
    &-link.active::before {
      display: none;
    }
    &-foot {
      border-top: 0;
      padding: 8px 6px;
      margin-left: auto;
    }
    &-foot__note {
      display: none;
    }
  }
}
</style>
