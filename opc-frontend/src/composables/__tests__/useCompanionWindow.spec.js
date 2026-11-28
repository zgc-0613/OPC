import { describe, expect, it } from 'vitest'
import { adjustCompanionRect, companionWindowRect } from '../useCompanionWindow'

const desktop = { left: 0, top: 0, width: 929, height: 699, launcherTop: 553, launcherRight: 888 }
const phone = { left: 0, top: 0, width: 390, height: 844, mobile: true }

describe('companion window geometry', () => {
  it('opens above the launcher with its full title visible in the reported viewport', () => {
    const box = companionWindowRect(desktop, null, false)
    expect(box.top).toBeGreaterThanOrEqual(12)
    expect(box.top + box.height).toBeLessThan(desktop.launcherTop)
    expect(box.left + box.width).toBe(desktop.launcherRight)
  })

  it('keeps the full window inside the viewport while dragging', () => {
    const box = companionWindowRect(desktop, null, false)
    const moved = adjustCompanionRect(desktop, box, 'move', -1000, 1000)
    expect(moved.left).toBe(12)
    expect(moved.top + moved.height).toBe(desktop.height - 12)
  })

  it('grows toward the free space from the lower left handle', () => {
    const box = companionWindowRect(desktop, null, false)
    const larger = adjustCompanionRect(desktop, box, 'resize', -80, 60)
    expect(larger.width).toBe(box.width + 80)
    expect(larger.height).toBe(box.height + 60)
    expect(larger.left + larger.width).toBe(box.left + box.width)
  })

  it('can expand to the available height and recover the previous floating geometry', () => {
    const moved = { left: 120, top: 50, width: 420, height: 460 }
    const expanded = companionWindowRect(desktop, moved, true)
    expect(expanded.height).toBe(desktop.height - 24)
    expect(expanded.width).toBeGreaterThan(moved.width)
    expect(companionWindowRect(desktop, moved, false)).toEqual(moved)
  })

  it('allows vertical movement on a phone and refits above the keyboard', () => {
    const box = companionWindowRect(phone, null, false)
    const moved = adjustCompanionRect(phone, box, 'move', -80, -500)
    expect(moved.left).toBe(box.left)
    expect(moved.top).toBe(8)
    const resizedViewport = { ...phone, top: 54, height: 302 }
    const fitted = companionWindowRect(resizedViewport, box, false)
    expect(fitted.top).toBe(62)
    expect(fitted.top + fitted.height).toBe(348)
  })
})
