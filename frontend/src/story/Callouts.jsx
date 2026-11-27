import { useLayoutEffect, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { spring } from '../wa/motion.js'
export default function Callouts({ callouts, stageRef, chapterIndex, layoutKey }) {
  const [positions, setPositions] = useState([])
  const reduced = useReducedMotion()
  useLayoutEffect(() => {
    let frame, count = 0
    const measure = () => {
      const stage = stageRef.current
      if (!stage) return
      const rect = stage.getBoundingClientRect()
      const scale = rect.width / 1600
      const next = callouts.map((callout) => {
        const targets = [...stage.querySelectorAll('[data-target]')].filter((el) => el.dataset.target === callout.target)
        const target = targets.at(-1)
        if (!target) return null
        const r = target.getBoundingClientRect()
        const phone = target.closest('.story-phone')
        const board = target.closest('.story-board-wrap')
        // A scrolled-out message cannot be a meaningful annotation target.
        const messages = target.closest('.wa-messages')?.getBoundingClientRect()
        if (messages && (r.bottom < messages.top || r.top > messages.bottom)) return null
        const bounds = (phone || board || target).getBoundingClientRect()
        const left = (bounds.left - rect.left) / scale
        const right = (bounds.right - rect.left) / scale
        const y = Math.max(185, Math.min(810, (r.top - rect.top + r.height / 2) / scale))
        const others = [...stage.querySelectorAll('.story-phone, .story-board-wrap')].filter((element) => element !== phone && element !== board).map((element) => element.getBoundingClientRect())
        const leftBoundary = Math.max(550, ...others.filter((r) => r.right <= bounds.left + 1).map((r) => (r.right - rect.left) / scale))
        const rightBoundary = Math.min(1552, ...others.filter((r) => r.left >= bounds.right - 1).map((r) => (r.left - rect.left) / scale))
        const leftRoom = left - leftBoundary, rightRoom = rightBoundary - right
        const useLeft = leftRoom >= rightRoom
        const room = useLeft ? leftRoom : rightRoom
        const labelWidth = board ? Math.min(240, callout.text.length * 8 + 26) : Math.min(240, Math.max(120, room - 28), callout.text.length * 8 + 26)
        const height = Math.ceil(callout.text.length * 8 / (labelWidth - 22)) * 20 + 16
        if (board) {
          // Route down the phone/board gap, never across row text or the narration.
          const x = left, lane = left - 16
          const labelX = left + 6, labelY = 118
          return { ...callout, x, y, labelX, labelY, labelWidth, path: `M${x} ${y} H${lane} V${labelY + 18} H${labelX}` }
        }
        if (room < 148) return null
        const labelX = useLeft ? left - labelWidth - 22 : right + 22
        const labelY = Math.max(185, Math.min(830 - height, y - height / 2))
        const x = (useLeft ? r.left - rect.left : r.right - rect.left) / scale
        return { ...callout, x, y, labelX, labelY, labelWidth, path: `M${x} ${y} L${useLeft ? labelX + labelWidth : labelX} ${labelY + height / 2}` }
      }).filter(Boolean)
      setPositions(next)
      // Read during the spring only, then stop; never mix DOM writes into measurement.
      if (++count < 45) frame = requestAnimationFrame(measure)
    }
    frame = requestAnimationFrame(measure)
    window.addEventListener('resize', measure)
    return () => { cancelAnimationFrame(frame); window.removeEventListener('resize', measure) }
  }, [callouts, chapterIndex, layoutKey, stageRef])
  return <div className="story-callouts" aria-live="polite"><AnimatePresence>{positions.map((p) => <motion.div className="story-callout" key={p.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
    <svg width="1600" height="900" className="callout-connector" aria-hidden="true"><path d={p.path} fill="none" stroke="#25D366" strokeWidth="1.5" /><circle cx={p.x} cy={p.y} r="3" fill="#25D366" /></svg>
    <motion.span initial={{ scale: reduced ? 1 : .8 }} animate={{ scale: 1 }} transition={spring} style={{ left: p.labelX, top: p.labelY, width: p.labelWidth }}>{p.text}</motion.span>
  </motion.div>)}</AnimatePresence></div>
}
