import { computed, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from 'vue'

const DEFAULT_WIDTH = 390
const DEFAULT_HEIGHT = 570
const MIN_WIDTH = 320
const MIN_HEIGHT = 350
const SCREEN_MARGIN = 12
const MOBILE_MARGIN = 8

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max)
}

function availableSpace(viewport) {
  const margin = viewport.mobile ? MOBILE_MARGIN : SCREEN_MARGIN
  const left = viewport.left + margin
  const top = viewport.top + margin
  const width = Math.max(1, viewport.width - margin * 2)
  const height = Math.max(1, viewport.height - margin * 2)
  return { left, top, width, height, right: left + width, bottom: top + height }
}

export function companionWindowRect(viewport, floating, expanded) {
  const area = availableSpace(viewport)
  if (expanded) {
    const width = Math.min(820, area.width)
    return { left: area.left + (area.width - width) / 2, top: area.top, width, height: area.height }
  }
  if (viewport.mobile) {
    const height = Math.min(area.height, DEFAULT_HEIGHT, Math.max(MIN_HEIGHT, Math.round(area.height * 0.84)))
    const top = clamp(floating?.top ?? area.bottom - height, area.top, area.bottom - height)
    return { left: area.left, top, width: area.width, height }
  }
  if (!floating) {
    const width = Math.min(DEFAULT_WIDTH, area.width)
    const right = clamp(viewport.launcherRight ?? area.right, area.left + width, area.right)
    const launcherTop = viewport.launcherTop ?? area.bottom - 140
    const bottom = clamp(launcherTop - SCREEN_MARGIN, area.top + Math.min(MIN_HEIGHT, area.height), area.bottom)
    const height = Math.min(DEFAULT_HEIGHT, bottom - area.top)
    return { left: right - width, top: bottom - height, width, height }
  }
  const width = clamp(floating.width, Math.min(MIN_WIDTH, area.width), area.width)
  const height = clamp(floating.height, Math.min(MIN_HEIGHT, area.height), area.height)
  return {
    left: clamp(floating.left, area.left, area.right - width),
    top: clamp(floating.top, area.top, area.bottom - height),
    width,
    height,
  }
}

export function adjustCompanionRect(viewport, start, kind, dx, dy) {
  if (kind === 'move') {
    return companionWindowRect(viewport, { ...start, left: start.left + dx, top: start.top + dy }, false)
  }
  const area = availableSpace(viewport)
  const right = start.left + start.width
  const maxHeight = area.bottom - start.top
  const left = clamp(start.left + dx, area.left, right - Math.min(MIN_WIDTH, right - area.left))
  const height = clamp(start.height + dy, Math.min(MIN_HEIGHT, maxHeight), maxHeight)
  return { left, top: start.top, width: right - left, height }
}

function readViewport(launcher) {
  const visual = window.visualViewport
  const layoutWidth = document.documentElement.clientWidth || window.innerWidth
  const anchor = launcher?.getBoundingClientRect()
  return {
    left: visual?.offsetLeft ?? 0,
    top: visual?.offsetTop ?? 0,
    width: Math.min(layoutWidth, visual?.width ?? layoutWidth),
    height: visual?.height ?? window.innerHeight,
    mobile: layoutWidth <= 600,
    launcherTop: anchor?.top,
    launcherRight: anchor?.right,
  }
}

export function useCompanionWindow(launcher) {
  const viewport = shallowRef(readViewport())
  const positions = reactive({ desktop: null, mobile: null })
  const layout = computed(() => viewport.value.mobile ? 'mobile' : 'desktop')
  const expanded = ref(false)
  const interaction = shallowRef(null)
  const rect = computed(() => companionWindowRect(viewport.value, positions[layout.value], expanded.value))
  const canMove = computed(() => !expanded.value
    && (!viewport.value.mobile || rect.value.height < availableSpace(viewport.value).height))
  const canResize = computed(() => !viewport.value.mobile && !expanded.value)
  const style = computed(() => Object.fromEntries(
    Object.entries(rect.value).map(([key, value]) => [key, `${value}px`]),
  ))

  function syncViewport() {
    interaction.value = null
    viewport.value = readViewport(launcher.value)
  }

  onMounted(() => {
    syncViewport()
    window.addEventListener('resize', syncViewport)
    window.visualViewport?.addEventListener('resize', syncViewport)
    window.visualViewport?.addEventListener('scroll', syncViewport)
  })
  onBeforeUnmount(() => {
    window.removeEventListener('resize', syncViewport)
    window.visualViewport?.removeEventListener('resize', syncViewport)
    window.visualViewport?.removeEventListener('scroll', syncViewport)
  })

  function startInteraction(event, kind) {
    if (!(kind === 'move' ? canMove.value : canResize.value) || event.button !== 0 || interaction.value) return
    event.currentTarget.setPointerCapture(event.pointerId)
    interaction.value = { kind, pointerId: event.pointerId, x: event.clientX, y: event.clientY, rect: rect.value }
  }

  function moveInteraction(event) {
    const active = interaction.value
    if (!active || active.pointerId !== event.pointerId) return
    positions[layout.value] = adjustCompanionRect(
      viewport.value, active.rect, active.kind, event.clientX - active.x, event.clientY - active.y,
    )
  }

  function endInteraction(event) {
    if (!event || event.pointerId === interaction.value?.pointerId) interaction.value = null
  }

  function adjustWithKeys(event, kind) {
    if (!(kind === 'move' ? canMove.value : canResize.value)) return
    const step = event.shiftKey ? 48 : 16
    const delta = {
      ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step],
    }[event.key]
    if (!Array.isArray(delta) || (viewport.value.mobile && delta[0])) return
    event.preventDefault()
    positions[layout.value] = adjustCompanionRect(viewport.value, rect.value, kind, ...delta)
  }

  function toggleExpanded() {
    endInteraction()
    expanded.value = !expanded.value
  }

  return {
    rect, style, canMove, canResize, expanded, interaction, syncViewport, toggleExpanded,
    startInteraction, moveInteraction, endInteraction, adjustWithKeys,
  }
}
