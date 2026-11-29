<template>
  <section ref="section" class="featured-cases" aria-labelledby="featured-cases-title">
    <header class="featured-heading">
      <div>
        <h2 id="featured-cases-title">精选 OPC 案例</h2>
        <p>看看不同赛道的创业者，如何用 AI 把一个想法做成项目。</p>
      </div>
      <RouterLink class="all-cases" to="/cases">查看全部案例 <ArrowUpRight :size="17" aria-hidden="true" /></RouterLink>
    </header>

    <div v-if="cards.length" class="case-carousel" @mouseenter="hovered = true" @mouseleave="hovered = false"
      @focusin="focused = true" @focusout="handleFocusOut">
      <div class="case-carousel-viewport">
        <ul id="featured-case-track" ref="track" class="case-track" @scroll.passive="updatePosition"
          @pointerdown="deferAutoplay" @wheel.passive="deferAutoplay">
          <li v-for="(card, index) in trackCards" :key="index < cards.length ? card.id : `${card.id}-repeat`"
            class="case-card" :aria-hidden="index >= cards.length || undefined">
            <RouterLink :to="{ name: 'case-detail', params: { id: card.id } }" class="case-link" :tabindex="index >= cards.length ? -1 : undefined">
              <div class="case-media" :class="card.scene">
                <img v-if="card.cover && !unavailableCovers.has(card.id)" :src="card.cover.src" :alt="card.cover.alt" class="case-cover-original" loading="lazy" decoding="async" @error="unavailableCovers.add(card.id)" />
                <img v-else src="/media/featured-case-cover-fallbacks.webp" alt="" class="case-cover-fallback" loading="lazy" decoding="async" />
              </div>
              <div class="case-copy">
                <p class="case-meta">{{ [card.subcategory || card.category, card.regionName].filter(Boolean).join(' · ') }}</p>
                <h3>{{ card.title }}</h3>
                <p class="case-summary">{{ card.summary }}</p>
                <span class="case-details">阅读案例 <ArrowUpRight :size="15" aria-hidden="true" /></span>
              </div>
            </RouterLink>
          </li>
        </ul>
      </div>
      <div v-if="canGoBack || canGoForward" class="case-carousel-controls">
        <button type="button" :disabled="!canGoBack" aria-label="上一个案例" aria-controls="featured-case-track" @click="move(-1)"><ArrowLeft :size="19" aria-hidden="true" /></button>
        <button type="button" :disabled="!canGoForward" aria-label="下一个案例" aria-controls="featured-case-track" @click="move(1)"><ArrowRight :size="19" aria-hidden="true" /></button>
      </div>
    </div>
    <p v-else class="case-state" role="status">{{ loaded ? '暂无精选案例，可前往案例索引浏览。' : '正在加载案例…' }}</p>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ArrowLeft, ArrowRight, ArrowUpRight } from 'lucide-vue-next'
import { getCases } from '@/api/case'

const selection = [
  { id: 44, scene: 'cover-animation' },
  { id: 4, scene: 'cover-coffee', cover: {
    src: 'https://mediabluk.cnr.cn/img/cnr/CNRCDP/2025/1219/833915662dd04176611212079817781410.png?auth=323f0c77fb529966b5fe68294e2bb5b2',
    alt: '苏州人工智能产业园 9㎡ 咖啡店，相城元和街道供图',
  } },
  { id: 11, scene: 'cover-architecture' },
  { id: 28, scene: 'cover-retail', cover: {
    src: 'https://cms.justailab.xyz/uploads/opc_to_waic_justai_founder_lucas_01_b45591faa4.png',
    alt: 'JustAI 官网发布的世界人工智能大会案例配图',
  } },
]
const section = ref(null)
const track = ref(null)
const cases = ref([])
const loaded = ref(false)
const unavailableCovers = ref(new Set())
const canGoBack = ref(false)
const canGoForward = ref(false)
const hovered = ref(false)
const focused = ref(false)
const visible = ref(false)
const prefersReducedMotion = ref(false)
const cards = computed(() => {
  const byId = new Map(cases.value.map(item => [Number(item.id), item]))
  return selection.filter(item => byId.has(item.id)).map(item => ({ ...byId.get(item.id), ...item }))
})
const loops = computed(() => cards.value.length === selection.length && !prefersReducedMotion.value)
const trackCards = computed(() => loops.value ? [...cards.value, ...cards.value] : cards.value)
let observer
let autoplay
let motionPreference
let requested = false
let resumeAutoplayAt = 0

function handleFocusOut(event) {
  focused.value = event.currentTarget.contains(event.relatedTarget)
}

function deferAutoplay() {
  resumeAutoplayAt = performance.now() + 6500
}

function updatePosition() {
  const row = track.value
  if (!row) return
  const firstRepeat = loops.value ? row.children[cards.value.length] : null
  if (firstRepeat) {
    const loopWidth = firstRepeat.offsetLeft - row.firstElementChild.offsetLeft
    if (loopWidth > 0 && row.scrollLeft >= loopWidth - 1) row.scrollLeft = Math.max(0, row.scrollLeft - loopWidth)
  }
  const { scrollLeft, scrollWidth, clientWidth } = row
  canGoBack.value = scrollLeft > 2
  canGoForward.value = scrollWidth - clientWidth - scrollLeft > 2
}

function move(direction) {
  const row = track.value
  const cardWidth = row?.firstElementChild?.getBoundingClientRect().width
  if (!cardWidth) return
  const gap = Number.parseFloat(getComputedStyle(row).columnGap) || 0
  row.scrollBy({ left: direction * (cardWidth + gap), behavior: prefersReducedMotion.value ? 'instant' : 'smooth' })
}

function syncMotionPreference() {
  prefersReducedMotion.value = motionPreference?.matches ?? false
  nextTick(updatePosition)
}

async function loadCases() {
  if (requested) return
  requested = true
  try {
    const result = await getCases({ ids: selection.map(item => item.id).join(',') })
    cases.value = Array.isArray(result) ? result : []
  } catch {
    cases.value = []
  } finally {
    loaded.value = true
    await nextTick()
    updatePosition()
  }
}

onMounted(() => {
  window.addEventListener('resize', updatePosition)
  motionPreference = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  motionPreference?.addEventListener('change', syncMotionPreference)
  syncMotionPreference()
  autoplay = window.setInterval(() => {
    if (loops.value && visible.value && !hovered.value && !focused.value && !document.hidden
      && performance.now() >= resumeAutoplayAt) move(1)
  }, 4500)
  if (!('IntersectionObserver' in window)) {
    visible.value = true
    loadCases()
    return
  }
  observer = new IntersectionObserver(entries => {
    visible.value = entries.some(entry => entry.isIntersecting)
    if (visible.value) loadCases()
  }, { threshold: 0.08 })
  observer.observe(section.value)
})

onUnmounted(() => {
  observer?.disconnect()
  window.clearInterval(autoplay)
  motionPreference?.removeEventListener('change', syncMotionPreference)
  window.removeEventListener('resize', updatePosition)
})
</script>

<style scoped>
.featured-cases { max-width: 1500px; margin: 0 auto; padding: clamp(46px, 7vw, 96px) clamp(24px, 5vw, 80px) 12px; color: var(--ink, #253a32); }
.featured-heading { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 16px 24px; margin-bottom: 26px; }
.featured-heading h2 { margin: 0; font-size: clamp(1.65rem, 3.15vw, 2.65rem); line-height: 1.16; font-weight: 700; }
.featured-heading p { margin: 12px 0 0; color: var(--muted, #52685f); line-height: 1.65; }
.all-cases, .case-details { display: inline-flex; align-items: center; gap: 7px; color: var(--accent, #3e6053); font-weight: 600; }
.all-cases:hover { text-decoration: underline; text-underline-offset: 4px; }
.case-carousel-viewport { position: relative; }
.case-carousel-viewport::before,
.case-carousel-viewport::after { content: ''; position: absolute; z-index: 1; top: 2px; bottom: 14px; width: clamp(10px, 1.8vw, 24px); pointer-events: none; }
.case-carousel-viewport::before { left: 0; background: linear-gradient(to right, #fff, transparent); }
.case-carousel-viewport::after { right: 0; background: linear-gradient(to left, #fff, transparent); }
.case-track { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, calc((100% - 40px) / 3.12)); gap: 20px; margin: 0; padding: 2px 2px 14px; list-style: none; overflow-x: auto; scroll-snap-type: x mandatory; scrollbar-width: thin; scrollbar-color: var(--line-strong, #b5c7bf) transparent; }
.case-card { display: flex; flex-direction: column; overflow: hidden; min-width: 0; border: 1px solid var(--line, #dbe5df); border-radius: 15px; background: var(--paper, #fff); scroll-snap-align: start; }
.case-card:focus-within { outline: 2px solid var(--accent, #3e6053); outline-offset: -2px; }
.case-link { display: flex; flex-direction: column; flex: 1; color: inherit; }
.case-link:hover h3 { color: var(--accent, #3e6053); }
.case-media { position: relative; overflow: hidden; aspect-ratio: 3 / 2; background: var(--soft-2, #eaf0ec); }
.case-cover-original { display: block; width: 100%; height: 100%; object-fit: cover; }
.case-cover-fallback { position: absolute; max-width: none; width: 200%; height: 200%; left: var(--cover-x, 0%); top: var(--cover-y, 0%); }
.cover-coffee, .cover-retail { --cover-x: -100%; }
.cover-architecture, .cover-retail { --cover-y: -100%; }
.case-copy { display: flex; flex: 1; flex-direction: column; gap: 8px; padding: 18px; }
.case-copy p, .case-copy h3 { margin: 0; }
.case-copy h3 { font-size: 1.14rem; line-height: 1.45; overflow-wrap: anywhere; }
.case-meta { color: var(--muted, #52685f); font-size: .8rem; }
.case-summary { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; color: var(--text, #3f554a); font-size: .9rem; line-height: 1.65; }
.case-details { margin-top: auto; padding-top: 9px; font-size: .86rem; }
.case-carousel-controls { display: flex; justify-content: end; gap: 9px; padding-top: 8px; }
.case-carousel-controls button { display: grid; width: 42px; height: 42px; place-items: center; border: 1px solid var(--line-strong, #b5c7bf); border-radius: 50%; background: var(--paper, #fff); color: var(--accent, #3e6053); cursor: pointer; }
.case-carousel-controls button:hover:not(:disabled) { background: var(--accent-soft, #e5eee7); }
.case-carousel-controls button:disabled { opacity: .4; cursor: default; }
.case-state { color: var(--muted, #52685f); }
@media (max-width: 1000px) { .case-track { grid-auto-columns: 44%; gap: 16px; } }
@media (max-width: 620px) { .case-track { grid-auto-columns: 84%; gap: 12px; } .case-copy { padding: 14px; } }
</style>
