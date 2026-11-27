import assert from 'node:assert/strict'
import { Children, createElement } from 'react'
import { AnimatePresence } from 'framer-motion'
import { assignPanelSlots, panelBoundaries } from '../src/story/PanelPresence.js'

export function storyPanels(state) {
  const phones = Object.entries(state.phones).filter(([, phone]) => phone.visible)
    .sort((a, b) => (a[1].side === 'right' ? 1 : 0) - (b[1].side === 'right' ? 1 : 0))
    .map(([id]) => id)
  return [...phones, ...(state.board.show ? ['board'] : [])]
}

// Check the actual render boundaries, not just the runner's settled visibility.
// Framer's single-child "wait" contract retains at most one mounted panel per slot.
function checkPath(frames) {
  let slots = [null, null]
  let previous = new Map()
  for (const ids of frames) {
    assert(ids.length <= 2, `Too many requested panels: ${ids}`)
    const panels = Children.toArray(ids.map((id) => createElement('div', { key: id, id })))
    const requested = panels.map((panel) => panel.key)
    slots = assignPanelSlots(slots, requested)
    const boundaries = panelBoundaries(slots, panels)
    assert.equal(boundaries.length, 2)
    const next = new Map()
    for (const boundary of boundaries) {
      assert.equal(boundary.type, AnimatePresence)
      assert.equal(boundary.props.mode, 'wait', 'Replacement must await exit; sync/popLayout can mount three panels')
      const children = Children.toArray(boundary.props.children)
      assert(children.length <= 1, 'Wait mode is only safe with one child per boundary')
      if (!children.length) continue
      const id = children[0].props.id
      next.set(id, boundary.key)
      if (previous.has(id)) assert.equal(boundary.key, previous.get(id), `${id} must retain its boundary`)
    }
    assert.deepEqual([...next.keys()].sort(), [...ids].sort(), 'Every requested panel must have a slot')
    previous = next
  }
}

export function checkPanelTransitions(runs) {
  // Original visible three-panel frame: exiting Sharma + board, entering Store.
  // Also cover Manager -> board while Store stays, and both reversed via Back.
  checkPath([['sharma', 'board'], ['sharma'], [], ['store'], ['sharma', 'board']])
  checkPath([['store', 'manager'], ['store'], ['store', 'board'], ['store', 'manager']])
  // No exit is assumed complete between these requests. Each slot still has a
  // single wait boundary, even when Next/Back/Restart replaces a pending target.
  checkPath([['sharma', 'board'], ['store'], ['gupta', 'manager'], ['store', 'board'], [], ['intro'], ['store', 'board'], ['intro']])
  for (const run of runs) {
    checkPath(run)
    for (let index = 0; index < run.length; index++) {
      checkPath([run[index], ...run.slice(0, index + 1).reverse()])
      checkPath([run[index], [], ['intro']])
    }
  }
  const compositions = [[], ['intro'], ['sharma'], ['sharma', 'board'], ['store'], ['gupta'], ['gupta', 'manager'], ['manager'], ['store', 'manager'], ['store', 'board'], ['board']]
  // All possible settled replacements, with another navigation before exit ends.
  for (const from of compositions) for (const to of compositions) for (const interrupted of compositions) {
    checkPath([from, to, interrupted])
  }
  assert.throws(() => assignPanelSlots([null, null], ['sharma', 'board', 'store']), /at most two panels/)
  console.log('Panel checks passed: two single-child wait boundaries, Sharma/board -> Store, Manager -> board, all runner frames, Back/Restart, 1,331 interrupted composition paths. Actual animation frames require browser confirmation.')
}
