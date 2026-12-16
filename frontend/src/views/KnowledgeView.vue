<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useKnowledgeStore } from '@/stores/knowledge'
import Icon from '@/components/Icon.vue'

const kb = useKnowledgeStore()
const selected = ref<string[]>([])
const pendingFiles = ref<File[]>([])
const notice = ref('')
const busy = ref(false)

const SUPPORTED_TEXT = 'pdf, md, markdown, txt, html, htm'

onMounted(() => {
  void kb.refresh()
})

const allUploadNames = computed(() => kb.uploads.map((u) => u.name))
const defaultSelected = computed(() => kb.uploads.filter((u) => !u.in_kb).map((u) => u.name))
const pendingCount = computed(() => kb.uploads.filter((u) => !u.in_kb).length)

function selectAllPending() {
  selected.value = [...allUploadNames.value]
}

function selectPendingOnly() {
  selected.value = [...defaultSelected.value]
}

function clearSelected() {
  selected.value = []
}

function onPickFiles(e: Event) {
  const input = e.target as HTMLInputElement
  pendingFiles.value = input.files ? Array.from(input.files) : []
}

function onDrop(e: DragEvent) {
  const files = e.dataTransfer?.files
  pendingFiles.value = files ? Array.from(files) : []
}

async function onUpload() {
  if (!pendingFiles.value.length) return
  busy.value = true
  notice.value = ''
  try {
    const res = await kb.upload(pendingFiles.value)
    const parts: string[] = []
    if (res.saved.length) parts.push(`成功保存 ${res.saved.length} 个文件到 uploads 目录`)
    if (res.failed.length) {
      parts.push(`失败 ${res.failed.length} 个：` + res.failed.map((f) => `${f.name}（${f.error}）`).join('；'))
    }
    notice.value = parts.join('；')
    pendingFiles.value = []
    selected.value = [...defaultSelected.value]
  } catch (err) {
    notice.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function onImport() {
  if (!selected.value.length) return
  busy.value = true
  notice.value = ''
  try {
    const res = await kb.doImport(selected.value)
    const parts: string[] = []
    if (res.imported.length) {
      parts.push(`成功导入 ${res.imported.length} 个文件：` + res.imported.map((i) => `${i.name}(${i.chunks} chunks)`).join('、'))
    }
    if (res.skipped.length) parts.push(`跳过 ${res.skipped.length} 个重名文件：${res.skipped.join('、')}`)
    if (res.failed.length) {
      parts.push(`导入失败 ${res.failed.length} 个：` + res.failed.map((f) => `${f.name}: ${f.error}`).join('；'))
    }
    notice.value = parts.join('；') || '导入完成（无变化）'
  } catch (err) {
    notice.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function onDeleteDoc(source: string) {
  if (!confirm(`确认删除已入库文档「${source}」？将同时删除 uploads 源文件。`)) return
  busy.value = true
  notice.value = ''
  try {
    const res = await kb.removeDocument(source)
    notice.value = `已删除 ${source}（${res.deleted_chunks} chunks）`
  } catch (err) {
    notice.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function onDeleteUpload(name: string) {
  if (!confirm(`确认删除待入库文件「${name}」？`)) return
  busy.value = true
  try {
    await kb.removeUpload(name)
    selected.value = selected.value.filter((n) => n !== name)
    notice.value = `已删除上传文件 ${name}`
  } catch (err) {
    notice.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}

async function onRebuild() {
  if (!confirm('确认要重建索引吗？此操作会清空当前知识库并从 uploads 重新入库，不可恢复！')) return
  busy.value = true
  notice.value = ''
  try {
    const res = await kb.doRebuild()
    notice.value = `重建完成：成功入库 ${res.success_count} 个文件，共 ${res.total_chunks} chunks`
  } catch (err) {
    notice.value = err instanceof Error ? err.message : String(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="page-inner">
      <header class="page-head">
        <span class="page-head__eyebrow">Knowledge Base</span>
        <h1>知识库管理</h1>
        <p>上传只落盘不自动入库，需在下方勾选导入；删除 / 重建为人工操作，不经过 Agent。</p>
      </header>

      <div v-if="kb.errorText" class="alert alert-error">
        <Icon name="alert" class="alert__icon" />
        <span>{{ kb.errorText }}</span>
      </div>
      <div v-if="notice" class="alert">
        <Icon name="info" class="alert__icon" />
        <span>{{ notice }}</span>
      </div>

      <div class="stats">
        <div class="stat">
          <span class="stat__icon"><Icon name="database" /></span>
          <div>
            <div class="stat__value">{{ kb.kbFiles.length }}</div>
            <div class="stat__label">已入库文档</div>
          </div>
        </div>
        <div class="stat">
          <span class="stat__icon"><Icon name="layers" /></span>
          <div>
            <div class="stat__value">{{ kb.totalChunks }}</div>
            <div class="stat__label">向量片段 chunks</div>
          </div>
        </div>
        <div class="stat">
          <span class="stat__icon"><Icon name="upload" /></span>
          <div>
            <div class="stat__value">{{ pendingCount }}</div>
            <div class="stat__label">待入库文件</div>
          </div>
        </div>
      </div>

      <section class="card">
        <h2 class="card__title">
          <Icon name="database" />
          当前知识库
        </h2>
        <p class="card__desc">共 {{ kb.kbFiles.length }} 个文档，{{ kb.totalChunks }} 个 chunk</p>
        <p v-if="!kb.kbFiles.length" class="empty-state">
          <Icon name="folder" />
          <span>知识库为空，请先上传并导入文档</span>
        </p>
        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>文档</th>
                <th style="width: 120px">片段数</th>
                <th style="width: 90px; text-align: right">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="f in kb.kbFiles" :key="f.source">
                <td>
                  <span class="file-cell">
                    <Icon name="file" class="file-cell__icon" />
                    <code>{{ f.name }}</code>
                  </span>
                </td>
                <td><span class="pill pill--ok">{{ f.chunks }} chunks</span></td>
                <td style="text-align: right">
                  <button type="button" class="btn small danger" :disabled="busy" @click="onDeleteDoc(f.source)">
                    <Icon name="trash" class="btn__icon" />
                    删除
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="card">
        <h2 class="card__title">
          <Icon name="upload" />
          上传文档
        </h2>
        <p class="card__desc">支持格式：{{ SUPPORTED_TEXT }}。上传后请到下方「已上传文件」中勾选并导入。</p>

        <label
          class="dropzone"
          :class="{ 'has-files': pendingFiles.length }"
          @dragover.prevent
          @drop.prevent="onDrop"
        >
          <input
            type="file"
            multiple
            class="dropzone__input"
            :accept="'.pdf,.md,.markdown,.txt,.html,.htm'"
            @change="onPickFiles"
          />
          <span class="dropzone__icon"><Icon name="upload" /></span>
          <template v-if="pendingFiles.length">
            <span class="dropzone__title">已选择 {{ pendingFiles.length }} 个文件</span>
            <span class="dropzone__hint">{{ pendingFiles.map((f) => f.name).join('、') }}</span>
          </template>
          <template v-else>
            <span class="dropzone__title">点击选择文件，或将文件拖到此处</span>
            <span class="dropzone__hint">支持批量上传 · {{ SUPPORTED_TEXT }}</span>
          </template>
        </label>

        <div class="row">
          <button type="button" class="btn primary" :disabled="busy || !pendingFiles.length" @click="onUpload">
            <Icon name="check" class="btn__icon" />
            保存到 uploads 目录{{ pendingFiles.length ? `（${pendingFiles.length} 个）` : '' }}
          </button>
        </div>
      </section>

      <section class="card">
        <h2 class="card__title">
          <Icon name="layers" />
          已上传文件 &amp; 待入库选择
        </h2>
        <p v-if="!kb.uploads.length" class="empty-state">
          <Icon name="folder" />
          <span>uploads 目录为空，请先上传文件</span>
        </p>
        <template v-else>
          <p class="card__desc">uploads 目录中共 {{ kb.uploads.length }} 个文件，勾选后导入知识库。</p>
          <div class="table-wrap">
            <table class="table">
              <thead>
                <tr>
                  <th style="width: 44px">选</th>
                  <th>文件</th>
                  <th style="width: 140px">状态</th>
                  <th style="width: 90px; text-align: right">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="u in kb.uploads" :key="u.name" :class="{ 'is-checked': selected.includes(u.name) }">
                  <td>
                    <label class="check">
                      <input v-model="selected" type="checkbox" :value="u.name" />
                      <span class="check__box"><Icon name="check" /></span>
                    </label>
                  </td>
                  <td>
                    <span class="file-cell">
                      <Icon name="file" class="file-cell__icon" />
                      <code>{{ u.name }}</code>
                      <span class="file-cell__ext">.{{ u.ext }}</span>
                    </span>
                  </td>
                  <td>
                    <span class="pill" :class="u.in_kb ? 'pill--ok' : 'pill--wait'">
                      {{ u.in_kb ? '已入库' : '未入库' }}
                    </span>
                  </td>
                  <td style="text-align: right">
                    <button type="button" class="btn small danger" :disabled="busy" @click="onDeleteUpload(u.name)">
                      <Icon name="trash" class="btn__icon" />
                      删除
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="row row--between">
            <div class="row__group">
              <button type="button" class="btn small" :disabled="busy" @click="selectPendingOnly">
                默认全选未入库
              </button>
              <button type="button" class="btn small" :disabled="busy" @click="selectAllPending">全选</button>
              <button type="button" class="btn small" :disabled="busy" @click="clearSelected">全不选</button>
            </div>
            <button type="button" class="btn primary" :disabled="busy || !selected.length" @click="onImport">
              <Icon name="check" class="btn__icon" />
              导入选中文件到知识库{{ selected.length ? `（${selected.length}）` : '' }}
            </button>
          </div>
        </template>
      </section>

      <section class="card danger-zone">
        <h2 class="card__title">
          <Icon name="refresh" />
          重建索引
        </h2>
        <p class="card__desc">清空当前知识库，从 uploads 目录重新入库所有文件。危险操作，请确认后执行。</p>
        <button type="button" class="btn danger solid" :disabled="busy" @click="onRebuild">
          <Icon name="alert" class="btn__icon" />
          重建索引
        </button>
      </section>
    </div>
  </div>
</template>

<style scoped lang="scss">
.page-head {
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
    max-width: 680px;
    color: var(--ink-3);
    font-size: 13.5px;
  }
}

// ── 统计卡 ──────────────────────────────────────────────────
.stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}

.stat {
  display: flex;
  align-items: center;
  gap: 13px;
  padding: 16px 18px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--r-lg);
  box-shadow: var(--shadow-sm);
  transition:
    border-color var(--t-med) var(--ease),
    box-shadow var(--t-med) var(--ease);

  &:hover {
    border-color: var(--line-strong);
    box-shadow: var(--shadow-md);
  }

  &__icon {
    flex: 0 0 40px;
    width: 40px;
    height: 40px;
    display: grid;
    place-items: center;
    border-radius: 11px;
    background: var(--brand-soft);
    color: var(--brand);
    font-size: 18px;
  }

  &__value {
    font-size: 20px;
    font-weight: 700;
    line-height: 1.2;
    letter-spacing: -0.02em;
    color: var(--ink);
  }

  &__label {
    margin-top: 2px;
    font-size: 12px;
    color: var(--ink-3);
  }
}

// ── 表格补充 ────────────────────────────────────────────────
.table-wrap {
  overflow-x: auto;
  margin: 0 -4px;
}

.file-cell {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-width: 0;

  &__icon {
    font-size: 15px;
    color: var(--ink-3);
    flex: 0 0 auto;
  }

  &__ext {
    color: var(--ink-4);
    font-size: 11.5px;
    white-space: nowrap;
  }
}

tr.is-checked {
  background: var(--brand-soft) !important;
}

.check {
  position: relative;
  display: inline-grid;
  place-items: center;
  width: 18px;
  height: 18px;
  cursor: pointer;

  input {
    position: absolute;
    inset: 0;
    margin: 0;
    opacity: 0;
    cursor: pointer;
  }

  &__box {
    width: 18px;
    height: 18px;
    display: grid;
    place-items: center;
    border: 1.5px solid var(--line-strong);
    border-radius: 5px;
    background: var(--surface);
    color: transparent;
    transition:
      background var(--t-fast) var(--ease),
      border-color var(--t-fast) var(--ease),
      color var(--t-fast) var(--ease);

    :deep(svg) {
      width: 11px;
      height: 11px;
      stroke-width: 2.6;
    }
  }

  input:checked + &__box {
    background: var(--brand);
    border-color: var(--brand);
    color: #fff;
  }
  input:focus-visible + &__box {
    box-shadow: 0 0 0 3px var(--brand-ring);
  }
}

// ── 拖拽上传 ────────────────────────────────────────────────
.dropzone {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 28px 18px;
  border: 1.5px dashed var(--line-strong);
  border-radius: var(--r-lg);
  background: var(--surface-2);
  text-align: center;
  cursor: pointer;
  transition:
    border-color var(--t-fast) var(--ease),
    background var(--t-fast) var(--ease);

  &:hover {
    border-color: var(--brand);
    background: var(--brand-soft);

    .dropzone__icon {
      color: var(--brand);
      transform: translateY(-2px);
    }
  }

  &.has-files {
    border-style: solid;
    border-color: rgba(37, 99, 235, 0.4);
    background: var(--brand-soft);
  }

  &__input {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    opacity: 0;
    cursor: pointer;
  }

  &__icon {
    display: grid;
    place-items: center;
    width: 40px;
    height: 40px;
    margin-bottom: 4px;
    border-radius: 12px;
    background: var(--surface);
    border: 1px solid var(--line);
    color: var(--ink-2);
    font-size: 18px;
    transition:
      color var(--t-fast) var(--ease),
      transform var(--t-fast) var(--ease);
  }

  &__title {
    font-size: 13.5px;
    font-weight: 600;
    color: var(--ink);
  }

  &__hint {
    max-width: 100%;
    font-size: 12px;
    color: var(--ink-3);
    word-break: break-all;
  }
}

// ── 操作行 ──────────────────────────────────────────────────
.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 14px;

  &--between {
    justify-content: space-between;
  }

  &__group {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
}

// ── 空状态 ──────────────────────────────────────────────────
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin: 0;
  padding: 24px 0;
  border: 1px dashed var(--line);
  border-radius: var(--r-md);
  background: var(--surface-2);
  color: var(--ink-3);
  font-size: 13px;

  :deep(svg) {
    font-size: 16px;
    color: var(--ink-4);
  }
}

// ── 危险区 ──────────────────────────────────────────────────
.danger-zone {
  border-color: #f3d2d2;
  background: linear-gradient(180deg, #fffafa, #fff);

  .card__title {
    color: var(--danger-deep);

    :deep(svg) {
      color: var(--danger);
    }
  }

  &:hover {
    border-color: #eab8b8;
    box-shadow: var(--shadow-md);
  }
}

@media (max-width: 760px) {
  .stats {
    grid-template-columns: 1fr;
  }
  .row--between {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
