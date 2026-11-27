import { Children, createElement, useState } from 'react'
import { AnimatePresence } from 'framer-motion'

export function assignPanelSlots(previous, requested) {
  if (requested.length > 2) throw new Error('The story supports at most two panels')
  const slots = previous.map((key) => requested.includes(key) ? key : null)
  for (const key of requested) {
    if (!slots.includes(key)) slots[slots.indexOf(null)] = key
  }
  return slots
}

export function panelBoundaries(slots, panels, onExitComplete) {
  // Each boundary has only one child. Its replacement waits for the actual exit,
  // so even interrupted transitions can never mount more than two panels total.
  return slots.map((key, index) => createElement(AnimatePresence, {
    key: index, mode: 'wait', onExitComplete,
  }, panels.find((panel) => panel.key === key)))
}

export default function PanelPresence({ children, onExitComplete }) {
  const panels = Children.toArray(children)
  const [previous, setPrevious] = useState([null, null])
  const slots = assignPanelSlots(previous, panels.map((panel) => panel.key))
  // Keep retained panels in their slots across story updates and navigation.
  if (slots.some((key, index) => key !== previous[index])) setPrevious(slots)
  return panelBoundaries(slots, panels, onExitComplete)
}
