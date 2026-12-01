<template>
  <Teleport to="body">
    <Transition name="companion-panel">
      <section
        v-if="open"
        id="site-companion-dialog"
        ref="dialog"
        class="companion-dialog"
        :class="{ 'companion-dialog--compact': windowRect.height < 420, 'companion-dialog--interacting': interaction }"
        :style="dialogStyle"
        role="dialog"
        aria-label="壹企经纬智能助手"
        @keydown.esc.stop="close"
        @pointermove="moveInteraction"
        @pointerup="endInteraction"
        @pointercancel="endInteraction"
        @lostpointercapture="endInteraction"
      >
        <header class="companion-header">
          <div
            class="companion-heading"
            :class="{ 'companion-heading--draggable': canMove }"
            :tabindex="canMove ? 0 : undefined"
            :title="canMove ? '拖动标题栏移动窗口' : undefined"
            :aria-description="canMove ? '可以使用方向键移动窗口' : undefined"
            @pointerdown="startInteraction($event, 'move')"
            @keydown="adjustWithKeys($event, 'move')"
          >
            <GripVertical v-if="canMove" class="companion-drag-indicator" :size="16" aria-hidden="true" />
            <span class="companion-avatar"><img :src="robotImage" alt="" width="40" height="40" draggable="false" /></span>
            <div class="companion-heading-copy">
              <strong>经纬小助手</strong><small>{{ status.modelReady ? 'DeepSeek 已连接 · 问政策、案例与平台' : '站内检索可用 · DeepSeek 待配置' }}</small>
            </div>
          </div>
          <button
            type="button" class="companion-icon-button companion-expand"
            :title="expanded ? '还原窗口' : '放大窗口'"
            :aria-label="expanded ? '还原窗口' : '放大窗口'"
            @click="toggleExpanded"
          >
            <Minimize2 v-if="expanded" :size="17" /><Maximize2 v-else :size="17" />
          </button>
          <button type="button" class="companion-icon-button" aria-label="关闭对话" title="关闭对话" @click="close"><X :size="19" /></button>
        </header>
        <div ref="feed" class="companion-feed" aria-live="polite">
          <div class="companion-message companion-message-assistant">
            <span class="companion-message-label">经纬小助手</span>
            <p>你好！我可以帮你查找站内的政策、案例、高校 OPC 和平台资料。找到的资料会附上可点击的链接。</p>
          </div>
          <div v-for="(item, index) in messages" :key="index" class="companion-message" :class="`companion-message-${item.role}`">
            <span class="companion-message-label">{{ item.role === 'user' ? '你' : '经纬小助手' }}</span>
            <p v-if="item.role === 'user' || markdownFailed">{{ item.content }}</p>
            <div v-else-if="markdownRenderer" class="companion-answer" v-html="renderedAnswers[index]"></div>
            <p v-else>正在排版回答…</p>
            <div v-if="item.references?.length" class="companion-references">
              <span>相关资料</span>
              <a v-for="(ref, refIndex) in item.references" :key="refIndex" :href="safeLink(ref.url)" :target="ref.url?.startsWith('http') ? '_blank' : undefined" rel="noopener noreferrer">
                <span class="companion-reference-copy">
                  <span>{{ ref.title }}</span>
                  <small v-if="materialLabels[ref.materialType]">
                    {{ materialLabels[ref.materialType] }}{{ ref.page ? ` · 第 ${ref.page} 页` : '' }}
                  </small>
                </span>
                <ArrowUpRight :size="14" />
              </a>
            </div>
            <section
              v-if="!loading && item.role === 'assistant' && index === messages.length - 1 && item.followUpQuestions?.length"
              class="companion-follow-ups"
              aria-label="继续追问"
            >
              <h3>继续追问</h3>
              <div class="companion-suggestions">
                <button v-for="question in item.followUpQuestions" :key="question" type="button" @click="ask(question)">
                  <span>{{ question }}</span><ArrowUpRight :size="15" aria-hidden="true" />
                </button>
              </div>
            </section>
          </div>
          <div v-if="loading" class="companion-thinking"><span></span><span></span><span></span><em>正在整理资料</em></div>
          <p v-if="error" class="companion-error" role="alert">{{ error }}</p>
          <div v-if="messages.length === 0" class="companion-suggestions">
            <button v-for="question in suggestions" :key="question" type="button" @click="ask(question)">{{ question }} <ArrowUpRight :size="14" /></button>
          </div>
        </div>
        <div class="companion-compose">
          <div class="companion-modes" aria-label="检索范围">
            <button type="button" :class="{ active: mode === 'auto' }" @click="mode = 'auto'">智能</button>
            <button type="button" :class="{ active: mode === 'site' }" @click="mode = 'site'"><Database :size="13" />站内</button>
            <button type="button" :class="{ active: mode === 'web' }" :disabled="!status.webReady" :title="status.webReady ? '联网搜索' : '联网搜索尚未配置'" @click="mode = 'web'"><Globe2 :size="13" />联网</button>
            <button v-if="messages.length" type="button" class="companion-clear" aria-label="清空本次对话" title="清空本次对话" @click="clear"><RotateCcw :size="14" /></button>
          </div>
          <form class="companion-input-row" @submit.prevent="ask()">
            <textarea v-model="draft" :rows="windowRect.height < 420 ? 1 : 2" maxlength="500" placeholder="想了解什么？输入你的问题…" aria-label="输入问题" @keydown.enter.exact.prevent="ask()"></textarea>
            <button type="submit" :disabled="loading || !draft.trim()" aria-label="发送问题"><Send :size="17" /></button>
          </form>
          <small class="companion-hint">资料请以原始页面为准 · 访客每 10 分钟最多提问 8 次</small>
        </div>
        <button
          v-if="canResize"
          type="button" class="companion-resize"
          aria-label="调整窗口大小，可使用方向键" title="拖动调整窗口大小"
          @pointerdown="startInteraction($event, 'resize')"
          @keydown="adjustWithKeys($event, 'resize')"
        ><MoveDiagonal :size="16" aria-hidden="true" /></button>
      </section>
    </Transition>
  </Teleport>
  <div class="site-companion" :class="{ 'site-companion--open': open }">
    <button ref="launcher" class="companion-launcher" type="button" :aria-label="open ? '关闭智能助手' : '打开智能助手'" :aria-expanded="open" aria-controls="site-companion-dialog" @click="toggle">
      <img v-if="!open" class="companion-launcher-robot" :src="robotImage" alt="" width="60" height="60" decoding="async" draggable="false" />
      <X v-else :size="24" />
    </button>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import { ArrowUpRight, Database, Globe2, GripVertical, Maximize2, Minimize2, MoveDiagonal, RotateCcw, Send, X } from 'lucide-vue-next'
import { askCompanion, getCompanionStatus } from '@/api/companion'
import { useCompanionWindow } from '@/composables/useCompanionWindow'

const STORAGE_KEY = 'opc_companion_session_v1'
const robotImage = `${import.meta.env.BASE_URL}media/companion-robot.webp`
const materialLabels = {
  policy_full_text: '政策全文',
  policy_reprint: '政策转载全文',
  policy_summary: '政策摘要',
  case_summary: '已核验案例资料',
  university_verified: '已核验高校资料',
  platform_directory: '平台目录',
  platform_pending: '平台目录线索（待核验）',
  news_report: '新闻报道',
  press_conference: '发布会实录',
}
const suggestions = ['有哪些 OPC 相关政策？', '找一些创业案例', '有哪些高校 OPC 资料？']
const open = ref(false)
const launcher = ref(null)
const dialog = ref(null)
const feed = ref(null)
const {
  rect: windowRect, style: dialogStyle, canMove, canResize, expanded, interaction, syncViewport, toggleExpanded,
  startInteraction, moveInteraction, endInteraction, adjustWithKeys,
} = useCompanionWindow(launcher)
const draft = ref('')
const mode = ref('auto')
const loading = ref(false)
const error = ref('')
const markdownRenderer = shallowRef(null)
const markdownFailed = ref(false)
const status = ref({ modelReady: false, webReady: false })
const restore = () => {
  try {
    const stored = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || '[]')
    return Array.isArray(stored) ? stored.slice(-20) : []
  } catch { return [] }
}
const messages = ref(restore())
const renderedAnswers = computed(() => messages.value.map(item => (
  item.role === 'assistant' ? markdownRenderer.value?.(item.content) : ''
)))
watch(messages, (value) => {
  try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value.slice(-20))) } catch { /* private mode */ }
  nextTick(() => {
    const container = feed.value
    if (!container) return
    const bubbles = container.querySelectorAll('.companion-message')
    const latest = value.at(-1)?.role === 'assistant' ? bubbles[bubbles.length - 1] : null
    if (!latest) {
      container.scrollTop = container.scrollHeight
      return
    }
    const position = latest.getBoundingClientRect().top - container.getBoundingClientRect().top
    container.scrollTop += position - 12
  })
}, { deep: true })
const safeLink = (url) => typeof url === 'string' && (/^https?:\/\//i.test(url) || /^\/(?!\/)/.test(url)) ? url : '/'
const close = () => {
  endInteraction()
  open.value = false
  nextTick(() => launcher.value?.focus({ preventScroll: true }))
}
const toggle = async (event) => {
  if (open.value) {
    close()
    return
  }
  syncViewport()
  open.value = true
  nextTick(() => {
    if (event?.detail === 0) {
      const selector = canMove.value ? '.companion-heading' : '.companion-expand'
      dialog.value?.querySelector(selector)?.focus({ preventScroll: true })
    }
    if (feed.value) feed.value.scrollTop = feed.value.scrollHeight
  })
  if (!markdownRenderer.value) {
    import('@/utils/safeMarkdown').then(({ renderSafeMarkdown }) => {
      markdownRenderer.value = renderSafeMarkdown
      markdownFailed.value = false
    }).catch(() => { markdownFailed.value = true })
  }
  try { status.value = await getCompanionStatus() } catch { /* Chat remains available if status is delayed. */ }
}
const clear = () => { messages.value = []; error.value = '' }
const ask = async (suggestion) => {
  const question = (suggestion || draft.value).trim()
  if (!question || loading.value) return
  const history = messages.value.slice(-6).map(item => ({ role: item.role, content: item.content.slice(0, 500) }))
  if (!suggestion) draft.value = ''
  error.value = ''
  messages.value.push({ role: 'user', content: question })
  loading.value = true
  try {
    const reply = await askCompanion({ message: question, mode: mode.value, history })
    messages.value.push({
      role: 'assistant',
      content: reply.answer,
      references: reply.references || [],
      followUpQuestions: reply.followUpQuestions || [],
    })
  } catch (cause) {
    error.value = cause?.response?.data?.message || cause?.message || '暂时无法回答，请稍后重试'
  } finally { loading.value = false }
}
</script>

<style scoped>
.site-companion { position: fixed; right: 25px; bottom: 82px; z-index: 90; font-family: inherit; }
.companion-launcher { position: relative; width: 64px; height: 64px; display: grid; place-items: center; padding: 0; border: 0; border-radius: 22px; background: transparent; color: #dffbf3; box-shadow: none; cursor: pointer; animation: companion-float 4s ease-in-out infinite; transition: background-color .18s ease; }
.companion-launcher:hover { background: transparent; }
.companion-launcher:focus-visible { outline: 2px solid var(--accent, #008e86); outline-offset: 3px; }
.companion-launcher[aria-expanded="true"] { border: 1px solid var(--line-strong); background: var(--paper); color: var(--ink); box-shadow: 0 6px 18px oklch(27% 0.016 154 / .13); animation: none; }
.companion-launcher[aria-expanded="true"]:hover { background: var(--accent-soft); }
.companion-launcher-robot { display: block; width: 100%; height: 100%; min-width: 0; max-width: 60px; max-height: 60px; object-fit: contain; pointer-events: none; }
.companion-dialog { position: fixed; z-index: 92; display: grid; grid-template-rows: auto minmax(0,1fr) auto; box-sizing: border-box; overflow: hidden; border: 1px solid var(--line-strong); border-radius: 18px; background: var(--paper); box-shadow: 0 18px 54px oklch(27% 0.016 154 / .15); font-family: var(--font-ui, inherit); }
.companion-dialog--interacting { user-select: none; }
.companion-header { display: flex; align-items: center; gap: 8px; padding: 12px 13px; border-bottom: 1px solid var(--line); background: var(--soft); color: var(--ink); }
.companion-heading { display: flex; flex: 1; min-width: 0; align-items: center; gap: 8px; align-self: stretch; border-radius: 8px; }
.companion-heading--draggable { cursor: grab; touch-action: none; user-select: none; }
.companion-heading--draggable:active { cursor: grabbing; }
.companion-drag-indicator { flex: none; color: var(--muted); }
.companion-header .companion-avatar { display: grid; flex: none; place-items: center; width: 42px; height: 42px; overflow: hidden; border: 1px solid var(--line); border-radius: 11px; background: var(--accent-soft); }
.companion-avatar img { display: block; width: 40px; height: 40px; object-fit: contain; transform: translateY(5px) scale(1.44); pointer-events: none; }
.companion-heading-copy { display: grid; gap: 3px; min-width: 0; }
.companion-header strong { font-size: 16px; letter-spacing: .02em; }
.companion-header small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 11px; color: var(--muted); }
.companion-icon-button { display: grid; flex: none; place-items: center; width: 34px; height: 34px; padding: 0; border: 1px solid var(--line); border-radius: 50%; background: var(--paper); color: var(--text); cursor: pointer; }
.companion-icon-button:hover { background: var(--accent-soft); }
.companion-heading:focus-visible, .companion-icon-button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.companion-resize { position: absolute; inset: auto auto 4px 4px; display: grid; place-items: center; width: 26px; height: 26px; padding: 0; border: 0; border-radius: 7px; color: var(--muted, #557073); background: transparent; cursor: nesw-resize; touch-action: none; }
.companion-resize:hover, .companion-resize:active { background: var(--accent-soft, #dff8f4); color: var(--ink, #123741); }
.companion-resize:focus-visible { outline: 2px solid var(--accent, #008e86); outline-offset: 1px; }
.companion-feed { overflow: auto; display: flex; flex-direction: column; gap: 15px; padding: 20px 17px; background: var(--paper); scrollbar-color: var(--line-strong) transparent; }
.companion-message { max-width: 91%; align-self: flex-start; }
.companion-message-user { align-self: flex-end; }
.companion-message-label { display: block; margin: 0 0 6px 4px; color: var(--muted); font-size: 11px; font-weight: 700; }
.companion-message-user .companion-message-label { text-align: right; margin-right: 4px; }
.companion-message-assistant { width: 100%; max-width: 100%; }
.companion-message > p, .companion-answer { margin: 0; padding: 12px 14px; border: 1px solid var(--line, #d9e8e9); border-radius: 5px 15px 15px 15px; background: var(--paper, #fcfefe); color: var(--ink, #123741); font-size: 14px; line-height: 1.75; overflow-wrap: anywhere; }
.companion-message > p { white-space: pre-wrap; }
.companion-message-user > p { border-color: var(--line); border-radius: 15px 5px 15px 15px; background: var(--accent-soft); }
.companion-answer { overflow-x: auto; }
.companion-answer > :deep(*) { margin: 0; }
.companion-answer > :deep(* + *) { margin-top: 10px; }
.companion-answer :deep(:is(h1, h2, h3, h4, h5, h6)) { font-size: 1.12em; line-height: 1.45; font-weight: 700; }
.companion-answer :deep(:is(ul, ol)) { padding-inline-start: 1.4em; }
.companion-answer :deep(li + li) { margin-top: 4px; }
.companion-answer :deep(li > p) { margin: 0; }
.companion-answer :deep(strong) { font-weight: 750; }
.companion-answer :deep(a) { color: var(--accent, #087d7c); text-decoration: underline; text-underline-offset: .18em; }
.companion-answer :deep(:is(pre, blockquote, code)) { background: var(--canvas, #f3f9f8); }
.companion-answer :deep(:is(pre, blockquote)) { border: 1px solid var(--line, #d9e8e9); border-radius: 8px; padding: 8px 10px; }
.companion-answer :deep(pre) { overflow: auto; }
.companion-answer :deep(blockquote > :last-child) { margin-bottom: 0; }
.companion-answer :deep(table) { border-collapse: collapse; }
.companion-answer :deep(:is(th, td)) { border: 1px solid var(--line, #d9e8e9); padding: 4px 7px; }
.companion-references { display: grid; gap: 6px; margin: 10px 0 0; }
.companion-references > span { color: var(--muted); font-size: 11px; font-weight: 700; }
.companion-references a { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 10px; border: 1px solid var(--line); border-radius: 9px; color: var(--accent); font-size: 12px; text-decoration: none; }
.companion-references a span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.companion-reference-copy { display: grid; gap: 2px; min-width: 0; }
.companion-reference-copy small { color: var(--muted); font-size: 11px; }
.companion-references a svg { flex-shrink: 0; }
.companion-references a:hover { background: var(--soft); }
.companion-suggestions { display: grid; gap: 8px; }
.companion-suggestions button { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--paper); color: var(--accent); font-size: 12px; text-align: left; cursor: pointer; }
.companion-suggestions button:hover { background: var(--soft); }
.companion-follow-ups { margin-top: 16px; border-top: 1px solid var(--line, #d9e8e9); padding-top: 12px; }
.companion-follow-ups h3 { margin: 0 0 8px; color: var(--ink, #123741); font-size: 13px; font-weight: 700; }
.companion-follow-ups button { min-height: 44px; font-size: 13px; line-height: 1.55; color: var(--ink, #123741); border-color: var(--line, #d9e8e9); background: var(--paper, #fcfefe); }
.companion-follow-ups button:hover { border-color: var(--line-strong, #b9d1cd); background: var(--accent-soft, #eafaf7); }
.companion-follow-ups button:focus-visible { outline: 2px solid var(--accent, #008e86); outline-offset: 2px; }
.companion-follow-ups button:active { border-color: var(--accent, #008e86); }
.companion-follow-ups button svg { flex-shrink: 0; color: var(--accent, #008e86); }
.companion-thinking { display: flex; align-items: center; gap: 4px; color: var(--muted); font-size: 12px; }
.companion-thinking span { width: 5px; height: 5px; border-radius: 50%; background: var(--chart-accent); animation: companion-pulse 1s ease-in-out infinite alternate; }
.companion-thinking span:nth-child(2) { animation-delay: .2s; }.companion-thinking span:nth-child(3) { animation-delay: .4s; }
.companion-thinking em { margin-left: 5px; font-style: normal; }
.companion-error { margin: 0; padding: 10px; border: 1px solid #f0c8b8; border-radius: 9px; color: #a34327; font-size: 12px; }
.companion-compose { border-top: 1px solid var(--line); padding: 11px 13px 12px; background: var(--paper); }
.companion-modes { display: flex; gap: 5px; margin-bottom: 9px; }
.companion-modes button { display: inline-flex; align-items: center; gap: 4px; padding: 5px 10px; border: 0; border-radius: 8px; background: transparent; color: var(--muted); font-size: 11px; cursor: pointer; }
.companion-modes button.active { background: var(--accent-soft); color: var(--accent-hover); font-weight: 700; }
.companion-modes button:disabled { opacity: .38; cursor: not-allowed; }
.companion-modes .companion-clear { margin-left: auto; }
.companion-input-row { display: flex; align-items: end; gap: 7px; padding: 8px; border: 1px solid var(--line-strong); border-radius: 12px; }
.companion-input-row:focus-within { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.companion-input-row textarea { flex: 1; min-width: 0; min-height: 0; height: auto; resize: none; border: 0; outline: 0; color: var(--ink); background: transparent; font: inherit; font-size: 13px; line-height: 1.5; }
.companion-input-row button { flex: none; display: grid; place-items: center; width: 34px; height: 34px; border: 0; border-radius: 9px; background: var(--command); color: var(--paper); cursor: pointer; }
.companion-input-row button:disabled { opacity: .45; cursor: not-allowed; }
.companion-hint { display: block; margin-top: 7px; padding-inline: 18px; color: var(--muted); font-size: 10px; text-align: center; }
.companion-dialog--compact .companion-header { padding-block: 6px; }
.companion-dialog--compact .companion-feed { padding-block: 10px; }
.companion-dialog--compact .companion-compose { padding-block: 7px; }
.companion-dialog--compact .companion-modes { margin-bottom: 5px; }
.companion-dialog--compact .companion-input-row { padding: 4px 6px; }
.companion-panel-enter-active,.companion-panel-leave-active { transition: opacity .2s ease, transform .2s ease; }
.companion-panel-enter-from,.companion-panel-leave-to { opacity: 0; transform: translateY(12px) scale(.97); }
@keyframes companion-float { 50% { transform: translateY(-5px); } }
@keyframes companion-pulse { to { opacity: .25; transform: translateY(-3px); } }
@media (pointer: coarse) {
  .companion-icon-button { width: 44px; height: 44px; }
}
@media (max-width: 600px) {
  .site-companion { right: 16px; bottom: 78px; }
  .companion-launcher { width: 56px; height: 56px; }
  .site-companion--open .companion-launcher { display: none; }
  .companion-header { gap: 7px; }
  .companion-input-row textarea { font-size: 16px; }
  .companion-follow-ups button { font-size: 14px; }
}
@media (prefers-reduced-motion: reduce) { .companion-launcher,.companion-thinking span { animation: none; }.companion-panel-enter-active,.companion-panel-leave-active { transition: none; } }
</style>
